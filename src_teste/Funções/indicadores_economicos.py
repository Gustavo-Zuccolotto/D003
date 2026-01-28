import pandas as pd
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta, timezone
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
import re
from statistics import mean
import yfinance as yf

MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

def obter_primeiro_ultimo_dia(mes: int, ano: int):
    primeiro_dia = datetime(ano, mes, 1)
    ultimo_dia = (primeiro_dia.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return primeiro_dia.strftime("%d/%m/%Y"), ultimo_dia.strftime("%d/%m/%Y")

# --- FUNÇÃO COM DEBUGS DETALHADOS E URL OFICIAL OLINDA ---
def buscar_cotacao_media_api(mes: int, ano: int, moeda_simbolo: str) -> float | None:
    """
    Busca a cotação média de uma moeda para um mês/ano específico
    usando a API OData oficial (Olinda) do Banco Central do Brasil.
    """
    # Pega as datas no formato DD/MM/YYYY
    primeiro_dia_str, ultimo_dia_str = obter_primeiro_ultimo_dia(mes, ano)
    
    # Converte para o formato da API.
    # IMPORTANTE: O padrão oficial do Olinda/BCB costuma ser 'MM-DD-YYYY' (com traços).
    try:
        data_inicio_api = datetime.strptime(primeiro_dia_str, "%d/%m/%Y").strftime("%m-%d-%Y")
        data_fim_api = datetime.strptime(ultimo_dia_str, "%d/%m/%Y").strftime("%m-%d-%Y")
    except Exception as e:
        print(f"[ERRO] Falha ao formatar datas da API ({moeda_simbolo}): {e}")
        return None

    # --- MUDANÇA IMPORTANTE: URL BASE 'OLINDA' ---
    # A URL 'dadosabertos.bcb...' muitas vezes é apenas um catálogo. O serviço roda em 'olinda.bcb...'
    base_url = "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata"
    
    if moeda_simbolo == 'USD':
        endpoint = "CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
        params_url = f"@dataInicial='{data_inicio_api}'&@dataFinalCotacao='{data_fim_api}'&$format=json"
    else:
        endpoint = "CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
        # Para Euro, o símbolo na API geralmente é 'EUR' mesmo.
        params_url = f"@moeda='{moeda_simbolo}'&@dataInicial='{data_inicio_api}'&@dataFinalCotacao='{data_fim_api}'&$format=json"

    url = f"{base_url}/{endpoint}?{params_url}"

    # --- DEBUG DE OURO ---
    print(f"\n[DEBUG] ---------------------------------------------------")
    print(f"[DEBUG] Tentando buscar {moeda_simbolo}...")
    print(f"[DEBUG] URL Gerada (Clique para testar): {url}")
    print(f"[DEBUG] ---------------------------------------------------")

    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'application/json;odata.metadata=minimal'
        }
        response = requests.get(url, headers=headers, timeout=30)
        
        # --- DEBUG DA RESPOSTA ---
        if response.status_code != 200:
            print(f"[DEBUG] ERRO NO SERVIDOR: Status Code {response.status_code}")
            print(f"[DEBUG] Conteúdo da Resposta: {response.text[:500]}") # Mostra os primeiros 500 caracteres do erro
        
        response.raise_for_status()
        dados = response.json()
        
        cotacoes = [item['cotacaoVenda'] for item in dados.get('value', []) if 'cotacaoVenda' in item]
        
        if not cotacoes:
            print(f"[AVISO] Nenhuma cotação ({moeda_simbolo}) encontrada no JSON retornado.")
            return None
        
        media = round(mean(cotacoes), 4)
        print(f"[OK] Média ({moeda_simbolo}) coletada via API: {media}")
        return media
        
    except Exception as e:
        print(f"[ERRO] Exceção ao buscar API ({moeda_simbolo}): {e}")
        return None


def get_all_prices(month: int, year: int):
    try:
        url = f'https://shockmetais.com.br/lme/{month}-{year}'
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=30)
        # Não vamos dar raise_for_status aqui para não parar o script se o site cair, apenas retorna vazio
        if response.status_code != 200:
            print(f"[AVISO] Shockmetais retornou status {response.status_code}")
            return pd.DataFrame()

        soup = BeautifulSoup(response.content, "html.parser")
        table = soup.find('tbody')
        if not table:
            return pd.DataFrame()
            
        rows = table.find_all('tr')
        data_list = []
        for row in rows:
            cols = row.find_all('td')
            if len(cols) >= 8 and "Média" not in cols[0].text:
                dia = cols[0].text.strip()[:2]
                
                def parse_val(col_soup):
                    text = col_soup.text.strip().replace(',', '')
                    if re.fullmatch(r'-?\d+(\.\d+)?', text):
                        return float(text)
                    return None
                
                cobre = parse_val(cols[1])
                zinco = parse_val(cols[2])
                chumbo = parse_val(cols[4])
                niquel = parse_val(cols[6])
                data_list.append({
                    "Ano": year, "Mês": month, "Dia": dia,
                    "Preço Cobre": cobre, "Preço Zinco": zinco,
                    "Preço Chumbo": chumbo, "Preço Níquel": niquel
                })
        df = pd.DataFrame(data_list)
        if not df.empty:
            df["Data"] = pd.to_datetime(df["Ano"].astype(str) + "-" + df["Mês"].astype(str) + "-" + df["Dia"].astype(str), errors="coerce")
            df.drop(columns=["Ano", "Mês", "Dia"], inplace=True)
        return df
    except Exception as e:
        print(f"Erro ao buscar preços de metais (shockmetais): {e}")
        return pd.DataFrame()

def buscar_igp_m(mes: int, ano: int):
    try:
        url = "https://www.dadosdemercado.com.br/indices/igp-m"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        response = requests.get(url, headers=headers, timeout=30)
        if response.status_code != 200:
            return None
        soup = BeautifulSoup(response.text, 'html.parser')
        tabela = soup.find('table')
        if not tabela:
            return None
        ano_str = str(ano)
        linha_ano = None
        for linha in tabela.find_all('tr'):
            if ano_str in linha.text:
                linha_ano = linha
                break
        if not linha_ano:
            return None
        valores = []
        for celula in linha_ano.find_all('td')[1:13]:
            valor_texto = celula.text.strip()
            if valor_texto and valor_texto != '--':
                try:
                    valor = float(valor_texto.replace('%', '').replace(',', '.'))
                    valores.append(valor)
                except:
                    valores.append(None)
            else:
                valores.append(None)
        if 1 <= mes <= 12 and len(valores) >= mes:
            return valores[mes-1]
        return None
    except Exception as e:
        print(f"Erro ao buscar IGP-M: {str(e)}")
        return None

def buscar_ipc(mes: int, ano: int):
    try:
        url = "https://www.inflationtool.com/rates/china/historical"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        response = requests.get(url, headers=headers, timeout=30)
        if response.status_code != 200:
            return None

        soup = BeautifulSoup(response.text, 'html.parser')
        tabela = soup.find('table', id='gtable2')
        if not tabela:
            return None

        linhas = tabela.find_all('tr')
        dados_por_ano = {}

        for linha in linhas:
            colunas = linha.find_all('td')
            if colunas and len(colunas) >= 13:
                ano_linha = colunas[0].text.strip()
                if not ano_linha.isdigit(): continue
                valores = []
                for celula in colunas[1:13]:
                    valor_texto = celula.text.strip()
                    if valor_texto and valor_texto != '--':
                        try:
                            valor = float(valor_texto.replace('%', '').replace(',', '.'))
                            valores.append(valor)
                        except:
                            valores.append(None)
                    else:
                        valores.append(None)
                dados_por_ano[ano_linha] = valores

        ano_str = str(ano)
        if ano_str in dados_por_ano and 1 <= mes <= 12:
            valor_mes = dados_por_ano[ano_str][mes - 1]
            if valor_mes is not None:
                return valor_mes / 100 

        return None

    except Exception as e:
        print(f"Erro ao buscar IPC: {str(e)}")
        return None

def buscar_selic(mes: int, ano: int): 
    try: 
        url = "https://www.bcb.gov.br/api/servico/sitebcb/historicotaxasjuros"
        response = requests.get(url, timeout=30)
        if response.status_code != 200:
            return None, None
        
        df = pd.DataFrame(response.json()['conteudo'])
        # Converte as colunas de data para datetime com fuso horário
        df['DataInicioVigencia'] = pd.to_datetime(df['DataInicioVigencia']).dt.tz_convert(timezone.utc)
        df['DataFimVigencia'] = pd.to_datetime(df['DataFimVigencia']).dt.tz_convert(timezone.utc)
        
        # --- CORREÇÃO AQUI: Define o horário para o FINAL do dia (23:59:59) ---
        ultimo_dia = monthrange(ano, mes)[1]
        data_fim_mes = datetime(ano, mes, ultimo_dia, 23, 59, 59, tzinfo=timezone.utc)
        # ----------------------------------------------------------------------
        
        # Filtra: Vigência começou ANTES do fim do mês E (não acabou OU acabou DEPOIS do fim do mês)
        filtro = ((df['DataInicioVigencia'] <= data_fim_mes) &
                  (df['DataFimVigencia'].isna() | (data_fim_mes <= df['DataFimVigencia'])))
        
        resultado = df[filtro]
        
        if not resultado.empty:
            # Pega a última taxa válida encontrada (caso haja sobreposição estranha)
            resultado = resultado.sort_values(by='DataInicioVigencia', ascending=False)
            meta_selic = float(resultado.iloc[0]['MetaSelic'])
            
            # Cálculo da TBF Estimada
            tbf = (((1 + meta_selic/100) ** (1/12)) - 1) * 1.3 
            return round(meta_selic, 2), round(tbf * 100, 2)
            
        print(f"[AVISO] Selic não encontrada para {mes}/{ano}")
        return None, None

    except Exception as e:
        print(f"Erro ao buscar Selic: {e}")
        return None, None

def buscar_paladio(mes: int, ano: int):
    url = "https://prices.lbma.org.uk/json/palladium_am.json"
    try:
        print(f"\n[INFO] Coletando dados do paládio para {mes:02d}/{ano}...")
        # Timeout aumentado para garantir
        resposta = requests.get(url, timeout=45)
        resposta.raise_for_status()
        dados = resposta.json()

        valores = [
            item["v"][0]
            for item in dados
            if isinstance(item.get("v"), list) and len(item["v"]) > 0
            and isinstance(item["v"][0], (int, float))
            and item.get("d")
            and datetime.strptime(item["d"], "%Y-%m-%d").month == mes
            and datetime.strptime(item["d"], "%Y-%m-%d").year == ano
        ]

        if valores:
            media = round(mean(valores), 2)
            print(f"[OK] Média do paládio ({mes:02d}/{ano}): {media} USD/oz")
            return media
        else:
            print(f"[AVISO] Nenhum valor encontrado para {mes:02d}/{ano}")
            return None

    except Exception as e:
        print(f"[ERRO] Falha ao buscar dados do paládio: {e}")
        return None

    
def coletar_indicadores(mes_nome_completo: str, ano_input: int):
    meses_map_numerico = {
        "Janeiro": 1, "Fevereiro": 2, "Março": 3, "Abril": 4, "Maio": 5, "Junho": 6,
        "Julho": 7, "Agosto": 8, "Setembro": 9, "Outubro": 10, "Novembro": 11, "Dezembro": 12
    }
    mes_num = meses_map_numerico.get(mes_nome_completo)
    
    if mes_num is None:
        print(f"Nome do mês inválido: {mes_nome_completo}")
        return pd.DataFrame()

    with ThreadPoolExecutor(max_workers=7) as executor:
        futuros = {
            "dolar": executor.submit(buscar_cotacao_media_api, mes_num, ano_input, "USD"),
            "euro": executor.submit(buscar_cotacao_media_api, mes_num, ano_input, "EUR"),
            "metais": executor.submit(get_all_prices, mes_num, ano_input),
            "igpm": executor.submit(buscar_igp_m, mes_num, ano_input),
            "ipc": executor.submit(buscar_ipc, mes_num, ano_input),
            "selic": executor.submit(buscar_selic, mes_num, ano_input),
            "paladio": executor.submit(buscar_paladio, mes_num, ano_input)
        }

        resultados = {}
        TIMEOUT_SECONDS = 90

        for nome, f in futuros.items():
            try:
                resultados[nome] = f.result(timeout=TIMEOUT_SECONDS)
                print(f"[OK] Coleta de '{nome}' concluída.")
            except Exception as e:
                print(f"[ERRO] Falha ao coletar '{nome}': {e}")
                resultados[nome] = None

    metais = resultados.get("metais", pd.DataFrame())
    igpm = resultados.get("igpm")
    ipc = resultados.get("ipc")
    selic_result = resultados.get("selic")
    selic, tbf_calc = selic_result if selic_result else (None, None)
    paladio = resultados.get("paladio")

    dolar_medio = resultados.get("dolar")
    euro_medio = resultados.get("euro")
    
    media_metal = {}
    if metais is not None and not metais.empty:
        for col in ["Preço Cobre", "Preço Zinco", "Preço Chumbo", "Preço Níquel"]:
            if col in metais.columns:
                media_metal[col.replace("Preço ", "")] = metais[col].mean()

    historico = pd.DataFrame([{
        "Ano": ano_input,
        "Mês": MESES_MAP[mes_nome_completo], 
        "Data Consulta": datetime.now().strftime("%Y-%m-%d"),
        "IGP-M": igpm,
        "IPC China": ipc,
        "Taxa Selic": selic,
        "TBF Estimada": tbf_calc,
        "Dólar": dolar_medio,
        "Euro": euro_medio,
        "Cobre": media_metal.get("Cobre"),
        "Zinco": media_metal.get("Zinco"),
        "Chumbo": media_metal.get("Chumbo"),
        "Níquel": media_metal.get("Níquel"),
        "Paládio": paladio
    }])

    return historico


def calcular_variacao_percentual(valor_atual, valor_anterior):
    """
    Calcula a variação percentual de forma segura.
    """
    if valor_anterior is None or pd.isna(valor_anterior) or valor_anterior == 0:
        return None
    if valor_atual is None or pd.isna(valor_atual):
        return None
    try:
        val_atual_float = float(valor_atual)
        val_ant_float = float(valor_anterior)
        
        if val_ant_float == 0:
             return None
             
        return (val_atual_float - val_ant_float) / val_ant_float
    except (TypeError, ZeroDivisionError, ValueError):
        return None 
    except Exception as e:
        print(f"Erro ao calcular variação: {e}")
        return None

def coletar_e_calcular_variacoes_indicadores(mes_input_nome: str, ano_input: int):
    print(f"[INFO] Coletando dados para {mes_input_nome}/{ano_input}...")

    meses_ordem = list(MESES_MAP.keys())

    # 1. Coleta Mês Atual
    df_atual = coletar_indicadores(mes_input_nome, ano_input)
    if df_atual.empty or df_atual.iloc[0].isnull().all():
        print("❌ Não foi possível coletar dados para o mês atual.")
        return pd.DataFrame()
    print("[OK] Dados do mês atual coletados.")

    # 2. Define Mês Anterior
    mes_num_atual_idx = meses_ordem.index(mes_input_nome)
    mes_num_atual = mes_num_atual_idx + 1 # 1 a 12

    if mes_num_atual_idx > 0:
        mes_anterior_nome = meses_ordem[mes_num_atual_idx - 1]
        ano_anterior = ano_input
    else:
        mes_anterior_nome = "Dezembro"
        ano_anterior = ano_input - 1
    
    print(f"[INFO] Buscando mês anterior: {mes_anterior_nome}/{ano_anterior}")

    # 3. Coleta Mês Anterior
    df_anterior = coletar_indicadores(mes_anterior_nome, ano_anterior)
    if df_anterior.empty or df_anterior.iloc[0].isnull().all():
        print(f"⚠️ Dados anteriores não encontrados ({mes_anterior_nome}). Variações serão nulas.")
        df_anterior = pd.DataFrame(columns=df_atual.columns)
        df_anterior.loc[0] = [None] * len(df_atual.columns)

    # 4. Prepara DataFrame de Resultado
    df_resultado = df_atual.copy()
    df_resultado['Mês Ref. Anterior'] = MESES_MAP[mes_anterior_nome]
    df_resultado['Ano Ref. Anterior'] = ano_anterior

    # --- CÁLCULOS DE VARIAÇÃO PADRÃO ---
    valor_dolar_atual = df_atual.iloc[0].get("Dólar")
    valor_dolar_anterior = df_anterior.iloc[0].get("Dólar")

    # A) Metais LME (Cobre, Zinco, Níquel, Chumbo)
    colunas_metais = ["Cobre", "Zinco", "Níquel", "Chumbo"]
    for col in colunas_metais:
        nova_col = f"Variação LME - {col}"
        valor_atual = df_atual.iloc[0].get(col)
        valor_anterior = df_anterior.iloc[0].get(col)
        
        if pd.notna(valor_atual) and pd.notna(valor_dolar_atual) and pd.notna(valor_anterior) and pd.notna(valor_dolar_anterior):
             var_lme = calcular_variacao_percentual(
                (valor_atual * valor_dolar_atual),
                (valor_anterior * valor_dolar_anterior)
            )
             df_resultado[nova_col] = var_lme
        else:
             df_resultado[nova_col] = None

    # B) Ativos Simples (Moedas e Paládio)
    colunas_simples = ["Dólar", "Euro", "Paládio"]
    for col in colunas_simples:
        valor_atual = df_atual.iloc[0].get(col)
        valor_anterior = df_anterior.iloc[0].get(col)
        df_resultado[f"Variação {col}"] = calcular_variacao_percentual(valor_atual, valor_anterior)

    # C) Latão (Composto)
    cobre_atual = df_atual.iloc[0].get("Cobre")
    zinco_atual = df_atual.iloc[0].get("Zinco")
    cobre_ant = df_anterior.iloc[0].get("Cobre")
    zinco_ant = df_anterior.iloc[0].get("Zinco")

    latão_atual_val = (0.6 * cobre_atual + 0.4 * zinco_atual) * valor_dolar_atual if pd.notna(cobre_atual) and pd.notna(zinco_atual) and pd.notna(valor_dolar_atual) else None
    latão_anterior_val = (0.6 * cobre_ant + 0.4 * zinco_ant) * valor_dolar_anterior if pd.notna(cobre_ant) and pd.notna(zinco_ant) and pd.notna(valor_dolar_anterior) else None

    df_resultado["Variação LME - Latão"] = calcular_variacao_percentual(latão_atual_val, latão_anterior_val)
    
    # --- D) LÓGICA DA PRATA (Yahoo Finance) ---
    print("--- Buscando dados da Prata (Yahoo Finance) ---")
    
    # Busca Preço Absoluto e Variação
    preco_prata, var_prata = buscar_dados_prata_yfinance(mes_num_atual, ano_input)
    
    # Salva
    df_resultado["Prata"] = preco_prata
    df_resultado["Variação LME - Prata"] = var_prata
    
    # (Removido CBOT - Prata como solicitado)

    # --- OUTROS INDICADORES ESPECÍFICOS ---
    var_zinco = df_resultado.get("Variação LME - Zinco", pd.Series([None])).iloc[0]
    var_latao = df_resultado.get("Variação LME - Latão", pd.Series([None])).iloc[0]
    var_cobre = df_resultado.get("Variação LME - Cobre", pd.Series([None])).iloc[0]
    
    df_resultado["SMM Zinco"] = (var_zinco * 1.012) if pd.notna(var_zinco) else None
    df_resultado["SMM Latão"] = (var_latao * 1.012) if pd.notna(var_latao) else None
    
    # Cobre Prata segue a variação do Cobre
    df_resultado["Variação LME - Cobre Prata"] = var_cobre
    
    # =========================================================================
    # 🧹 ORGANIZAÇÃO VISUAL DAS COLUNAS (ORDEM LÓGICA)
    # =========================================================================
    
    colunas_ordenadas = [
        # 1. Cabeçalho
        "Ano", "Mês", "Data Consulta",
        
        # 2. Indicadores Macro
        "IGP-M", "IPC China", "Taxa Selic", "TBF Estimada",
        "Dólar", "Euro",
        
        # 3. Preços Metais (Valores Absolutos)
        "Cobre", "Zinco", "Chumbo", "Níquel", "Paládio", 
        "Prata", # <--- Nova coluna de valor absoluto
        
        # 4. Referência Anterior
        "Mês Ref. Anterior", "Ano Ref. Anterior",
        
        # 5. Variações Metais
        "Variação LME - Cobre", 
        "Variação LME - Zinco", 
        "Variação LME - Níquel", 
        "Variação LME - Chumbo",
        
        # 6. Variações Macro
        "Variação Dólar", 
        "Variação Euro", 
        "Variação Paládio",
        
        # 7. Variações Compostos/Específicos
        "Variação LME - Latão",
        "Variação LME - Prata", 
        "SMM Zinco", 
        "SMM Latão",
        "Variação LME - Cobre Prata"
    ]

    # Concatena o mês atual com o histórico
    df_final = pd.concat([df_resultado, df_anterior], ignore_index=True)

    # --- APLICA A ORDEM ---
    # Filtra apenas colunas que realmente existem no DF (segurança contra erros)
    cols_existentes = [c for c in colunas_ordenadas if c in df_final.columns]
    
    # Pega qualquer coluna extra que o sistema criou mas não listamos (para não perder dados)
    cols_extras = [c for c in df_final.columns if c not in cols_existentes]

    # Retorna na ordem organizada + extras no final
    return df_final[cols_existentes + cols_extras]


# --- Substitua em Funções/indicadores_economicos.py ---

# --- Substitua em Funções/indicadores_economicos.py ---

def atualizar_historico_indicadores(df_historico: pd.DataFrame, df_novos_indicadores: pd.DataFrame) -> pd.DataFrame:
    print(f"=== ATUALIZANDO HISTÓRICO (MODO TEXTO FORÇADO) ===")
    
    if df_novos_indicadores.empty:
        return df_historico.copy()
        
    df_mes_atual = df_novos_indicadores.iloc[[0]].copy()
    
    # Validação básica
    if df_mes_atual.empty or pd.isna(df_mes_atual['Mês'].iloc[0]):
         return df_historico.copy()

    # Concatena histórico antigo com o novo mês
    if df_historico.empty:
        df_completo = df_mes_atual
    else:
        df_completo = pd.concat([df_historico, df_mes_atual], ignore_index=True)
        # Remove duplicatas (mantém a versão mais recente do mês se houver repetido)
        df_completo = df_completo.drop_duplicates(subset=["Ano", "Mês"], keep='last')
    
    # --- ORDENAÇÃO ---
    meses_ordem = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6, 
                   "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}
    try:
        if 'Mês' in df_completo.columns:
            df_completo['mes_temp'] = df_completo['Mês'].map(lambda x: meses_ordem.get(str(x).lower().strip(), 0))
            df_completo.sort_values(by=['Ano', 'mes_temp'], inplace=True)
            df_completo.drop(columns=['mes_temp'], inplace=True)
    except Exception as e:
        print(f"Aviso na ordenação: {e}")

    # --- FORMATAÇÃO BLINDADA (TEXTO COM VÍRGULA) ---
    # Colunas que NÃO devem ser mexidas (são texto ou data ou inteiro puro)
    cols_ignorar = ['Ano', 'Mês', 'Data Consulta', 'Mês Ref. Anterior', 'Ano Ref. Anterior']

    def forcar_formato_ptbr(valor):
        """
        Recebe qualquer coisa (float, string com ponto, string com vírgula)
        e devolve UMA STRING com vírgula decimal.
        """
        if pd.isna(valor) or str(valor).strip() == '':
            return ""
        
        val_str = str(valor).strip()
        
        # Se já tiver letra, é texto, devolve como está
        if re.search(r'[a-zA-Z]', val_str): 
            return val_str

        try:
            # 1. Tenta limpar para float Python
            # Se for "2.500,00" (milhar ponto, decimal virgula) -> Tira ponto, troca virgula
            # Se for "2500.00" (python) -> Mantém
            # Se for "2,5" (texto simples) -> Troca virgula por ponto
            
            limpo = val_str
            if ',' in limpo and '.' in limpo: # Caso misto: 1.000,00
                limpo = limpo.replace('.', '').replace(',', '.')
            elif ',' in limpo: # Caso BR simples: 2,5
                limpo = limpo.replace(',', '.')
            
            val_float = float(limpo)
            
            # 2. Converte para string BR (vírgula)
            # %.4f garante 4 casas decimais. rstrip remove zeros excessivos.
            # Ex: 2.5 -> "2,5" | 0.005123 -> "0,0051"
            # O replace('.', ',') final garante que vai virar texto pro Sheets
            texto_formatado = f"{val_float:.10f}".rstrip('0').rstrip('.').replace('.', ',')
            
            return texto_formatado
        except:
            # Se der erro na conversão, devolve o original como texto
            return str(valor)

    # Aplica a formatação célula por célula nas colunas de valores
    for col in df_completo.columns:
        if col not in cols_ignorar:
            df_completo[col] = df_completo[col].apply(forcar_formato_ptbr)
            # Garante que o DataFrame final seja todo de String (Object)
            df_completo[col] = df_completo[col].astype(str)

    print(f"Histórico formatado e blindado. Linhas: {len(df_completo)}")
    return df_completo

def buscar_dados_prata_yfinance(mes_atual: int, ano_atual: int):
    """
    Busca a Prata (SI=F) no Yahoo Finance.
    Retorna uma tupla: (Preço_Médio_Absoluto, Variação_Decimal)
    Exemplo: (30.50, 0.034) -> Preço $30.50, Variação +3.4%
    """
    try:
        ticker = "SI=F"
        
        # Datas Mês Atual (Dia 1 ao 28 para segurança)
        inicio_atual = f"{ano_atual}-{mes_atual:02d}-01"
        fim_atual = f"{ano_atual}-{mes_atual:02d}-28"
        
        # Datas Mês Anterior
        if mes_atual == 1:
            mes_ant = 12
            ano_ant = ano_atual - 1
        else:
            mes_ant = mes_atual - 1
            ano_ant = ano_atual
            
        inicio_ant = f"{ano_ant}-{mes_ant:02d}-01"
        fim_ant = f"{ano_ant}-{mes_ant:02d}-28"

        # Baixa dados (progress=False para não sujar o log)
        df_atual = yf.download(ticker, start=inicio_atual, end=fim_atual, progress=False)
        df_ant = yf.download(ticker, start=inicio_ant, end=fim_ant, progress=False)

        # Verifica se baixou algo
        if df_atual.empty or df_ant.empty:
            print(f"⚠️ Aviso: Dados de Prata não encontrados (Yahoo).")
            return 0.0, 0.0

        # Função interna para extrair o número puro (evita erro 'Series is ambiguous')
        def extrair_media_segura(df):
            if 'Close' in df.columns: val = df['Close']
            else: val = df.iloc[:, 0] # Pega primeira coluna se não achar Close
            
            media = val.mean()
            
            # Se for Series/DataFrame, pega o valor float dentro
            if isinstance(media, (pd.Series, pd.DataFrame)):
                if media.empty: return 0.0
                return float(media.values[0])
            return float(media)

        media_atual = extrair_media_segura(df_atual)
        media_ant = extrair_media_segura(df_ant)

        if media_ant == 0: return media_atual, 0.0

        # Calcula variação
        variacao = (media_atual / media_ant) - 1
        
        print(f"⚪ Prata (SI=F): Média Ant=${media_ant:.2f} | Atual=${media_atual:.2f} | Var={variacao:.2%}")
        
        return float(media_atual), float(variacao)

    except Exception as e:
        print(f"❌ Erro crítico ao buscar Prata: {e}")
        return 0.0, 0.0