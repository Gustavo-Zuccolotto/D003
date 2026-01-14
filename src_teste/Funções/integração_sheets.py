import os
import json
import gspread
import pandas as pd
import time
import traceback
from dotenv import load_dotenv
from oauth2client.service_account import ServiceAccountCredentials
from pathlib import Path
load_dotenv()

GOOGLE_CREDENTIALS_JSON = os.getenv("GOOGLE_SHEETS_CREDENTIALS")
SHARED_EMAILS = ['gzt@certi.org.br', 'gko@certi.org.br', 'apu@certi.org.br']

def _get_column_letter(col_idx):
    """Converte um índice de coluna (base 1) para sua letra em notação A1."""
    letter = ''
    while col_idx > 0:
        col_idx, remainder = divmod(col_idx - 1, 26)
        letter = chr(65 + remainder) + letter
    return letter

def autenticar_google_sheets():
    """Autentica usando a variável de ambiente e retorna o cliente e a planilha."""
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    
    if not GOOGLE_CREDENTIALS_JSON:
        raise ValueError("A variável de ambiente GOOGLE_SHEETS_CREDENTIALS não foi definida.")

    creds_dict = json.loads(GOOGLE_CREDENTIALS_JSON)
    credentials = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
    client = gspread.authorize(credentials)
    
    nome_planilha = "Base de Dados Unificada - Saving"
    
    try:
        planilha = client.open(nome_planilha)
    except gspread.exceptions.SpreadsheetNotFound:
        planilha = client.create(nome_planilha)
        print(f"Planilha '{nome_planilha}' criada com sucesso.")

    try:
        permissoes_atuais = planilha.list_permissions()
        emails_com_acesso = [p.get('emailAddress') for p in permissoes_atuais]
        
        for email in SHARED_EMAILS:
            if email not in emails_com_acesso:
                planilha.share(email, perm_type='user', role='writer')
    except Exception as e:
        print(f"Aviso ao gerenciar permissões: {e}")

    return client, planilha

def salvar_dados_sheets(planilha, modo, dados):
    """
    Salva os dados como HISTÓRICO GLOBAL.
    CORREÇÃO: Limpa formatação (R$, %) dos dados antigos antes de salvar.
    """
    try:
        nome_aba = f"Historico_{modo.replace('ç', 'c').capitalize()}"
        
        if 'codigo' not in dados.columns or 'data' not in dados.columns:
            raise ValueError("As colunas 'data' e 'codigo' são obrigatórias.")

        df_novo = dados.copy()
        
        df_novo['data'] = pd.to_datetime(df_novo['data'])
        df_novo['Ano'] = df_novo['data'].dt.year
        df_novo['Mês'] = df_novo['data'].dt.month
        
        df_novo.rename(columns={'data': 'Data', 'codigo': 'Material'}, inplace=True)
        
        ano_atual = df_novo['Ano'].iloc[0]
        mes_atual = df_novo['Mês'].iloc[0]
        
        cols_auxiliares = ['Ano', 'Mês']
        header_final = [col for col in df_novo.columns if col not in cols_auxiliares]

        try:
            worksheet = planilha.worksheet(nome_aba)
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title=nome_aba, rows="1000", cols="30")
            worksheet.append_row(header_final)
            existing_df = pd.DataFrame(columns=header_final)
        else:
            registros = worksheet.get_all_records()
            existing_df = pd.DataFrame(registros)

        if not existing_df.empty:
            cols_numericas = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']
            for col in cols_numericas:
                if col in existing_df.columns:
                    existing_df[col] = (
                        existing_df[col].astype(str)
                        .str.replace(r'[R$\s.%]', '', regex=True)
                        .str.replace(',', '.', regex=False)     
                    )
                    existing_df[col] = pd.to_numeric(existing_df[col], errors='coerce')

        df_historico_mantido = pd.DataFrame(columns=header_final)
        
        if not existing_df.empty:
            if 'Data' in existing_df.columns:
                existing_df['Data'] = pd.to_datetime(existing_df['Data'], errors='coerce')
                filtro_mesmo_periodo = (existing_df['Data'].dt.year == ano_atual) & (existing_df['Data'].dt.month == mes_atual)
                df_historico_mantido = existing_df[~filtro_mesmo_periodo].copy()
        
        df_novo_limpo = df_novo.drop(columns=cols_auxiliares)
        df_final = pd.concat([df_historico_mantido, df_novo_limpo], ignore_index=True)
        
        if df_final.empty: return True

        if 'Data' in df_final.columns:
            df_final['Data'] = pd.to_datetime(df_final['Data'])
            df_final.sort_values(by='Data', inplace=True)
            df_final['Data'] = df_final['Data'].dt.strftime('%Y-%m-%d')

        cols_numericas = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']
        for col in cols_numericas:
            if col in df_final.columns:
                df_final[col] = pd.to_numeric(df_final[col], errors='coerce').fillna(0)

        if 'saving_perc' in df_final.columns:

            df_final['saving_perc'] = df_final['saving_perc'] / 100.0

        worksheet.clear()
        dados_lista = [df_final.columns.tolist()] + df_final.fillna('').values.tolist()
        worksheet.update(dados_lista, value_input_option='USER_ENTERED')
        
        time.sleep(1)
        num_rows = len(dados_lista)
        if num_rows > 1:
            currency_fmt = {"numberFormat": {"type": "NUMBER", "pattern": "R$ #,##0.00"}}
            percent_fmt = {"numberFormat": {"type": "PERCENT", "pattern": "0.00%"}}
            
            cols_moeda = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving']
            for col in cols_moeda:
                if col in header_final:
                    col_idx = header_final.index(col) + 1
                    letra = _get_column_letter(col_idx)
                    worksheet.format(f"{letra}2:{letra}{num_rows}", currency_fmt)
            
            if 'saving_perc' in header_final:
                col_idx = header_final.index('saving_perc') + 1
                letra = _get_column_letter(col_idx)
                worksheet.format(f"{letra}2:{letra}{num_rows}", percent_fmt)

        return True

    except Exception as e:
        traceback.print_exc()
        raise Exception(f"Erro ao salvar no Google Sheets: {str(e)}")

def salvar_indicadores_sheets(planilha, df_indicadores):
    """
    Salva indicadores econômicos na aba 'Indicadores_Economicos'.
    """
    try:
        nome_aba = 'Indicadores_Economicos'
        if df_indicadores.empty: return

        linha_atual = df_indicadores.iloc[[0]].copy()
        ano_ref = int(linha_atual['Ano'].iloc[0])
        mes_ref = str(linha_atual['Mês'].iloc[0])

        try:
            worksheet = planilha.worksheet(nome_aba)
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title=nome_aba, rows="1000", cols="20")
            worksheet.append_row(linha_atual.columns.tolist())
            existing_df = pd.DataFrame(columns=linha_atual.columns)
        else:
            registros = worksheet.get_all_records()
            existing_df = pd.DataFrame(registros)

        if not existing_df.empty:
            existing_df['chave'] = existing_df['Ano'].astype(str) + '-' + existing_df['Mês'].astype(str)
            chave_atual = f"{ano_ref}-{mes_ref}"
            df_mantido = existing_df[existing_df['chave'] != chave_atual].copy()
            if 'chave' in df_mantido.columns: df_mantido.drop(columns=['chave'], inplace=True)
        else:
            df_mantido = pd.DataFrame(columns=linha_atual.columns)

        df_final = pd.concat([df_mantido, linha_atual], ignore_index=True)
        
        meses_ordem = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6, 
                       "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}
        
        if df_final['Mês'].astype(str).iloc[0].lower() in meses_ordem:
            df_final['mes_num'] = df_final['Mês'].map(lambda x: meses_ordem.get(str(x).lower(), 0))
            df_final.sort_values(by=['Ano', 'mes_num'], inplace=True)
            df_final.drop(columns=['mes_num'], inplace=True)
        else:
            df_final.sort_values(by=['Ano', 'Mês'], inplace=True)

        worksheet.clear()
        dados_lista = [df_final.columns.tolist()] + df_final.fillna('').values.tolist()
        worksheet.update(dados_lista, value_input_option='USER_ENTERED')
        
        return True

    except Exception as e:
        raise Exception(f"Erro ao salvar indicadores: {str(e)}")
    

def atualizar_aba_completa(planilha, nome_aba, df_novo):
    """
    Limpa a aba especificada e reescreve com os dados do DataFrame novo.
    """
    try:
        worksheet = planilha.worksheet(nome_aba)
        worksheet.clear()
        
        # Prepara os dados (Header + Valores)
        #fillna('') garante que não vá 'NaN' para o sheets
        dados_lista = [df_novo.columns.tolist()] + df_novo.fillna('').astype(str).values.tolist()
        
        worksheet.update(dados_lista)
        return True
    except Exception as e:
        raise Exception(f"Erro ao atualizar a aba '{nome_aba}': {str(e)}")