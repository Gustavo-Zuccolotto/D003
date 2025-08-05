import pandas as pd
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta, timezone
from calendar import monthrange
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from concurrent.futures import ThreadPoolExecutor
import re
from dateutil.relativedelta import relativedelta 

# Dicionário de meses embutido (necessário aqui também para a função de variação)
MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

def obter_primeiro_ultimo_dia(mes: int, ano: int):
    primeiro_dia = datetime(ano, mes, 1)
    ultimo_dia = (primeiro_dia.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return primeiro_dia.strftime("%d/%m/%Y"), ultimo_dia.strftime("%d/%m/%Y")

# def buscar_cotacoes(mes: int, ano: int, moeda="61"):
#     data_inicio, data_fim = obter_primeiro_ultimo_dia(mes, ano)
#     url = "https://ptax.bcb.gov.br/ptax_internet/consultaBoletim.do?method=consultarBoletim"
#     headers = {
#         "Content-Type": "application/x-www-form-urlencoded",
#         "Referer": "https://ptax.bcb.gov.br/",
#         "User-Agent": "Mozilla/5.0"
#     }
#     data = {
#         "RadOpcao": "1",
#         "DATAINI": data_inicio,
#         "DATAFIM": data_fim,
#         "ChkMoeda": moeda
#     }
#     response = requests.post(url, headers=headers, data=data)
#     if response.status_code != 200:
#         return pd.DataFrame()
#     soup = BeautifulSoup(response.text, "html.parser")
#     table = soup.find("table")
#     if not table:
#         return pd.DataFrame()
#     dados = []
#     for row in table.find_all("tr")[1:]:
#         cols = row.find_all("td")
#         if len(cols) > 3:
#             data = cols[0].text.strip()
#             venda = cols[3].text.strip().replace(",", ".")
#             if venda not in ["A", ""]:
#                 try:
#                     dados.append([data, float(venda)])
#                 except ValueError:
#                     continue
#     nome = "Euro Venda" if moeda == "222" else "Dólar Venda"
#     df = pd.DataFrame(dados, columns=["Data", f"{nome}"])
#     df["Data"] = pd.to_datetime(df["Data"], format="%d/%m/%Y", errors="coerce")
#     return df

def buscar_cotacoes(mes: int, ano: int, moeda="61"):
    data_inicio, data_fim = obter_primeiro_ultimo_dia(mes, ano)
    url = "https://ptax.bcb.gov.br/ptax_internet/consultaBoletim.do?method=consultarBoletim"
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Referer": "https://ptax.bcb.gov.br/",
        "User-Agent": "Mozilla/5.0"
    }
    data = {
        "RadOpcao": "1",
        "DATAINI": data_inicio,
        "DATAFIM": data_fim,
        "ChkMoeda": moeda
    }

    print(f"[INFO] Buscando cotações para moeda {moeda} entre {data_inicio} e {data_fim}...")

    try:
        response = requests.post(url, headers=headers, data=data)
        if response.status_code != 200:
            print(f"[ERRO] Falha na requisição PTAX - Status code: {response.status_code}")
            return pd.DataFrame()

        soup = BeautifulSoup(response.text, "html.parser")
        table = soup.find("table")
        if not table:
            print("[ERRO] Tabela de cotações não encontrada na resposta HTML.")
            return pd.DataFrame()

        dados = []
        for row in table.find_all("tr")[1:]:
            cols = row.find_all("td")
            if len(cols) > 3:
                data = cols[0].text.strip()
                venda = cols[3].text.strip().replace(",", ".")
                if venda not in ["A", ""]:
                    try:
                        dados.append([data, float(venda)])
                    except ValueError:
                        continue

        if not dados:
            print("[ERRO] Nenhum dado válido encontrado na tabela PTAX.")
            return pd.DataFrame()

        nome = "Euro Venda" if moeda == "222" else "Dólar Venda"
        df = pd.DataFrame(dados, columns=["Data", f"{nome}"])
        df["Data"] = pd.to_datetime(df["Data"], format="%d/%m/%Y", errors="coerce")
        print(f"[OK] Cotações de {nome} coletadas com sucesso.")
        return df

    except Exception as e:
        print(f"[ERRO] Exceção ao buscar cotações PTAX: {e}")
        return pd.DataFrame()

def get_all_prices(month: int, year: int):
    try:
        url = f'https://shockmetais.com.br/lme/{month}-{year}'
        response = requests.get(url)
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
                    if text.replace('.', '').isdigit(): 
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
        print(f"Erro ao buscar preços de metais: {e}")
        return pd.DataFrame()

def buscar_igp_m(mes: int, ano: int):
    try:
        url = "https://www.dadosdemercado.com.br/indices/igp-m"
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers)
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
                valor = float(valor_texto.replace('%', '').replace(',', '.'))
                valores.append(valor)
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
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        response = requests.get(url, headers=headers)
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
                valores = []
                for celula in colunas[1:13]:
                    valor_texto = celula.text.strip()
                    if valor_texto and valor_texto != '--':
                        valor = float(valor_texto.replace('%', '').replace(',', '.'))
                    else:
                        valor = None
                    valores.append(valor)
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
        response = requests.get(url)
        if response.status_code != 200:
            return None
        df = pd.DataFrame(response.json()['conteudo'])
        df['DataInicioVigencia'] = pd.to_datetime(df['DataInicioVigencia'])
        df['DataFimVigencia'] = pd.to_datetime(df['DataFimVigencia'])
        ultimo_dia = monthrange(ano, mes)[1]
        data_fim_mes = datetime(ano, mes, ultimo_dia, tzinfo=timezone.utc)
        filtro = ((df['DataInicioVigencia'] <= data_fim_mes) &
                  (df['DataFimVigencia'].isna() | (data_fim_mes < df['DataFimVigencia'])))
        resultado = df[filtro]
        if not resultado.empty:
            meta_selic = resultado.iloc[0]['MetaSelic']
            tbf = (((1 + meta_selic/100) ** (1/12)) - 1) * 1.3 
            return round(meta_selic, 2), round(tbf * 100, 2) 
        return None, None
    except Exception as e:
        print(f"Erro ao buscar Selic: {e}")
        return None, None

def buscar_paladio(mes: int, ano: int):
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--log-level=3")

    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    wait = WebDriverWait(driver, 10)

    def encontrar_tabela_paladio(tabelas):
        texto_chave = "Palladium Prices"
        for tabela in tabelas:
            linhas = tabela.find_elements(By.TAG_NAME, "tr")
            for linha in linhas:
                if any(texto_chave in td.text for td in linha.find_elements(By.TAG_NAME, "td")):
                    return tabela
        return None

    try:
        driver.get("https://www.mastermeltgroup.com/fix-prices/")
        wait.until(EC.element_to_be_clickable((By.ID, "historical-prices"))).click()

        input_data = wait.until(EC.presence_of_element_located((By.ID, "dateselect")))
        ultimo_dia = monthrange(ano, mes)[1]
        data_formatada = f"{ultimo_dia:02d}/{mes:02d}/{ano}"
        input_data.clear()
        input_data.send_keys(data_formatada)

        try:
            tabela_antiga = wait.until(EC.presence_of_element_located(
                (By.CSS_SELECTOR, ".table.table-striped.table-hover.table-condensed.left-all")))
        except:
            tabela_antiga = None

        wait.until(EC.element_to_be_clickable((By.XPATH, '//input[@value="SELECT"]'))).click()

        if tabela_antiga:
            wait.until(EC.staleness_of(tabela_antiga))

        tabelas = wait.until(EC.presence_of_all_elements_located(
            (By.CSS_SELECTOR, ".table.table-striped.table-hover.table-condensed.left-all")))

        tabela_correta = encontrar_tabela_paladio(tabelas)

        valores = []
        if tabela_correta:
            linhas = tabela_correta.find_elements(By.TAG_NAME, "tr")[1:]  # Ignora cabeçalho
            for linha in linhas:
                colunas = linha.find_elements(By.TAG_NAME, "td")
                if len(colunas) >= 2:
                    texto = colunas[1].text.strip()
                    texto_limpo = re.sub(r'[^\d.]', '', texto)  # Remove símbolos não numéricos
                    try:
                        valor = float(texto_limpo)
                        valores.append(valor)
                    except ValueError:
                        continue

        if valores:
            return round(sum(valores)/len(valores), 2)
        return None

    except Exception as e:
        print(f"Erro ao processar: {e}")
        return pd.DataFrame()

    finally:
        driver.quit()

def coletar_indicadores(mes_nome_completo: str, ano_input: int):
    """
    Coleta indicadores econômicos para um dado mês e ano.
    mes_nome_completo deve ser o nome completo do mês (ex: "Janeiro").
    """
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
            "dolar": executor.submit(buscar_cotacoes, mes_num, ano_input, "61"),
            "euro": executor.submit(buscar_cotacoes, mes_num, ano_input, "222"),
            "metais": executor.submit(get_all_prices, mes_num, ano_input),
            "igpm": executor.submit(buscar_igp_m, mes_num, ano_input),
            "ipc": executor.submit(buscar_ipc, mes_num, ano_input),
            "selic": executor.submit(buscar_selic, mes_num, ano_input),
            "paladio": executor.submit(buscar_paladio, mes_num, ano_input)
        }

        resultados = {k: f.result() for k, f in futuros.items()}

        for nome, resultado in resultados.items():
            if resultado is None or (hasattr(resultado, 'empty') and resultado.empty):
                print(f"[ERRO] Indicador '{nome}' retornou vazio ou None para {mes_nome_completo}/{ano_input}.")

    
    df_dolar = resultados["dolar"]
    df_euro = resultados["euro"]
    metais = resultados["metais"]
    igpm = resultados["igpm"]
    ipc = resultados["ipc"]
    selic, tbf_calc = resultados["selic"] if resultados["selic"] else (None, None)
    paladio = resultados["paladio"]

    dolar_medio = df_dolar.iloc[:, 1].mean() if not df_dolar.empty else None
    euro_medio = df_euro.iloc[:, 1].mean() if not df_euro.empty else None
    
    
    media_metal = {}
    if not metais.empty:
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
    Calcula a variação percentual entre dois valores.
    Retorna None se o valor anterior for zero ou inválido.
    """
    if valor_anterior is None or pd.isna(valor_anterior) or valor_anterior == 0:
        return None
    if valor_atual is None or pd.isna(valor_atual):
        return None
    try:
        return (valor_atual-valor_anterior)/valor_anterior # Salva em decimal
    except (TypeError, ZeroDivisionError):
        return None 
    except Exception as e:
        print(f"Erro ao calcular variação: {e}")
        return None

# def coletar_e_calcular_variacoes_indicadores(mes_input_nome: str, ano_input: int):
#     """
#     Coleta os indicadores para o mês atual e o mês anterior,
#     e calcula a variação percentual para cada indicador.
#     Retorna um DataFrame contendo os dados do mês atual e as variações em relação ao mês anterior.
#     """
#     meses_ordem = list(MESES_MAP.keys())
    
#     # 1. Coletar dados do mês atual
#     df_atual = coletar_indicadores(mes_input_nome, ano_input) 
    
#     if df_atual.empty:
#         print("Não foi possível coletar dados para o mês atual. Variações não calculadas.")
#         return pd.DataFrame()

#     # 2. Determinar mês/ano anterior
#     mes_num_atual_idx = meses_ordem.index(mes_input_nome) 

#     if mes_num_atual_idx > 0:
#         mes_anterior_nome = meses_ordem[mes_num_atual_idx - 1]
#         ano_anterior = ano_input
#     else:
#         mes_anterior_nome = "Dezembro"
#         ano_anterior = ano_input - 1
    
#     # 3. Coletar dados do mês anterior
#     df_anterior = coletar_indicadores(mes_anterior_nome, ano_anterior)

#     df_resultado = df_atual.copy()
#     df_resultado['Mês Ref. Anterior'] = MESES_MAP[mes_anterior_nome]
#     df_resultado['Ano Ref. Anterior'] = ano_anterior
    
#     if df_anterior.empty:
#         print(f"Não foi possível coletar dados para o mês anterior ({mes_anterior_nome}/{ano_anterior}). Variações não calculadas.")
#         for col_name in ["Dólar Médio", "Euro Médio", "Cobre", "Zinco", "Chumbo", "Níquel", "Paládio", "IGP-M", "IPC China", "Taxa Selic", "TBF Estimada"]:
#              df_resultado[f'Variação {col_name} (%)'] = None
#         return df_resultado

#     # 4. Calcular variações para cada indicador
#     for col_name in ["Dólar Médio", "Euro Médio", "Cobre", "Zinco", "Chumbo", "Níquel", "Paládio", "IGP-M", "IPC China", "Taxa Selic", "TBF Estimada"]:
#         valor_atual = df_atual.iloc[0].get(col_name)
#         valor_anterior = df_anterior.iloc[0].get(col_name)
        
#         variacao = calcular_variacao_percentual(valor_atual, valor_anterior)
#         df_resultado[f'Variação {col_name} (%)'] = variacao

#     return df_resultado

def coletar_e_calcular_variacoes_indicadores(mes_input_nome: str, ano_input: int):
    """
    Coleta os indicadores para o mês atual e o mês anterior,
    e calcula a variação percentual para cada indicador.
    Retorna um DataFrame contendo os dados do mês atual e as variações em relação ao mês anterior.
    """
    print(f"[INFO] Coletando dados para {mes_input_nome}/{ano_input}...")

    meses_ordem = list(MESES_MAP.keys())

    # 1. Coletar dados do mês atual
    df_atual = coletar_indicadores(mes_input_nome, ano_input)
    if df_atual.empty:
        print("❌ Não foi possível coletar dados para o mês atual. Variações não calculadas.")
        return pd.DataFrame()
    print("[OK] Dados do mês atual coletados com sucesso.")

    # 2. Determinar mês/ano anterior
    mes_num_atual_idx = meses_ordem.index(mes_input_nome)
    if mes_num_atual_idx > 0:
        mes_anterior_nome = meses_ordem[mes_num_atual_idx - 1]
        ano_anterior = ano_input
    else:
        mes_anterior_nome = "Dezembro"
        ano_anterior = ano_input - 1
    print(f"[INFO] Mês anterior identificado: {mes_anterior_nome}/{ano_anterior}")

    # 3. Coletar dados do mês anterior
    df_anterior = coletar_indicadores(mes_anterior_nome, ano_anterior)
    if df_anterior.empty:
        print(f"⚠️ Não foi possível coletar dados para o mês anterior ({mes_anterior_nome}/{ano_anterior}). Variações não calculadas.")
    
    df_resultado = df_atual.copy()
    df_resultado['Mês Ref. Anterior'] = MESES_MAP[mes_anterior_nome]
    df_resultado['Ano Ref. Anterior'] = ano_anterior

    valor_dolar_atual = df_atual.iloc[0].get("Dólar")
    valor_dolar_anterior = df_anterior.iloc[0].get("Dólar")
#--------------- TESTE ---------------#
    # Calcula as variações dos metais
    colunas_desejadas = ["Cobre", "Zinco", "Níquel", "Chumbo"]
    for col in colunas_desejadas:
        nova_col = f"Variação LME - {col}"
        valor_atual = df_atual.iloc[0].get(col)
        valor_anterior = df_anterior.iloc[0].get(col)
        df_resultado[nova_col] = (
            (valor_atual * valor_dolar_atual) /
            (valor_anterior * valor_dolar_anterior) - 1
        )
# Calcula as variações do dólar e do euro
    colunas_variacao = ["Dólar", "Euro", "Paládio"]
    for col in colunas_variacao:
        valor_atual = df_atual.iloc[0].get(col)
        valor_anterior = df_anterior.iloc[0].get(col)
        df_resultado[f"Variação {col}"] = (valor_atual-valor_anterior)/valor_anterior
# Calcula a LME Latão
    latão_atual = (0.6 * df_atual["Cobre"] + 0.4 * df_atual["Zinco"]) * df_atual["Dólar"]
    latão_anterior = (0.6 * df_anterior["Cobre"] + 0.4 * df_anterior["Zinco"]) * df_anterior["Dólar"]
    df_resultado["Variação LME - Latão"] = ((latão_atual / latão_anterior) - 1)
# Calcula a SMM Zinco, SMM Latão, CBOT Prata e LME Cobre Prata
    df_resultado["SMM Zinco"] = df_resultado["Variação LME - Zinco"] * 1.012
    df_resultado["SMM Latão"] = df_resultado["Variação LME - Latão"] * 1.012
    df_resultado["CBOT - Prata"] = df_resultado["Variação Dólar"]
    df_resultado["Variação LME - Cobre Prata"] = df_resultado["Variação LME - Cobre"]

#--------------- FIM DO TESTE ---------------#
# Não teste ainda, mas ia testar não chamar aquela função toda hora e calcular a variação aqui mesmo


    # colunas = ["Dólar Médio", "Euro Médio", "Cobre", "Zinco", "Chumbo", "Níquel", 
    #            "Paládio", "IGP-M", "IPC China", "Taxa Selic", "TBF Estimada", ]

    # if df_anterior.empty:
    #     for col in colunas:
    #         df_resultado[f'Variação {col} (%)'] = None
    #     return df_resultado

    # # 4. Calcular variações para cada indicador
    # for col_name in colunas:
    #     valor_atual = df_atual.iloc[0].get(col_name)
    #     valor_anterior = df_anterior.iloc[0].get(col_name)

    #     print(f"[DEBUG] Indicador: {col_name} | Atual: {valor_atual} | Anterior: {valor_anterior}")

    #     variacao = calcular_variacao_percentual(valor_atual, valor_anterior)
    #     df_resultado[f'Variação {col_name} (%)'] = variacao

    print("[OK] Cálculo de variações concluído.")
    return df_resultado