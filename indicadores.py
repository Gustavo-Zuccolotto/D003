import pandas as pd
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from statistics import mean
import yfinance as yf
import urllib3
import warnings

# --- CONFIGURAÇÕES ---
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings("ignore")

# Mapeamento de Meses
MESES_MAP = {
    "Janeiro": 1, "Fevereiro": 2, "Março": 3, "Abril": 4, "Maio": 5, "Junho": 6,
    "Julho": 7, "Agosto": 8, "Setembro": 9, "Outubro": 10, "Novembro": 11, "Dezembro": 12
}
MAP_REV = {v: k for k, v in MESES_MAP.items()}

# ==============================================================================
# 1. FUNÇÕES DE FORMATAÇÃO (A CORREÇÃO ESTÁ AQUI)
# ==============================================================================

def clean_val_hybrid(text_soup):
    """Lê HTML e converte para float, detectando padrão US ou BR."""
    if not text_soup: return None
    s = text_soup.text.strip()
    if 'FERIADO' in s.upper() or s == '-' or s == '': return None
    s = s.replace('US$', '').replace('R$', '').strip()
    try:
        if ',' in s and '.' in s:
            if s.find(',') < s.find('.'): return float(s.replace(',', ''))
            else: return float(s.replace('.', '').replace(',', '.'))
        elif ',' in s: return float(s.replace(',', '.'))
        return float(s)
    except: return None

def forcar_texto_br(valor, casas=2):
    """
    Transforma float em STRING para Excel.
    DIFERENÇA: Usa vírgula como decimal, mas NÃO COLOCA PONTOS DE MILHAR.
    Ex: 10696.02 -> "10696,02" (e não "10.696,02")
    """
    if pd.isna(valor) or valor == "" or valor is None:
        return ""
    try:
        val_float = float(valor)
        # 1. Formata com N casas decimais, mas SEM vírgula de milhar (apenas o ponto decimal)
        # f"{x:.2f}" gera "10696.02"
        s = f"{val_float:.{casas}f}"
        
        # 2. Troca o ponto decimal por vírgula
        # "10696.02" -> "10696,02"
        return s.replace(".", ",")
    except:
        return str(valor)

# ==============================================================================
# 2. FUNÇÕES DE COLETA
# ==============================================================================

def obter_datas_bcb(mes: int, ano: int):
    primeiro = datetime(ano, mes, 1)
    ultimo = (primeiro.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return primeiro.strftime("%m-%d-%Y"), ultimo.strftime("%m-%d-%Y")

def buscar_bcb_moeda(mes: int, ano: int, moeda: str) -> float | None:
    try:
        i, f = obter_datas_bcb(mes, ano)
        ep = "CotacaoDolarPeriodo" if moeda == 'USD' else "CotacaoMoedaPeriodo"
        params = f"dataInicial='{i}'&dataFinalCotacao='{f}'" if moeda == 'USD' else f"moeda='{moeda}'&dataInicial='{i}'&dataFinalCotacao='{f}'"
        url = f"https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/{ep}({params})?$format=json"
        
        res = requests.get(url, timeout=20, verify=False)
        if res.status_code == 200:
            vals = [x['cotacaoVenda'] for x in res.json().get('value', [])]
            return mean(vals) if vals else None
    except: return None

def get_shockmetais(month: int, year: int):
    try:
        url = f'https://shockmetais.com.br/lme/{month}-{year}'
        res = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=30, verify=False)
        if res.status_code != 200: return {}
        soup = BeautifulSoup(res.content, "html.parser")
        for row in soup.find_all('tr'):
            cols = row.find_all('td')
            if cols and "Média Mensal" in cols[0].text.strip():
                return {
                    "Cobre": clean_val_hybrid(cols[1]),
                    "Zinco": clean_val_hybrid(cols[2]),
                    "Chumbo": clean_val_hybrid(cols[4]),
                    "Níquel": clean_val_hybrid(cols[6])
                }
        return {}
    except: return {}

def buscar_indices_inflacao(mes: int, ano: int, tipo='igpm'):
    try:
        url = "https://www.dadosdemercado.com.br/indices/igp-m" if tipo == 'igpm' else "https://www.inflationtool.com/rates/china/historical"
        res = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=20)
        soup = BeautifulSoup(res.text, 'html.parser')
        for row in soup.find_all('tr'):
            if str(ano) in row.text:
                cols = row.find_all('td')
                idx = mes
                if len(cols) > idx:
                    val = cols[idx].text.strip().replace('%','').replace(',','.')
                    if val and val != '--':
                        v = float(val)
                        # Ajuste de escala se necessário (percentual vs decimal)
                        if tipo == 'ipc' and abs(v) > 1: return v / 100
                        return v / 100 if tipo == 'igpm' and abs(v) > 1 else v
        return None
    except: return None

def get_yahoo(ticker, mes, ano):
    try:
        start = f"{ano}-{mes:02d}-01"
        end = f"{ano}-{mes:02d}-28"
        df = yf.download(ticker, start=start, end=end, progress=False)
        if not df.empty:
            val = df['Close'].mean()
            return float(val.item()) if hasattr(val, 'item') else float(val)
    except: return None

# ==============================================================================
# 3. ORQUESTRAÇÃO
# ==============================================================================

def coletar_mes(mes, ano):
    print(f"   -> Processando {mes:02d}/{ano}...")
    with ThreadPoolExecutor(max_workers=5) as ex:
        f_dol = ex.submit(buscar_bcb_moeda, mes, ano, 'USD')
        f_eur = ex.submit(buscar_bcb_moeda, mes, ano, 'EUR')
        f_met = ex.submit(get_shockmetais, mes, ano)
        f_pra = ex.submit(get_yahoo, "SI=F", mes, ano)
        f_alu = ex.submit(get_yahoo, "ALI=F", mes, ano)
        f_igp = ex.submit(buscar_indices_inflacao, mes, ano, 'igpm')
        f_ipc = ex.submit(buscar_indices_inflacao, mes, ano, 'ipc')
        
        res_met = f_met.result()
        return {
            "Ano": ano, "Mês": MAP_REV[mes],
            "Dólar": f_dol.result(), "Euro": f_eur.result(),
            "Cobre": res_met.get("Cobre"), "Zinco": res_met.get("Zinco"),
            "Chumbo": res_met.get("Chumbo"), "Níquel": res_met.get("Níquel"),
            "Prata": f_pra.result(), "Alumínio": f_alu.result(),
            "IGP-M": f_igp.result(), "IPC China": f_ipc.result()
        }

def main():
    print("🚀 INICIANDO COLETA (Modo: Texto Limpo para Excel)...")
    
    # 1. Coleta Bases
    base_23 = coletar_mes(12, 2023)
    base_24 = coletar_mes(12, 2024)
    
    dados_brutos = []
    cronograma = [(m, 2024) for m in [10, 11, 12]] + [(m, 2025) for m in range(1, 13)]
    
    for m, y in cronograma:
        # Reutiliza Dez/24 se já tiver coletado
        if m == 12 and y == 2024 and base_24['Cobre']:
            dados_brutos.append(base_24)
        else:
            dados_brutos.append(coletar_mes(m, y))

    df = pd.DataFrame(dados_brutos)
    
    print("\n🧮 CALCULANDO VARIAÇÕES...")
    linhas_finais = []
    
    for _, row in df.iterrows():
        base_ref = base_23 if row['Ano'] == 2024 else base_24
        item = row.to_dict()
        item['Mês Ref. Anterior'] = 'Dezembro'
        item['Ano Ref. Anterior'] = 2023 if row['Ano'] == 2024 else 2024
        item['Data Consulta'] = datetime.now().strftime("%Y-%m-%d")

        # Variações
        cols_calc = ['Cobre', 'Zinco', 'Níquel', 'Chumbo', 'Alumínio', 'Prata', 'Dólar', 'Euro']
        for col in cols_calc:
            val = row.get(col)
            base = base_ref.get(col)
            nome_var = f"Variação {col}" if col in ['Dólar', 'Euro'] else f"Variação LME - {col}"
            item[nome_var] = (val / base - 1) if (val and base) else None

        # Latão
        try:
            if row['Cobre'] and row['Zinco'] and row['Dólar']:
                lat_at = (0.6 * row['Cobre'] + 0.4 * row['Zinco']) * row['Dólar']
                lat_bs = (0.6 * base_ref['Cobre'] + 0.4 * base_ref['Zinco']) * base_ref['Dólar']
                item['Variação LME - Latão'] = (lat_at / lat_bs) - 1
            else: item['Variação LME - Latão'] = None
        except: item['Variação LME - Latão'] = None

        # SMM
        v_zin = item.get('Variação LME - Zinco')
        item['SMM Zinco'] = v_zin * 1.012 if v_zin else None
        v_lat = item.get('Variação LME - Latão')
        item['SMM Latão'] = v_lat * 1.012 if v_lat else None
        item['Variação LME - Cobre Prata'] = item.get('Variação LME - Cobre')
        
        linhas_finais.append(item)

    df_final = pd.DataFrame(linhas_finais)

    # ==========================================================================
    # 4. FORMATAÇÃO FINAL (SEM PONTOS DE MILHAR)
    # ==========================================================================
    print("\n💾 SALVANDO ARQUIVO...")

    # Aumentei a precisão das casas decimais para bater com seu exemplo desejado
    cols_moeda = ['Cobre', 'Zinco', 'Chumbo', 'Níquel', 'Prata', 'Alumínio']
    cols_taxa = ['Dólar', 'Euro', 'IGP-M', 'IPC China'] 
    cols_var = [c for c in df_final.columns if 'Variação' in c or 'SMM' in c]

    # Formata Metais com 4 casas (para precisão) ou 2, mas sem ponto
    for col in cols_moeda:
        if col in df_final.columns:
            df_final[col] = df_final[col].apply(lambda x: forcar_texto_br(x, casas=2))

    # Formata Taxas com 6 casas (para pegar os detalhes do IPC/IGPM)
    for col in cols_taxa:
        if col in df_final.columns:
            df_final[col] = df_final[col].apply(lambda x: forcar_texto_br(x, casas=6))

    # Formata Variações
    for col in cols_var:
        if col in df_final.columns:
            df_final[col] = df_final[col].apply(lambda x: forcar_texto_br(x, casas=8))

    cols_order = [
        "Ano", "Mês", "Data Consulta", "IGP-M", "IPC China", 
        "Dólar", "Euro", "Cobre", "Zinco", "Chumbo", "Níquel", "Prata", "Alumínio",
        "Mês Ref. Anterior", "Ano Ref. Anterior",
        "Variação LME - Cobre", "Variação LME - Zinco", "Variação LME - Níquel", 
        "Variação LME - Chumbo", "Variação LME - Alumínio", "Variação LME - Prata",
        "Variação Dólar", "Variação Euro", "Variação LME - Latão",
        "SMM Zinco", "SMM Latão", "Variação LME - Cobre Prata"
    ]
    
    for c in cols_order:
        if c not in df_final.columns: df_final[c] = ""
            
    # Salva Excel
    nome_xlsx = "tabela_indicadores_limpa.xlsx"
    df_final[cols_order].to_excel(nome_xlsx, index=False)
    
    print(f"✅ Arquivo gerado: {nome_xlsx}")
    print("👉 Agora os números estão como '10696,02' (sem ponto no milhar).")

if __name__ == "__main__":
    main()