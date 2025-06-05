import gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime
import pandas as pd

CREDENTIALS_FILE = "C:/NEO/D003/Integração API Google Sheets/d003-454913-9215de3b3718.json"
SHARED_EMAILS = ['gzt@certi.org.br', 'gko@certi.org.br']

def autenticar_google_sheets():
    """Autentica e retorna um cliente do Google Sheets."""
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    credentials = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(credentials)
    
    # Abrir ou criar a planilha
    nome_planilha = "Base de Dados Unificada"
    try:
        planilha = client.open(nome_planilha)
    except gspread.exceptions.SpreadsheetNotFound:
        planilha = client.create(nome_planilha)
        # Compartilhar apenas na primeira vez
        for email in SHARED_EMAILS:
            planilha.share(email, perm_type='user', role='writer')
    
    return client, planilha


def salvar_dados_sheets(planilha, modo, dados):
    """Adiciona dados no final da aba especificada, evitando duplicatas baseadas em 'Data' + 'Material'."""
    try:
        # Validar colunas obrigatórias
        if 'Material' not in dados.columns or 'Data' not in dados.columns:
            raise ValueError("As colunas 'Data' e 'Material' são obrigatórias.")

        # Garantir tipos corretos
        dados = dados.copy()
        dados['Material'] = dados['Material'].astype(str)
        dados['Data'] = dados['Data'].astype(str)

        # Criar chave única
        dados['chave'] = dados['Data'] + '|' + dados['Material']

        # Acessar ou criar worksheet
        try:
            worksheet = planilha.worksheet(modo)
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title=modo, rows="1000", cols="20")
            worksheet.append_row(dados.columns.tolist())
            existing_df = pd.DataFrame(columns=dados.columns.tolist())
        else:
            existing_data = worksheet.get_all_records()
            existing_df = pd.DataFrame(existing_data)
            if not existing_df.empty:
                existing_df['Material'] = existing_df['Material'].astype(str)
                existing_df['Data'] = existing_df['Data'].astype(str)
                existing_df['chave'] = existing_df['Data'] + '|' + existing_df['Material']
            else:
                existing_df = pd.DataFrame(columns=dados.columns.tolist())
                worksheet.append_row(dados.columns.tolist())

        # Filtrar apenas os dados novos
        novos_dados = dados[~dados['chave'].isin(existing_df['chave'])].drop(columns='chave')

        # Adicionar novas linhas se houver dados
        if not novos_dados.empty:
            worksheet.append_rows(novos_dados.values.tolist())


        return True

    except Exception as e:
        raise Exception(f"Erro ao salvar no Google Sheets: {str(e)}")
