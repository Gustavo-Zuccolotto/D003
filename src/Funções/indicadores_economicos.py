import pandas as pd
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta, timezone
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
import re
from statistics import mean
import yfinance as yf
import streamlit as st

MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

def obter_primeiro_ultimo_dia(mes: int, ano: int):
    primeiro_dia = datetime(ano, mes, 1)
    ultimo_dia = (primeiro_dia.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return primeiro_dia.strftime("%d/%m/%Y"), ultimo_dia.strftime("%d/%m/%Y")

def buscar_cotacao_media_api(mes: int, ano: int, moeda_simbolo: str) -> float | None:
    """
    [SUBSTITUIÇÃO DE EMERGÊNCIA - BCB CAIU]
    Busca a cotação média mensal usando Yahoo Finance.
    Mantém a mesma assinatura da função original para não quebrar o app.
    """
    print(f"⚠️ [MODO CONTINGÊNCIA] Buscando {moeda_simbolo} no Yahoo Finance (BCB fora do ar)...")
    
    try:
        # 1. Mapeia os símbolos que o seu app manda (USD/EUR) para o Yahoo (BRL=X/EURBRL=X)
        if moeda_simbolo == 'USD':
            ticker = "BRL=X"  # Dólar para Real
        elif moeda_simbolo == 'EUR':
            ticker = "EURBRL=X" # Euro para Real
        else:
            print(f"[ERRO] Moeda desconhecida para Yahoo: {moeda_simbolo}")
            return None

        # 2. Define as datas para pegar o mês inteiro
        # O yfinance precisa do formato YYYY-MM-DD
        data_inicio = f"{ano}-{mes:02d}-01"
        
        # Para pegar o mês cheio, o 'end' deve ser o primeiro dia do mês SEGUINTE
        if mes == 12:
            data_fim = f"{ano+1}-01-01"
        else:
            data_fim = f"{ano}-{mes+1:02d}-01"

        # 3. Baixa os dados (silenciosamente)
        df = yf.download(ticker, start=data_inicio, end=data_fim, progress=False)

        if df.empty:
            print(f"[AVISO] Yahoo Finance não retornou dados para {moeda_simbolo} em {mes}/{ano}")
            return None

        # 4. Calcula a Média (garantindo que pega a coluna certa)
        # O yfinance às vezes muda o nome da coluna de 'Close' para 'Adj Close' ou o próprio ticker
        coluna_valor = 'Close'
        if 'Close' not in df.columns:
             # Se não achar 'Close', pega a primeira coluna numérica disponível
             coluna_valor = df.columns[0]
        
        # Calcula a média do mês
        media = df[coluna_valor].mean()
            
        # Garante que é um número puro do Python (float) e não um objeto Pandas
        if hasattr(media, 'item'):
            media = media.item()
            
        val_final = round(float(media), 4)
        print(f"[OK] Média ({moeda_simbolo}) Yahoo: {val_final}")
        
        return val_final

    except Exception as e:
        print(f"[ERRO CRÍTICO] Falha no Yahoo Finance para {moeda_simbolo}: {e}")
        return None


def get_all_prices(month: int, year: int):
    """
    Busca APENAS a linha de 'Média Mensal' do site Shock Metais.
    Retorna um DataFrame compatível com o sistema (Preço Cobre, Preço Zinco, etc).
    """
    try:
        url = f'https://shockmetais.com.br/lme/{month}-{year}'
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        
        # 1. Conexão robusta (ignora SSL)
        response = requests.get(url, headers=headers, timeout=30, verify=False)
        
        if response.status_code != 200:
            print(f"[AVISO] Shockmetais retornou status {response.status_code}")
            return pd.DataFrame()

        soup = BeautifulSoup(response.content, "html.parser")
        table = soup.find('tbody')
        if not table:
            return pd.DataFrame()
            
        rows = table.find_all('tr')
        data_list = []
        
        # Helper de Limpeza BRASILEIRO (Específico para a linha de Média do site)
        # Ex do site: "9.952,73" -> Transforma em float 9952.73
        def clean_val_br(col_soup):
            if not col_soup: return None
            s = col_soup.text.strip()
            if 'FERIADO' in s.upper() or s == '-' or s == '': 
                return None
            
            # Remove caracteres de moeda e espaços
            s = s.replace('US$', '').replace('R$', '').strip()

            try:
                # LÓGICA HÍBRIDA (Resolve o erro 10.696 vs 10,696)
                if ',' in s and '.' in s:
                    if s.find(',') > s.find('.'): 
                        # É BR: 10.000,00 -> Tira ponto, troca vírgula
                        return float(s.replace('.', '').replace(',', '.'))
                    else:
                        # É US: 10,000.00 -> Tira vírgula, mantém ponto
                        return float(s.replace(',', ''))
                elif ',' in s:
                    # Só vírgula (2,5) -> Assume decimal BR
                    return float(s.replace(',', '.'))
                
                # Só ponto ou sem nada -> Python entende direto
                return float(s)
            except:
                return None

        # Varre as linhas procurando a "Média Mensal"
        for row in rows:
            cols = row.find_all('td')
            if not cols: continue
            
            texto_primeira_coluna = cols[0].text.strip()
            
            # AQUI ESTÁ A MÁGICA: Só pega se for a linha de Média Mensal
            if "Média Mensal" in texto_primeira_coluna:
                
                # Extração (Índices baseados na tabela do site)
                # 0: Label, 1: Cobre, 2: Zinco, 3: Alumínio, 4: Chumbo, 6: Níquel
                cobre = clean_val_br(cols[1])
                zinco = clean_val_br(cols[2])
                chumbo = clean_val_br(cols[4])
                niquel = clean_val_br(cols[6])
                
                # Se achou valores, salva e PARA o loop (só queremos essa linha)
                if any(v is not None for v in [cobre, zinco, chumbo, niquel]):
                    data_list.append({
                        "Ano": year, 
                        "Mês": month, 
                        # Mantém as MESMAS chaves que o sistema espera
                        "Preço Cobre": cobre, 
                        "Preço Zinco": zinco,
                        "Preço Chumbo": chumbo, 
                        "Preço Níquel": niquel
                    })
                    break 

        df = pd.DataFrame(data_list)
        
        # O sistema espera um DataFrame, mesmo que de 1 linha.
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
                            # Converte string "%" para float numérico (ex: 0.5)
                            valor = float(valor_texto.replace('%', '').replace(',', '.'))
                            valores.append(valor)
                        except:
                            valores.append(None)
                    else:
                        valores.append(None)
                dados_por_ano[ano_linha] = valores

        ano_str = str(ano)
        
        if ano_str in dados_por_ano and 1 <= mes <= 12:
            lista_valores = dados_por_ano[ano_str]
            meses_para_acumular = lista_valores[:mes]
            
            
            fator_acumulado = 1.0
            dados_validos = False
            
            for i, val in enumerate(meses_para_acumular):
                if val is not None:
                    fator_anterior = fator_acumulado
                    fator_acumulado *= (1 + (val / 100.0))
                    dados_validos = True
                    # Mostra passo a passo
                    print(f"   -> Mês {i+1}: {val}% | Acumulado: {fator_anterior:.6f} * {(1 + val/100):.6f} = {fator_acumulado:.6f}")
            
            if dados_validos:
                final = fator_acumulado - 1.0
                print(f"[DEBUG IPC] Resultado Final YTD: {final:.6f} ({final*100:.4f}%)\n")
                return final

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

    res_aluminio = resultados.get("aluminio")
    preco_aluminio = res_aluminio[0] if res_aluminio else None

    dolar_medio = resultados.get("dolar")
    euro_medio = resultados.get("euro")

   
    # --- TRAVA DE SEGURANÇA: GARANTE QUE DÓLAR < EURO ---
    if dolar_medio and euro_medio and dolar_medio > euro_medio:
        print(f"⚠️ [AUTO-CORREÇÃO] Dólar ({dolar_medio}) veio maior que Euro ({euro_medio}). Destrocando...")
        dolar_medio, euro_medio = euro_medio, dolar_medio
    # -----------------------------------------------------
    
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
        "Paládio": paladio,
        "Alumínio": preco_aluminio  # <--- ADICIONADO NA COLUNA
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
    
@st.cache_data

def coletar_e_calcular_variacoes_indicadores(mes_input_nome: str, ano_input: int):
    # --- FIX DE SEGURANÇA: Remove decimais (.0) do ano ---
    try:
        ano_input = int(float(ano_input))
    except:
        pass 

    print(f"[INFO] Coletando dados para {mes_input_nome}/{ano_input}...")

    meses_ordem = list(MESES_MAP.keys())

    # 1. Coleta Mês ATUAL (Para Indexadores YTD e Referência)
    df_atual = coletar_indicadores(mes_input_nome, ano_input)
    
    if df_atual.empty or df_atual.iloc[0].isnull().all():
        print("❌ Não foi possível coletar dados para o mês atual.")
        return pd.DataFrame()

    # 2. Coleta BASE FIXA (Dezembro do Ano Anterior) - Para Cálculo YTD dos Indexadores
    mes_base_nome = "Dezembro"
    ano_base = int(ano_input - 1) 
    
    df_base = coletar_indicadores(mes_base_nome, ano_base)
    
    usou_fallback = False
    if df_base.empty or df_base.iloc[0].isnull().all():
        print(f"⚠️ Base YTD (Dez/{ano_base}) não encontrada. Usando mês anterior como fallback.")
        idx = meses_ordem.index(mes_input_nome)
        if idx > 0:
            df_base = coletar_indicadores(meses_ordem[idx-1], ano_input)
        else:
            df_base = df_atual
        usou_fallback = True

    # 3. Coleta MÊS IMEDIATAMENTE ANTERIOR (M-1) - Para Commodities (Custo Reposição)
    # Define quem é o mês anterior
    idx_atual = meses_ordem.index(mes_input_nome)
    if idx_atual == 0: # Se for Janeiro, M-1 é Dezembro do ano passado
        mes_ant_nome = "Dezembro"
        ano_ant = ano_input - 1
    else:
        mes_ant_nome = meses_ordem[idx_atual - 1]
        ano_ant = ano_input

    # Se M-1 for igual a Base (Dezembro), usamos o df_base. Se não, coletamos.
    if mes_ant_nome == "Dezembro" and ano_ant == ano_base:
        df_anterior_imediato = df_base.copy()
        print(f"[INFO] Mês anterior é Dezembro (igual a base). Reutilizando.")
    else:
        print(f"[INFO] Coletando Mês Anterior específico: {mes_ant_nome}/{ano_ant}")
        df_anterior_imediato = coletar_indicadores(mes_ant_nome, ano_ant)
    
    # Marcação visual para debug e processamento
    if not df_anterior_imediato.empty:
        df_anterior_imediato['Tipo_Linha'] = 'ANTERIOR_IMEDIATO'

    # 4. Prepara DataFrame de Resultado (Cálculos de Variação YTD continuam sendo Atual vs Base Dezembro)
    df_resultado = df_atual.copy()
    df_resultado['Tipo_Linha'] = 'ATUAL'
    mes_ref_real = mes_base_nome if not usou_fallback else "Mês Anterior (Fallback)"
    df_resultado['Mês Ref. Anterior'] = mes_ref_real
    df_resultado['Ano Ref. Anterior'] = ano_base

    # --- CÁLCULOS DE VARIAÇÃO (YTD - ACUMULADO: ATUAL vs BASE) ---
    v_dol_at = df_atual.iloc[0].get("Dólar")
    v_dol_base = df_base.iloc[0].get("Dólar")

    # A) Metais LME (Cobre, Zinco, Níquel, Chumbo) - Variação para fins informativos ou indexadores atípicos
    for col in ["Cobre", "Zinco", "Níquel", "Chumbo"]:
        v_at = df_atual.iloc[0].get(col)
        v_base = df_base.iloc[0].get(col)
        
        if pd.notna(v_at) and pd.notna(v_base) and pd.notna(v_dol_at) and pd.notna(v_dol_base):
             df_resultado[f"Variação LME - {col}"] = calcular_variacao_percentual(
                (v_at * v_dol_at), (v_base * v_dol_base)
            )

    # B) Moedas e Paládio
    for col in ["Dólar", "Euro", "Paládio"]:
        df_resultado[f"Variação {col}"] = calcular_variacao_percentual(
            df_atual.iloc[0].get(col), df_base.iloc[0].get(col)
        )

    # C) Latão
    c_at, z_at = df_atual.iloc[0].get("Cobre"), df_atual.iloc[0].get("Zinco")
    c_base, z_base = df_base.iloc[0].get("Cobre"), df_base.iloc[0].get("Zinco")
    
    lat_at = (0.6 * c_at + 0.4 * z_at) * v_dol_at if (pd.notna(c_at) and pd.notna(z_at) and pd.notna(v_dol_at)) else None
    lat_base = (0.6 * c_base + 0.4 * z_base) * v_dol_base if (pd.notna(c_base) and pd.notna(z_base) and pd.notna(v_dol_base)) else None
    
    df_resultado["Variação LME - Latão"] = calcular_variacao_percentual(lat_at, lat_base)
    
    # --- D) PRATA YTD ---
    mes_num = meses_ordem.index(mes_input_nome) + 1
    preco_prata, var_prata = buscar_dados_prata_yfinance(mes_num, ano_input)
    df_resultado["Prata"] = preco_prata
    df_resultado["Variação LME - Prata"] = var_prata

    # 1. Busca os valores
    preco_alu, var_alu = buscar_dados_aluminio_yfinance(mes_num, ano_input)
    
    # 2. Injeta no DataFrame de Resultado
    # Isso garante que a coluna 'Alumínio' na sua planilha tenha um número e não um objeto
    df_resultado["Alumínio"] = preco_alu
    df_resultado["Variação LME - Alumínio"] = var_alu
    
    # --- OUTROS ---
    var_zinco = df_resultado.get("Variação LME - Zinco", pd.Series([None])).iloc[0]
    var_latao = df_resultado.get("Variação LME - Latão", pd.Series([None])).iloc[0]
    var_cobre = df_resultado.get("Variação LME - Cobre", pd.Series([None])).iloc[0]
    
    df_resultado["SMM Zinco"] = (var_zinco * 1.012) if pd.notna(var_zinco) else None
    df_resultado["SMM Latão"] = (var_latao * 1.012) if pd.notna(var_latao) else None
    df_resultado["Variação LME - Cobre Prata"] = var_cobre
    
    # Organização Visual
    colunas_ordenadas = [
        "Ano", "Mês", "Data Consulta", "IGP-M", "IPC China", "Taxa Selic", "TBF Estimada", 
        "Dólar", "Euro", "Cobre", "Zinco", "Chumbo", "Níquel", "Paládio", "Prata", "Alumínio", 
        "Mês Ref. Anterior", "Ano Ref. Anterior",
        "Variação LME - Cobre", "Variação LME - Zinco", "Variação LME - Níquel", "Variação LME - Chumbo",
        "Variação Dólar", "Variação Euro", "Variação Paládio", "Variação LME - Latão", 
        "Variação LME - Prata", "Variação LME - Alumínio", 
        "SMM Zinco", "SMM Latão", "Variação LME - Cobre Prata", "Tipo_Linha"
    ]

    # CONSOLIDAÇÃO FINAL: Atual + Anterior Imediato (M-1) + Base (Dezembro)
    df_base['Tipo_Linha'] = 'BASE_YTD'
    
    # Concatena todos
    df_final = pd.concat([df_resultado, df_anterior_imediato, df_base], ignore_index=True)
    
    # Remove duplicatas mantendo a prioridade (Atual > Anterior > Base) caso sejam iguais
    df_final = df_final.drop_duplicates(subset=['Ano', 'Mês', 'Tipo_Linha'])

    cols_existentes = [c for c in colunas_ordenadas if c in df_final.columns]
    
    return df_final[cols_existentes]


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
            # O replace('.', ',') final garante que vai virar texto pro Excel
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
    Retorna: (Preço_Médio_Absoluto, Variação_Acumulada_Desde_Dez_Ano_Anterior)
    """
    try:
        ticker = "SI=F"
        
        # 1. Datas Mês Atual (Período de Cálculo)
        inicio_atual = f"{ano_atual}-{mes_atual:02d}-01"
        fim_atual = f"{ano_atual}-{mes_atual:02d}-28"
        
        # 2. Datas BASE (Sempre Dezembro do Ano Anterior)
        ano_base = ano_atual - 1
        inicio_base = f"{ano_base}-12-01"
        fim_base = f"{ano_base}-12-31"

        # Baixa dados
        df_atual = yf.download(ticker, start=inicio_atual, end=fim_atual, progress=False)
        df_base = yf.download(ticker, start=inicio_base, end=fim_base, progress=False)

        if df_atual.empty or df_base.empty:
            print(f"⚠️ Aviso: Dados de Prata não encontrados (Atual ou Base).")
            return 0.0, 0.0

        def extrair_media_segura(df):
            if 'Close' in df.columns: val = df['Close']
            else: val = df.iloc[:, 0]
            media = val.mean()
            if isinstance(media, (pd.Series, pd.DataFrame)):
                if media.empty: return 0.0
                return float(media.values[0])
            return float(media)

        media_atual = extrair_media_segura(df_atual)
        media_base = extrair_media_segura(df_base) # Média de Dezembro

        if media_base == 0: return media_atual, 0.0

        # Variação Acumulada (YTD)
        variacao = (media_atual / media_base) - 1
        
        print(f"⚪ Prata YTD: Base(Dez/{ano_base})=${media_base:.2f} | Atual=${media_atual:.2f} | Var={variacao:.2%}")
        
        return float(media_atual), float(variacao)

    except Exception as e:
        print(f"❌ Erro Prata: {e}")
        return 0.0, 0.0
    


def buscar_dados_aluminio_yfinance(mes_atual: int, ano_atual: int):
    """
    Busca Alumínio (ALI=F) e garante o retorno de números puros (float).
    """
    ticker = "ALI=F"
    try:
        # Datas Mês Atual
        inicio_at = f"{ano_atual}-{mes_atual:02d}-01"
        fim_at = f"{ano_atual}-{mes_atual:02d}-28"
        
        # Datas Base (Dezembro anterior)
        ano_base = ano_atual - 1
        inicio_base = f"{ano_base}-12-01"
        fim_base = f"{ano_base}-12-31"

        # Download
        df_at = yf.download(ticker, start=inicio_at, end=fim_at, progress=False)
        df_base = yf.download(ticker, start=inicio_base, end=fim_base, progress=False)

        if df_at.empty or df_base.empty:
            return 0.0, 0.0

        def extrair_valor_numerico(df):
            # O yfinance pode trazer nomes de colunas duplos, isso limpa:
            col = 'Close' if 'Close' in df.columns else df.columns[0]
            val = df[col].mean()
            
            # SEGREDO: Converte Series/Arrays para um float único do Python
            if hasattr(val, 'item'): 
                val = val.item()
            return float(val) if pd.notna(val) else 0.0

        media_at = extrair_valor_numerico(df_at)
        media_base = extrair_valor_numerico(df_base)

        if media_base == 0: return media_at, 0.0
        
        variacao = (media_at / media_base) - 1
        return media_at, variacao

    except Exception as e:
        print(f"❌ Erro Crítico Alumínio: {e}")
        return 0.0, 0.0