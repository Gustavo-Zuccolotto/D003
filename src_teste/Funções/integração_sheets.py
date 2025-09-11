import gspread
import gspread.utils
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime
import pandas as pd
from pathlib import Path
import time
import traceback

script_dir = Path(__file__).resolve().parent
project_root = script_dir.parent.parent
CREDENTIALS_FILE = project_root/"Integração API Google Sheets"/"d003-454913-9215de3b3718.json"
SHARED_EMAILS = ['gzt@certi.org.br', 'gko@certi.org.br', 'apu@certi.org.br']

def _get_column_letter(col_idx):
    """Converte um índice de coluna (base 1) para sua letra em notação A1."""
    letter = ''
    while col_idx > 0:
        col_idx, remainder = divmod(col_idx - 1, 26)
        letter = chr(65 + remainder) + letter
    return letter


def autenticar_google_sheets():
    """
    Autentica, retorna um cliente do Google Sheets e garante que a planilha
    esteja sempre compartilhada com os usuários corretos.
    """
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    credentials = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(credentials)
    
    nome_planilha = "Base de Dados Unificada"
    
    try:
        planilha = client.open(nome_planilha)
    except gspread.exceptions.SpreadsheetNotFound:
        planilha = client.create(nome_planilha)

    print("Verificando e garantindo as permissões de compartilhamento...")
    permissoes_atuais = planilha.list_permissions()
    emails_com_acesso = [p.get('emailAddress') for p in permissoes_atuais]
    
    for email in SHARED_EMAILS:
        if email not in emails_com_acesso:
            print(f"Adicionando permissão para: {email}")
            try:
                planilha.share(email, perm_type='user', role='writer')
            except Exception as e:
                print(f"Falha ao compartilhar com {email}. Erro: {e}")

    return client, planilha


def salvar_dados_sheets(planilha, modo, dados):
    """Adiciona dados no final da aba especificada, evitando duplicatas e aplicando formatação."""
    try:
        if 'codigo' not in dados.columns or 'data' not in dados.columns:
            raise ValueError("As colunas 'data' e 'codigo', necessárias para o salvamento, não foram encontradas no resultado.")

        dados = dados.copy()
        dados.rename(columns={'data': 'Data', 'codigo': 'Material'}, inplace=True)

        dados['Material'] = dados['Material'].astype(str)
        dados['Data'] = dados['Data'].astype(str)
        dados['chave'] = dados['Data'] + '|' + dados['Material']

        header_final = [col for col in dados.columns if col != 'chave']

        try:
            worksheet = planilha.worksheet(modo)
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title=modo, rows="1000", cols="30")
            worksheet.append_row(header_final)
            existing_df = pd.DataFrame(columns=header_final)
        else:
            existing_data = worksheet.get_all_records()
            existing_df = pd.DataFrame(existing_data)
            if not existing_df.empty:
                existing_df['Material'] = existing_df['Material'].astype(str)
                existing_df['Data'] = existing_df['Data'].astype(str)
                existing_df['chave'] = existing_df['Data'] + '|' + existing_df['Material']
            else:
                existing_df = pd.DataFrame(columns=header_final)
                if not worksheet.get_all_records():
                    worksheet.append_row(header_final)

        novos_dados = dados[~dados['chave'].isin(existing_df.get('chave', pd.Series(dtype=str)))].drop(columns='chave')

        if not novos_dados.empty:
            dados_a_salvar = novos_dados.copy()
            colunas_numericas = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']
            for col in colunas_numericas:
                if col in dados_a_salvar.columns:
                    dados_a_salvar[col] = pd.to_numeric(dados_a_salvar[col], errors='coerce')

            if 'saving_perc' in dados_a_salvar.columns:
                dados_a_salvar['saving_perc'] /= 100.0

            start_row = len(worksheet.get_all_values()) + 1
            dados_para_append = dados_a_salvar.fillna('').values.tolist()
            worksheet.append_rows(dados_para_append, value_input_option='USER_ENTERED')

            print("Aguardando a API do Google Sheets processar os dados...")
            time.sleep(2)

            currency_format = {"numberFormat": {"type": "NUMBER", "pattern": "R$ #,##0.00"}}
            percent_format = {"numberFormat": {"type": "PERCENT", "pattern": "0.00%"}}
            
            end_row = start_row + len(dados_para_append) - 1
            
            cols_currency = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving']
            for col_name in cols_currency:
                if col_name in header_final:
                    col_index = header_final.index(col_name) + 1
                    col_letter = _get_column_letter(col_index)
                    worksheet.format(f"{col_letter}{start_row}:{col_letter}{end_row}", currency_format)
            
            if 'saving_perc' in header_final:
                col_index = header_final.index('saving_perc') + 1
                col_letter = _get_column_letter(col_index)
                worksheet.format(f"{col_letter}{start_row}:{col_letter}{end_row}", percent_format)
            
        return True

    except Exception as e:
        raise Exception(f"Erro ao salvar no Google Sheets: {str(e)}")


def salvar_indicadores_sheets(planilha, df_indicadores):
    """Salva indicadores econômicos, garantindo que o mês principal seja sobrescrito para evitar duplicatas."""
    try:
        if df_indicadores.empty:
            raise ValueError("DataFrame de indicadores está vazio")

        # --- INÍCIO DA CORREÇÃO ---
        # Isola apenas os dados do mês ATUAL (a primeira linha do dataframe recebido)
        df_mes_atual = df_indicadores.iloc[[0]].copy()
        df_mes_atual['chave'] = df_mes_atual['Ano'].astype(str) + '|' + df_mes_atual['Mês'].astype(str)
        
        # --- FIM DA CORREÇÃO ---

        try:
            worksheet = planilha.worksheet('Indicadores_Economicos')
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title='Indicadores_Economicos', rows="1000", cols="30")
            # Usa o cabeçalho do mês atual para criar a planilha
            header_indicadores = [col for col in df_mes_atual.columns if col != 'chave']
            worksheet.append_row(header_indicadores)
            existing_df = pd.DataFrame(columns=header_indicadores)
        else:
            existing_data = worksheet.get_all_records()
            existing_df = pd.DataFrame(existing_data)
        
        if not existing_df.empty:
            existing_df['chave'] = existing_df['Ano'].astype(str) + '|' + existing_df['Mês'].astype(str)
            # Pega a chave do mês ATUAL para substituição
            chave_a_substituir = df_mes_atual['chave'].iloc[0]
            # Filtra o dataframe existente, mantendo apenas as chaves que NÃO serão substituídas
            existing_df = existing_df[existing_df['chave'] != chave_a_substituir]
        else:
            header_indicadores = [col for col in df_mes_atual.columns if col != 'chave']
            existing_df = pd.DataFrame(columns=header_indicadores)
            if not worksheet.get_all_records():
                 worksheet.append_row(header_indicadores)
        
        # Concatena os dados antigos (já filtrados) com o novo dado do mês ATUAL
        dados_finais = pd.concat([existing_df, df_mes_atual], ignore_index=True)
        
        if not dados_finais.empty:
            meses_ordem = {
                "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
                "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12
            }
            dados_finais['mes_num'] = dados_finais['Mês'].map(meses_ordem)
            if 'chave' in dados_finais.columns:
                 dados_finais = dados_finais.sort_values(['Ano', 'mes_num']).drop(columns=['mes_num', 'chave'])
            else:
                 dados_finais = dados_finais.sort_values(['Ano', 'mes_num']).drop(columns=['mes_num'])

        worksheet.clear()
        worksheet.append_row(dados_finais.columns.tolist())
        if not dados_finais.empty:
            dados_para_salvar = dados_finais.fillna('').values.tolist()
            worksheet.append_rows(dados_para_salvar)

        return True

    except Exception as e:
        raise Exception(f"Erro ao salvar indicadores no Google Sheets: {str(e)}")