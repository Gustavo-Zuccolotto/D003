# import pandas as pd
# import requests
# from bs4 import BeautifulSoup
# from datetime import datetime, timedelta, timezone
# from calendar import monthrange
# from selenium import webdriver
# from selenium.webdriver.chrome.service import Service
# from selenium.webdriver.chrome.options import Options
# from selenium.webdriver.common.by import By
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from webdriver_manager.chrome import ChromeDriverManager
# from concurrent.futures import ThreadPoolExecutor
# import re
# from dateutil.relativedelta import relativedelta 

# def obter_primeiro_ultimo_dia(mes: int, ano: int):
#     primeiro_dia = datetime(ano, mes, 1)
#     ultimo_dia = (primeiro_dia.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
#     return primeiro_dia.strftime("%d/%m/%Y"), ultimo_dia.strftime("%d/%m/%Y")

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

# def get_all_prices(month: int, year: int):
#     try:
#         url = f'https://shockmetais.com.br/lme/{month}-{year}'
#         response = requests.get(url)
#         soup = BeautifulSoup(response.content, "html.parser")
#         table = soup.find('tbody')
#         if not table:
#             return pd.DataFrame()
#         rows = table.find_all('tr')
#         data_list = []
#         for row in rows:
#             cols = row.find_all('td')
#             if len(cols) >= 8 and "Média" not in cols[0].text:
#                 dia = cols[0].text.strip()[:2]
#                 def parse_val(col): return float(col.text.strip().replace(',', '')) if col.text.strip().replace(',', '').replace('.', '').isdigit() else None
#                 cobre = parse_val(cols[1])
#                 zinco = parse_val(cols[2])
#                 chumbo = parse_val(cols[4])
#                 niquel = parse_val(cols[6])
#                 data_list.append({
#                     "Ano": year, "Mês": month, "Dia": dia,
#                     "Preço Cobre": cobre, "Preço Zinco": zinco,
#                     "Preço Chumbo": chumbo, "Preço Níquel": niquel
#                 })
#         df = pd.DataFrame(data_list)
#         if not df.empty:
#             df["Data"] = pd.to_datetime(df["Ano"].astype(str) + "-" + df["Mês"].astype(str) + "-" + df["Dia"].astype(str), errors="coerce")
#             df.drop(columns=["Ano", "Mês", "Dia"], inplace=True)
#         return df
#     except Exception as e:
#         print(f"Erro ao buscar preços de metais: {e}")
#         return pd.DataFrame()

# def buscar_igp_m(mes: int, ano: int):
#     try:
#         url = "https://www.dadosdemercado.com.br/indices/igp-m"
#         headers = {"User-Agent": "Mozilla/5.0"}
#         response = requests.get(url, headers=headers)
#         if response.status_code != 200:
#             return None
#         soup = BeautifulSoup(response.text, 'html.parser')
#         tabela = soup.find('table')
#         if not tabela:
#             return None
#         ano_str = str(ano)
#         linha_ano = None
#         for linha in tabela.find_all('tr'):
#             if ano_str in linha.text:
#                 linha_ano = linha
#                 break
#         if not linha_ano:
#             return None
#         valores = []
#         for celula in linha_ano.find_all('td')[1:13]:
#             valor_texto = celula.text.strip()
#             if valor_texto and valor_texto != '--':
#                 valor = float(valor_texto.replace('%', '').replace(',', '.'))
#                 valores.append(valor)
#             else:
#                 valores.append(None)
#         if 1 <= mes <= 12 and len(valores) >= mes:
#             return valores[mes-1]
#         return None
#     except Exception as e:
#         print(f"Erro ao buscar IGP-M: {str(e)}")
#         return None


# def buscar_ipc(mes: int, ano: int):
#     try:
#         url = "https://www.inflationtool.com/rates/china/historical"
#         headers = {
#             "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
#                           "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
#         }
#         response = requests.get(url, headers=headers)
#         if response.status_code != 200:
#             return None

#         soup = BeautifulSoup(response.text, 'html.parser')
#         tabela = soup.find('table', id='gtable2')
#         if not tabela:
#             return None

#         linhas = tabela.find_all('tr')
#         dados_por_ano = {}

#         for linha in linhas:
#             colunas = linha.find_all('td')
#             if colunas and len(colunas) >= 13:
#                 ano_linha = colunas[0].text.strip()
#                 valores = []
#                 for celula in colunas[1:13]:
#                     valor_texto = celula.text.strip()
#                     if valor_texto and valor_texto != '--':
#                         valor = float(valor_texto.replace('%', '').replace(',', '.'))
#                     else:
#                         valor = None
#                     valores.append(valor)
#                 dados_por_ano[ano_linha] = valores

#         ano_str = str(ano)
#         if ano_str in dados_por_ano and 1 <= mes <= 12:
#             valor_mes = dados_por_ano[ano_str][mes - 1]
#             if valor_mes is not None:
#                 return valor_mes / 100

#         return None

#     except Exception as e:
#         print(f"Erro ao buscar IPC: {str(e)}")
#         return None


# def buscar_selic(mes: int, ano: int): 
#     try: 
#         url = "https://www.bcb.gov.br/api/servico/sitebcb/historicotaxasjuros"
#         response = requests.get(url)
#         if response.status_code != 200:
#             return None
#         df = pd.DataFrame(response.json()['conteudo'])
#         df['DataInicioVigencia'] = pd.to_datetime(df['DataInicioVigencia'])
#         df['DataFimVigencia'] = pd.to_datetime(df['DataFimVigencia'])
#         ultimo_dia = monthrange(ano, mes)[1]
#         data_fim_mes = datetime(ano, mes, ultimo_dia, tzinfo=timezone.utc)
#         filtro = ((df['DataInicioVigencia'] <= data_fim_mes) &
#                   (df['DataFimVigencia'].isna() | (data_fim_mes < df['DataFimVigencia'])))
#         resultado = df[filtro]
#         if not resultado.empty:
#             meta_selic = resultado.iloc[0]['MetaSelic']
#             tbf = (((1 + meta_selic) ** (1/12)) - 1) * 1.3
#             return round(meta_selic, 2), round(tbf * 100, 2)
#         return None, None
#     except Exception as e:
#         print(f"Erro ao buscar Selic: {e}")
#         return None, None

# def buscar_paladio(mes: int, ano: int):
#     options = Options()
#     options.add_argument("--headless")
#     options.add_argument("--disable-gpu")
#     options.add_argument("--no-sandbox")
#     options.add_argument("--log-level=3")
#     driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
#     wait = WebDriverWait(driver, 10)
#     try:
#         driver.get("https://www.mastermeltgroup.com/fix-prices/")
#         wait.until(EC.element_to_be_clickable((By.ID, "historical-prices"))).click()
#         input_data = wait.until(EC.presence_of_element_located((By.ID, "dateselect")))
#         ultimo_dia = monthrange(ano, mes)[1]
#         input_data.send_keys(f"{ultimo_dia:02d}/{mes:02d}/{ano}")
#         wait.until(EC.element_to_be_clickable((By.XPATH, '//input[@value="SELECT"]'))).click()
#         tabelas = wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".table.table-striped.table-hover.table-condensed.left-all")))
#         valores = []
#         for tabela in tabelas:
#             for linha in tabela.find_elements(By.TAG_NAME, "tr")[1:]:
#                 colunas = linha.find_elements(By.TAG_NAME, "td")
#                 if len(colunas) >= 2:
#                     texto = re.sub(r'[^\d.]', '', colunas[1].text.strip())
#                     try:
#                         valores.append(float(texto))
#                     except ValueError:
#                         continue
#         if valores:
#             return round(sum(valores)/len(valores), 2)
#         return None
#     except Exception as e:
#         print(f"Erro ao buscar Paládio: {e}")
#         return None
#     finally:
#         driver.quit()

# def calcular_variacoes(df_historico, mes_atual, ano_atual):
#     meses_ordem = [
#         "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
#         "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
#     ]
    

#     idx_mes_atual = meses_ordem.index(mes_atual)
    

#     if idx_mes_atual > 0:
#         mes_anterior = meses_ordem[idx_mes_atual - 1]
#         ano_anterior = ano_atual
#     else:
#         mes_anterior = "Dezembro"
#         ano_anterior = ano_atual - 1
    
#     mes_atual_sigla = MESES_MAP[mes_atual]
#     mes_anterior_sigla = MESES_MAP[mes_anterior]
    
#     try:
        
#         valores_atual = df_historico[
#             (df_historico["Ano"] == ano_atual) & 
#             (df_historico["Mês"].str.lower() == mes_atual_sigla.lower())
#         ].iloc[0]
        
        
#         valores_anterior = df_historico[
#             (df_historico["Ano"] == ano_anterior) & 
#             (df_historico["Mês"].str.lower() == mes_anterior_sigla.lower())
#         ].iloc[0]
        
        
#         df_historico["Variação Dólar"] = (
#             (valores_atual["Dólar Médio"] - valores_anterior["Dólar Médio"]) / 
#             valores_anterior["Dólar Médio"] * 100
#         ) if valores_anterior["Dólar Médio"] and valores_atual["Dólar Médio"] else None
        
#         df_historico["Variação Euro"] = (
#             (valores_atual["Euro Médio"] - valores_anterior["Euro Médio"]) / 
#             valores_anterior["Euro Médio"] * 100
#         ) if valores_anterior["Euro Médio"] and valores_atual["Euro Médio"] else None
        
        
#         metais = ["Cobre", "Zinco", "Chumbo", "Níquel", "Paládio"]
#         for metal in metais:
#             col_name = f"Variação {metal}"
#             if metal in valores_atual and metal in valores_anterior:
#                 df_historico[col_name] = (
#                     (valores_atual[metal] - valores_anterior[metal]) / 
#                     valores_anterior[metal] * 100
#                 ) if valores_anterior[metal] and valores_atual[metal] else None
        
#         return df_historico
    
#     except (IndexError, KeyError) as e:
#         print(f"Erro ao calcular variações: {str(e)}")
#         return df_historico

# def coletar_indicadores(ano_input, mes_input):
#     meses_map = {
#         "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
#         "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12
#     }
#     mes_num = meses_map.get(mes_input.lower())
    
#     with ThreadPoolExecutor(max_workers=7) as executor:
#         futuros = {
#             "dolar": executor.submit(buscar_cotacoes, mes_num, ano_input, "61"),
#             "euro": executor.submit(buscar_cotacoes, mes_num, ano_input, "222"),
#             "metais": executor.submit(get_all_prices, mes_num, ano_input),
#             "igpm": executor.submit(buscar_igp_m, mes_num, ano_input),
#             "ipc": executor.submit(buscar_ipc, mes_num, ano_input),
#             "selic": executor.submit(buscar_selic, mes_num, ano_input),
#             "paladio": executor.submit(buscar_paladio, mes_num, ano_input)
#         }

#         resultados = {k: f.result() for k, f in futuros.items()}
    
#     df_dolar = resultados["dolar"]
#     df_euro = resultados["euro"]
#     metais = resultados["metais"]
#     igpm = resultados["igpm"]
#     ipc = resultados["ipc"]
#     selic, tbf_calc = resultados["selic"] if resultados["selic"] else (None, None)
#     paladio = resultados["paladio"]

#     dolar_medio = df_dolar.iloc[:, 1].mean() if not df_dolar.empty else None
#     euro_medio = df_euro.iloc[:, 1].mean() if not df_euro.empty else None
#     media_metal = metais.mean(numeric_only=True) if not metais.empty else {}

#     historico = pd.DataFrame([{
#         "Ano": ano_input,
#         "Mês": mes_input,
#         "Data Consulta": datetime.now().strftime("%Y-%m-%d"),
#         "IGP-M": igpm,
#         "IPC China": ipc,
#         "Taxa Selic": selic,
#         "TBF Estimada": tbf_calc,
#         "Dólar Médio": dolar_medio,
#         "Euro Médio": euro_medio,
#         "Cobre": media_metal.get("Preço Cobre"),
#         "Zinco": media_metal.get("Preço Zinco"),
#         "Chumbo": media_metal.get("Preço Chumbo"),
#         "Níquel": media_metal.get("Preço Níquel"),
#         "Paládio": paladio
#     }])

#     return historico

# #--------------------------

# def calcular_variacao_percentual(valor_atual, valor_anterior):
#     """
#     Calcula a variação percentual entre dois valores.
#     Retorna None se o valor anterior for zero ou None para evitar divisão por zero.
#     """
#     if valor_anterior is None or pd.isna(valor_anterior) or valor_anterior == 0:
#         return None
#     if valor_atual is None or pd.isna(valor_atual):
#         return None
    
#     try:
#         variacao = ((valor_atual - valor_anterior) / valor_anterior) * 100
#         return variacao
#     except (TypeError, ZeroDivisionError):
#         return None # Lida com tipos incompatíveis ou divisão por zero inesperada
#     except Exception as e:
#         print(f"Erro ao calcular variação: {e}")
#         return None

# def coletar_e_calcular_variacoes_indicadores(mes_input: str, ano_input: int):
#     """
#     Coleta os indicadores para o mês atual e o mês anterior,
#     e calcula a variação percentual para cada indicador.
#     """
#     meses_ordem = list(MESES_MAP.keys())
#     mes_num_atual = meses_ordem.index(mes_input) + 1


#     # 1. Coletar dados do mês atual
#     df_atual = coletar_indicadores(mes_input, ano_input)
    
#     if df_atual.empty:
#         print("Não foi possível coletar dados para o mês atual. Variações não calculadas.")
#         return pd.DataFrame()

#     # 2. Determinar mês/ano anterior
#     data_atual = datetime(ano_input, mes_num_atual, 1)
#     data_anterior_dt = data_atual - relativedelta(months=1)
    
#     mes_anterior_num = data_anterior_dt.month
#     ano_anterior = data_anterior_dt.year
#     mes_anterior_nome = list(MESES_MAP.keys())[list(map(lambda x: x[0], MESES_MAP.items())).index(datetime(1, mes_anterior_num, 1).strftime('%b'))]


#     # 3. Coletar dados do mês anterior
#     df_anterior = coletar_indicadores(mes_anterior_nome, ano_anterior)

#     if df_anterior.empty:
#         print(f"Não foi possível coletar dados para o mês anterior ({mes_anterior_nome}/{ano_anterior}). Variações não calculadas.")
#         # Se não há dados anteriores, podemos retornar apenas os dados atuais
#         df_atual['Mês Ref. Anterior'] = None
#         df_atual['Ano Ref. Anterior'] = None
#         for col in df_atual.columns:
#             if 'Médio' in col or 'Taxa' in col or 'IGP-M' in col or 'IPC China' in col:
#                 df_atual[f'Variação {col} (%)'] = None
#         return df_atual


#     # 4. Calcular variações para cada indicador
#     variacoes = {}
    

#     for col in df_atual.columns:
#         if 'Médio' in col or 'Taxa' in col or 'IGP-M' in col or 'IPC China' in col:
#             valor_atual = df_atual[col].iloc[0]
#             valor_anterior = df_anterior[col].iloc[0]
            
#             variacao = calcular_variacao_percentual(valor_atual, valor_anterior)
#             variacoes[f'Variação {col} (%)'] = variacao
    
#     # Criar um DataFrame com os resultados, incluindo dados atuais e variações
#     df_resultado = df_atual.copy()
#     df_resultado['Mês Ref. Anterior'] = mes_anterior_nome
#     df_resultado['Ano Ref. Anterior'] = ano_anterior
    
#     for k, v in variacoes.items():
#         df_resultado[k] = v

#     return df_resultado

# # Dicionário de meses embutido (necessário aqui também para a função de variação)
# MESES_MAP = {
#     "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
#     "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
# }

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
    response = requests.post(url, headers=headers, data=data)
    if response.status_code != 200:
        return pd.DataFrame()
    soup = BeautifulSoup(response.text, "html.parser")
    table = soup.find("table")
    if not table:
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
    nome = "Euro Venda" if moeda == "222" else "Dólar Venda"
    df = pd.DataFrame(dados, columns=["Data", f"{nome}"])
    df["Data"] = pd.to_datetime(df["Data"], format="%d/%m/%Y", errors="coerce")
    return df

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
                # Helper function to parse values safely
                def parse_val(col_soup):
                    text = col_soup.text.strip().replace(',', '')
                    if text.replace('.', '').isdigit(): # Check if it's a valid number format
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
                return valor_mes / 100 # IPC is usually returned as a percentage, convert to decimal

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
            tbf = (((1 + meta_selic/100) ** (1/12)) - 1) * 1.3 # Assuming MetaSelic is already in percentage, convert to decimal for calculation
            return round(meta_selic, 2), round(tbf * 100, 2) # Return TBF as percentage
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
    # Specify the path to chromedriver if it's not in PATH
    # service = Service('/path/to/chromedriver') 
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    wait = WebDriverWait(driver, 10)
    try:
        driver.get("https://www.mastermeltgroup.com/fix-prices/")
        # Use a more robust wait condition for the button
        wait.until(EC.element_to_be_clickable((By.ID, "historical-prices"))).click()
        input_data = wait.until(EC.presence_of_element_located((By.ID, "dateselect")))
        ultimo_dia = monthrange(ano, mes)[1]
        # Clear existing text and then send keys
        input_data.clear()
        input_data.send_keys(f"{ultimo_dia:02d}/{mes:02d}/{ano}")
        wait.until(EC.element_to_be_clickable((By.XPATH, '//input[@value="SELECT"]'))).click()
        # Wait for the table to be visible after selection
        tabelas = wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".table.table-striped.table-hover.table-condensed.left-all")))
        valores = []
        for tabela in tabelas:
            # Check if rows exist before iterating
            rows = tabela.find_elements(By.TAG_NAME, "tr")
            if rows:
                for linha in rows[1:]: # Skip header row
                    colunas = linha.find_elements(By.TAG_NAME, "td")
                    if len(colunas) >= 2:
                        texto = re.sub(r'[^\d.]', '', colunas[1].text.strip())
                        try:
                            valores.append(float(texto))
                        except ValueError:
                            continue
        if valores:
            return round(sum(valores)/len(valores), 2)
        return None
    except Exception as e:
        print(f"Erro ao buscar Paládio: {e}")
        return None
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
    
    df_dolar = resultados["dolar"]
    df_euro = resultados["euro"]
    metais = resultados["metais"]
    igpm = resultados["igpm"]
    ipc = resultados["ipc"]
    selic, tbf_calc = resultados["selic"] if resultados["selic"] else (None, None)
    paladio = resultados["paladio"]

    dolar_medio = df_dolar.iloc[:, 1].mean() if not df_dolar.empty else None
    euro_medio = df_euro.iloc[:, 1].mean() if not df_euro.empty else None
    
    # Handle cases where metals DataFrame might be empty or missing columns
    media_metal = {}
    if not metais.empty:
        for col in ["Preço Cobre", "Preço Zinco", "Preço Chumbo", "Preço Níquel"]:
            if col in metais.columns:
                media_metal[col.replace("Preço ", "")] = metais[col].mean()


    historico = pd.DataFrame([{
        "Ano": ano_input,
        "Mês": MESES_MAP[mes_nome_completo], # Store the short form in the DataFrame
        "Data Consulta": datetime.now().strftime("%Y-%m-%d"),
        "IGP-M": igpm,
        "IPC China": ipc,
        "Taxa Selic": selic,
        "TBF Estimada": tbf_calc,
        "Dólar Médio": dolar_medio,
        "Euro Médio": euro_medio,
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
    Retorna None se o valor anterior for zero or None to avoid division by zero.
    """
    if valor_anterior is None or pd.isna(valor_anterior) or valor_anterior == 0:
        return None
    if valor_atual is None or pd.isna(valor_atual):
        return None
    
    try:
        variacao = ((valor_atual - valor_anterior) / valor_anterior) * 100
        return variacao
    except (TypeError, ZeroDivisionError):
        return None 
    except Exception as e:
        print(f"Erro ao calcular variação: {e}")
        return None

def coletar_e_calcular_variacoes_indicadores(mes_input_nome: str, ano_input: int):
    """
    Coleta os indicadores para o mês atual e o mês anterior,
    e calcula a variação percentual para cada indicador.
    Retorna um DataFrame contendo os dados do mês atual e as variações em relação ao mês anterior.
    """
    meses_ordem = list(MESES_MAP.keys())
    
    # 1. Coletar dados do mês atual
    df_atual = coletar_indicadores(mes_input_nome, ano_input) # Pass full month name
    
    if df_atual.empty:
        print("Não foi possível coletar dados para o mês atual. Variações não calculadas.")
        return pd.DataFrame()

    # 2. Determinar mês/ano anterior
    # Get numeric month from full name
    mes_num_atual_idx = meses_ordem.index(mes_input_nome) # Use mes_input_nome directly

    if mes_num_atual_idx > 0:
        mes_anterior_nome = meses_ordem[mes_num_atual_idx - 1]
        ano_anterior = ano_input
    else:
        mes_anterior_nome = "Dezembro"
        ano_anterior = ano_input - 1
    
    # 3. Coletar dados do mês anterior
    df_anterior = coletar_indicadores(mes_anterior_nome, ano_anterior)

    df_resultado = df_atual.copy()
    df_resultado['Mês Ref. Anterior'] = MESES_MAP[mes_anterior_nome] # Store short form
    df_resultado['Ano Ref. Anterior'] = ano_anterior
    
    if df_anterior.empty:
        print(f"Não foi possível coletar dados para o mês anterior ({mes_anterior_nome}/{ano_anterior}). Variações não calculadas.")
        for col_name in ["Dólar Médio", "Euro Médio", "Cobre", "Zinco", "Chumbo", "Níquel", "Paládio", "IGP-M", "IPC China", "Taxa Selic", "TBF Estimada"]:
             df_resultado[f'Variação {col_name} (%)'] = None
        return df_resultado

    # 4. Calcular variações para cada indicador
    for col_name in ["Dólar Médio", "Euro Médio", "Cobre", "Zinco", "Chumbo", "Níquel", "Paládio", "IGP-M", "IPC China", "Taxa Selic", "TBF Estimada"]:
        valor_atual = df_atual.iloc[0].get(col_name)
        valor_anterior = df_anterior.iloc[0].get(col_name)
        
        variacao = calcular_variacao_percentual(valor_atual, valor_anterior)
        df_resultado[f'Variação {col_name} (%)'] = variacao

    return df_resultado