import pandas as pd
from datetime import datetime, timedelta
import requests
from bs4 import BeautifulSoup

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
                def parse_val(col): return float(col.text.strip().replace(',', '')) if col.text.strip().replace(',', '').replace('.', '').isdigit() else None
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

def buscar_tbf(mes: int, ano: int):
    try:
        url = "https://www.debit.com.br/tabelas/tbf"
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers)
        if response.status_code != 200:
            return None
        soup = BeautifulSoup(response.text, 'html.parser')
        tabela = soup.find('table', class_='table table-hover')
        linhas = tabela.find_all('tr')
        data_alvo = f"{mes:02d}/{ano}"
        for linha in linhas[1:]:
            colunas = linha.find_all('td')
            if len(colunas) > 2:
                data_coluna = colunas[0].text.strip()
                valor_tbf = colunas[1].text.strip()
                if data_coluna == data_alvo:
                    return valor_tbf
        return None
    except Exception as e:
        print(f"Erro ao buscar TBF: {str(e)}")
        return None

def coletar_indicadores(ano_input, mes_input):
    meses_map = {
        "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
        "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12
    }
    mes_num = meses_map.get(mes_input.lower())

    df_dolar = buscar_cotacoes(mes_num, ano_input, moeda="61")
    df_euro = buscar_cotacoes(mes_num, ano_input, moeda="222")
    metais = get_all_prices(mes_num, ano_input)
    igpm = buscar_igp_m(mes_num, ano_input)
    tbf = buscar_tbf(mes_num, ano_input)

    dolar_medio = df_dolar.iloc[:, 1].mean() if not df_dolar.empty else None
    euro_medio = df_euro.iloc[:, 1].mean() if not df_euro.empty else None
    media_metal = metais.mean(numeric_only=True) if not metais.empty else {}

    historico = pd.DataFrame([{
        "Ano": ano_input,
        "Mês": mes_input,
        "Data Consulta": datetime.now().strftime("%Y-%m-%d"),
        "IGP-M": igpm,
        "Taxa Financeira": tbf,
        "Dólar Médio": dolar_medio,
        "Euro Médio": euro_medio,
        "Cobre": media_metal.get("Preço Cobre"),
        "Zinco": media_metal.get("Preço Zinco"),
        "Chumbo": media_metal.get("Preço Chumbo"),
        "Níquel": media_metal.get("Preço Níquel")
    }])

    return historico
