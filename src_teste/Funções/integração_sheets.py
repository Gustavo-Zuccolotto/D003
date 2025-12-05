import gspread
import gspread.utils
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime
import pandas as pd
from pathlib import Path
import time
import traceback

# --- CONFIGURAÇÕES DE CAMINHO E CREDENCIAIS ---
script_dir = Path(__file__).resolve().parent
project_root = script_dir.parent.parent
# Ajuste o nome do arquivo JSON se necessário
CREDENTIALS_FILE = project_root / "Integração API Google Sheets" / "d003-454913-9215de3b3718.json"
SHARED_EMAILS = ['gzt@certi.org.br', 'gko@certi.org.br', 'apu@certi.org.br']

def _get_column_letter(col_idx):
    """Converte um índice de coluna (base 1) para sua letra em notação A1 (ex: 1->A, 28->AB)."""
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
    
    if not CREDENTIALS_FILE.exists():
        raise FileNotFoundError(f"Arquivo de credenciais não encontrado: {CREDENTIALS_FILE}")

    credentials = ServiceAccountCredentials.from_json_keyfile_name(str(CREDENTIALS_FILE), scope)
    client = gspread.authorize(credentials)
    
    nome_planilha = "Base de Dados Unificada"
    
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
                try:
                    planilha.share(email, perm_type='user', role='writer')
                except Exception as e:
                    print(f"Falha ao compartilhar com {email}: {e}")
    except Exception as e:
        print(f"Aviso: Não foi possível verificar permissões: {e}")

    return client, planilha

def salvar_dados_sheets(planilha, modo, dados):
    """
    Salva os dados como HISTÓRICO GLOBAL.
    CORREÇÃO: Limpa formatação (R$, %) dos dados antigos antes de salvar.
    """
    try:
        # 1. PREPARAÇÃO
        nome_aba = f"Historico_{modo.replace('ç', 'c').capitalize()}"
        
        if 'codigo' not in dados.columns or 'data' not in dados.columns:
            raise ValueError("As colunas 'data' e 'codigo' são obrigatórias.")

        df_novo = dados.copy()
        
        # Garante tipos e cria colunas auxiliares
        df_novo['data'] = pd.to_datetime(df_novo['data'])
        df_novo['Ano'] = df_novo['data'].dt.year
        df_novo['Mês'] = df_novo['data'].dt.month
        
        df_novo.rename(columns={'data': 'Data', 'codigo': 'Material'}, inplace=True)
        
        ano_atual = df_novo['Ano'].iloc[0]
        mes_atual = df_novo['Mês'].iloc[0]
        
        cols_auxiliares = ['Ano', 'Mês']
        header_final = [col for col in df_novo.columns if col not in cols_auxiliares]

        # 2. LEITURA DOS DADOS ANTIGOS
        try:
            worksheet = planilha.worksheet(nome_aba)
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title=nome_aba, rows="1000", cols="30")
            worksheet.append_row(header_final)
            existing_df = pd.DataFrame(columns=header_final)
        else:
            registros = worksheet.get_all_records()
            existing_df = pd.DataFrame(registros)
        
        # --- CORREÇÃO DO BUG DO ZERO ---
        # Limpa os dados antigos (remove R$, %, troca vírgula por ponto)
        if not existing_df.empty:
            cols_numericas = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']
            for col in cols_numericas:
                if col in existing_df.columns:
                    # Converte para string, remove caracteres indesejados e converte para float
                    existing_df[col] = (
                        existing_df[col].astype(str)
                        .str.replace(r'[R$\s.%]', '', regex=True) # Remove R$, espaço, ponto de milhar e %
                        .str.replace(',', '.', regex=False)       # Troca vírgula decimal por ponto
                    )
                    # Agora converte para numérico seguro
                    existing_df[col] = pd.to_numeric(existing_df[col], errors='coerce')

        # 3. FILTRAGEM
        df_historico_mantido = pd.DataFrame(columns=header_final)
        
        if not existing_df.empty:
            if 'Data' in existing_df.columns:
                existing_df['Data'] = pd.to_datetime(existing_df['Data'], errors='coerce')
                filtro_mesmo_periodo = (existing_df['Data'].dt.year == ano_atual) & (existing_df['Data'].dt.month == mes_atual)
                df_historico_mantido = existing_df[~filtro_mesmo_periodo].copy()
        
        # 4. CONCATENAÇÃO
        df_novo_limpo = df_novo.drop(columns=cols_auxiliares)
        df_final = pd.concat([df_historico_mantido, df_novo_limpo], ignore_index=True)
        
        if df_final.empty: return True

        if 'Data' in df_final.columns:
            df_final['Data'] = pd.to_datetime(df_final['Data'])
            df_final.sort_values(by='Data', inplace=True)
            df_final['Data'] = df_final['Data'].dt.strftime('%Y-%m-%d')

        # 5. TRATAMENTO FINAL DE NÚMEROS (Garante que tudo seja float)
        cols_numericas = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']
        for col in cols_numericas:
            if col in df_final.columns:
                df_final[col] = pd.to_numeric(df_final[col], errors='coerce').fillna(0)

        # Ajuste percentual (Divide por 100 pois o Sheets multiplica por 100 ao formatar como %)
        if 'saving_perc' in df_final.columns:
            # Atenção: Se os dados vieram do antigo (ex: "12,50%"), viraram 12.50. 
            # Se vieram do novo, já são 12.50.
            # O Sheets precisa de 0.125 para mostrar 12,50%. Portanto, dividimos tudo por 100.
            df_final['saving_perc'] = df_final['saving_perc'] / 100.0

        # 6. ESCRITA
        worksheet.clear()
        dados_lista = [df_final.columns.tolist()] + df_final.fillna('').values.tolist()
        worksheet.update(dados_lista, value_input_option='USER_ENTERED')
        
        # 7. FORMATAÇÃO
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