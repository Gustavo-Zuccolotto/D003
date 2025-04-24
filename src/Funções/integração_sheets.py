# import gspread
# from oauth2client.service_account import ServiceAccountCredentials

# CREDENTIALS_FILE = "C:/NEO/D003/Integração API Google Sheets/d003-454913-9215de3b3718.json"

# def autenticar_google_sheets():
#     """Autentica e retorna um cliente do Google Sheets."""
#     scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
#     credentials = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
#     return gspread.authorize(credentials)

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
    """Salva os dados na planilha verificando por duplicatas"""
    try:
        worksheet = planilha.worksheet(modo)
        
        # Obter dados existentes
        try:
            existing_data = worksheet.get_all_records()
            existing_df = pd.DataFrame(existing_data)
        except:
            existing_df = pd.DataFrame()

        # Se não houver dados existentes, adicionar cabeçalhos
        if existing_df.empty:
            worksheet.append_row(dados.columns.tolist())
            existing_df = pd.DataFrame(columns=dados.columns.tolist())

        # Verificar duplicatas por Data e Material
        dados['Material'] = dados['Material'].astype(str)
        if not existing_df.empty:
            existing_df['Material'] = existing_df['Material'].astype(str)
            
            # Criar chave única para comparação
            dados['chave'] = dados['Data'] + '_' + dados['Material']
            existing_df['chave'] = existing_df['Data'] + '_' + existing_df['Material']
            
            # Filtrar apenas dados novos
            novos_dados = dados[~dados['chave'].isin(existing_df['chave'])]
            
            # Atualizar dados existentes
            dados_para_atualizar = dados[dados['chave'].isin(existing_df['chave'])]
            if not dados_para_atualizar.empty:
                for _, row in dados_para_atualizar.iterrows():
                    # Encontrar linha existente
                    cell = worksheet.find(row['chave'], in_column=existing_df.columns.get_loc('chave')+1)
                    # Atualizar linha inteira
                    worksheet.update_cell(cell.row, 1, row.tolist())
        else:
            novos_dados = dados

        # Adicionar novos dados
        if not novos_dados.empty:
            worksheet.append_rows(novos_dados.drop(columns=['chave']).values.tolist())
        
        return True
    except Exception as e:
        raise Exception(f"Erro ao salvar no Google Sheets: {str(e)}")