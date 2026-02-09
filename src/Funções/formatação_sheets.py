from datetime import datetime
import pandas as pd
import gspread

# Nome da aba baseado no mês atual (ex: '2025-03')
aba_mes_atual = datetime.now().strftime("%Y-%m")

# Verificar se a aba já existe; se não, criar uma nova
try:
    aba = planilha.worksheet(aba_mes_atual)
except gspread.exceptions.WorksheetNotFound:
    aba = planilha.add_worksheet(title=aba_mes_atual, rows="1000", cols="20")



# Criar um DataFrame de exemplo (substituir pelos dados reais)
dados = {
    "Código": [101, 102, 103],
    "Descrição": ["Produto A", "Produto B", "Produto C"],
    "Valor": [1500, 2300, 1750]
}

df = pd.DataFrame(dados)

# Converter DataFrame para lista e escrever na Google Sheets
aba.clear()  # Limpa a aba antes de escrever os novos dados
aba.update([df.columns.values.tolist()] + df.values.tolist())  # Insere os dados
