import gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime
import pandas as pd
from pathlib import Path

script_dir = Path(__file__).resolve().parent
project_root = script_dir.parent.parent
CREDENTIALS_FILE = project_root/"Integração API Google Sheets"/"d003-454913-9215de3b3718.json"
SHARED_EMAILS = ['gzt@certi.org.br', 'gko@certi.org.br', 'apu@certi.org.br']

def autenticar_google_sheets():
    """Autentica e retorna um cliente do Google Sheets."""
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    credentials = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(credentials)
    
    
    nome_planilha = "Base de Dados Unificada"
    try:
        planilha = client.open(nome_planilha)
    except gspread.exceptions.SpreadsheetNotFound:
        planilha = client.create(nome_planilha)

        for email in SHARED_EMAILS:
            planilha.share(email, perm_type='user', role='writer')
    
    return client, planilha


def salvar_dados_sheets(planilha, modo, dados):
    """Adiciona dados no final da aba especificada, evitando duplicatas baseadas em 'Data' + 'Material'."""
    try:

        if 'Material' not in dados.columns or 'Data' not in dados.columns:
            raise ValueError("As colunas 'Data' e 'Material' são obrigatórias.")

        dados = dados.copy()
        dados['Material'] = dados['Material'].astype(str)
        dados['Data'] = dados['Data'].astype(str)

        dados['chave'] = dados['Data'] + '|' + dados['Material']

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

        novos_dados = dados[~dados['chave'].isin(existing_df['chave'])].drop(columns='chave')

        if not novos_dados.empty:
            worksheet.append_rows(novos_dados.values.tolist())


        return True

    except Exception as e:
        raise Exception(f"Erro ao salvar no Google Sheets: {str(e)}")

def salvar_indicadores_sheets(planilha, df_indicadores):
    """Salva indicadores econômicos em uma aba específica do Google Sheets."""
    try:
        if df_indicadores.empty:
            raise ValueError("DataFrame de indicadores está vazio")

        # Cria uma chave única baseada em Ano + Mês
        df_indicadores = df_indicadores.copy()
        df_indicadores['chave'] = df_indicadores['Ano'].astype(str) + '|' + df_indicadores['Mês'].astype(str)

        try:
            worksheet = planilha.worksheet('Indicadores_Economicos')
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title='Indicadores_Economicos', rows="1000", cols="30")
            worksheet.append_row(df_indicadores.columns.tolist())
            existing_df = pd.DataFrame(columns=df_indicadores.columns.tolist())
        else:
            existing_data = worksheet.get_all_records()
            existing_df = pd.DataFrame(existing_data)
            if not existing_df.empty:
                existing_df['chave'] = existing_df['Ano'].astype(str) + '|' + existing_df['Mês'].astype(str)
            else:
                existing_df = pd.DataFrame(columns=df_indicadores.columns.tolist())
                worksheet.append_row(df_indicadores.columns.tolist())

        # Remove registros existentes para o mesmo período e adiciona os novos
        chave_existente = df_indicadores.iloc[0]['chave']
        existing_df = existing_df[existing_df['chave'] != chave_existente]
        
        # Combina dados existentes com novos dados
        dados_finais = pd.concat([existing_df, df_indicadores], ignore_index=True)
        
        # Ordena por ano e mês
        if not dados_finais.empty:
            meses_ordem = {
                "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
                "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12
            }
            dados_finais['mes_num'] = dados_finais['Mês'].map(meses_ordem)
            dados_finais = dados_finais.sort_values(['Ano', 'mes_num']).drop(['mes_num', 'chave'], axis=1)

        # Limpa a planilha e adiciona os dados ordenados
        worksheet.clear()
        worksheet.append_row(dados_finais.columns.tolist())
        if not dados_finais.empty:
            worksheet.append_rows(dados_finais.values.tolist())

        return True

    except Exception as e:
        raise Exception(f"Erro ao salvar indicadores no Google Sheets: {str(e)}")
