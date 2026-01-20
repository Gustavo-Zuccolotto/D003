import requests
import json
from datetime import datetime

# 1. Configurações
mes_teste = 7
ano_teste = 2025

print(f"--- TESTANDO SELIC PARA {mes_teste}/{ano_teste} ---")

# 2. Acessa a API
url = "https://www.bcb.gov.br/api/servico/sitebcb/historicotaxasjuros"
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}
response = requests.get(url, headers=headers)
dados = response.json()

# 3. Procura os dados
encontrou_reuniao_no_mes = False
encontrou_vigencia_no_mes = False

conteudo = dados.get('conteudo', [])

# CORREÇÃO AQUI: O nome da chave é 'DataReuniaoCopom'
conteudo.sort(key=lambda x: x.get('DataReuniaoCopom', '')) 

print(f"Total de reuniões baixadas: {len(conteudo)}")

for item in conteudo:
    # Pegando os nomes corretos das chaves
    data_reuniao_str = item.get('DataReuniaoCopom') 
    data_vigencia_str = item.get('DataInicioVigencia')
    taxa = item.get('MetaSelic')
    
    if not data_reuniao_str: continue

    dt_reuniao = datetime.strptime(data_reuniao_str[:10], "%Y-%m-%d")
    dt_vigencia = datetime.strptime(data_vigencia_str[:10], "%Y-%m-%d")
    
    # Verifica se é do ano que queremos (para limpar o log)
    if dt_reuniao.year == ano_teste:
        msg = f"Reunião: {dt_reuniao.strftime('%d/%m')} | Vigência: {dt_vigencia.strftime('%d/%m')} | Taxa: {taxa}%"
        
        # Verifica Julho
        if dt_reuniao.month == mes_teste:
            print(f"🔴 [REUNIÃO EM JULHO] -> {msg}")
            encontrou_reuniao_no_mes = True
        elif dt_vigencia.month == mes_teste:
            print(f"🟢 [VIGÊNCIA EM JULHO] -> {msg}")
            encontrou_vigencia_no_mes = True
        else:
            print(f"   [Outro Mês]    -> {msg}")

print("-" * 30)
if encontrou_reuniao_no_mes:
    print("CONCLUSÃO: Houve reunião em Julho. O código antigo deveria ter achado se procurasse por 'DataReuniaoCopom'.")
else:
    print("CONCLUSÃO: NÃO houve reunião com DATA em Julho.")

if encontrou_vigencia_no_mes:
    print("DICA DE OURO: Mas houve uma taxa VIGENTE em Julho! Use a data de vigência para corrigir.")