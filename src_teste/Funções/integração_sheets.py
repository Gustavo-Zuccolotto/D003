import os
import json
import gspread
import pandas as pd
import numpy as np
import time
import traceback
from dotenv import load_dotenv
from oauth2client.service_account import ServiceAccountCredentials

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
    """Autentica e retorna o cliente e a planilha."""
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    
    if not GOOGLE_CREDENTIALS_JSON:
        raise ValueError("A variável de ambiente GOOGLE_SHEETS_CREDENTIALS não foi definida.")

    creds_dict = json.loads(GOOGLE_CREDENTIALS_JSON)
    credentials = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
    client = gspread.authorize(credentials)
    
    nome_planilha = "Base de Dados Unificada - Saving"
    
    try:
        SPREADSHEET_ID = os.getenv("SPREADSHEET_ID")
        if SPREADSHEET_ID:
            planilha = client.open_by_key(SPREADSHEET_ID)
        else:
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

def _formatar_apenas_novos(valor):
    """
    Função DESTRUIDORA DE PONTOS.
    Pega um float do Python (2.50) e transforma em Texto BR (2,50).
    """
    if pd.isna(valor) or str(valor).strip() == "":
        return ""
    
    val_str = str(valor).strip()
    
    # Se já parece texto formatado (tem vírgula e não tem ponto), devolve igual
    if ',' in val_str and '.' not in val_str:
        return val_str

    try:
        # Se for float ou int ou string com ponto
        val_float = float(val_str)
        # Formata com vírgula e 4 casas, remove zeros e ponto final
        return f"{val_float:.10f}".rstrip('0').rstrip('.').replace('.', ',')
    except:
        return val_str

def salvar_dados_sheets(planilha, modo, dados):
    """
    Salva dados preservando o histórico INTACTO.
    """
    try:
        nome_aba = f"Historico_{modo.replace('ç', 'c').capitalize()}"
        
        if 'codigo' not in dados.columns or 'data' not in dados.columns:
            raise ValueError("Colunas 'data' e 'codigo' são obrigatórias.")

        # --- 1. PREPARA OS DADOS NOVOS ---
        df_novo = dados.copy()
        df_novo['data'] = pd.to_datetime(df_novo['data'])
        df_novo['Ano'] = df_novo['data'].dt.year
        df_novo['Mês'] = df_novo['data'].dt.month
        
        df_novo.rename(columns={'data': 'Data', 'codigo': 'Material'}, inplace=True)
        
        ano_atual = df_novo['Ano'].iloc[0]
        mes_atual = df_novo['Mês'].iloc[0]
        
        cols_auxiliares = ['Ano', 'Mês']
        header_final = [col for col in df_novo.columns if col not in cols_auxiliares]
        
        # --- 2. FORMATA APENAS O NOVO (AQUI É O SEGREDO) ---
        # Antes de misturar com o histórico, formatamos o novo para o padrão BR
        for col in df_novo.columns:
            if col not in ['Data', 'Material', 'Descrição', 'descricao_item', 'centro', 'comprador', 'categoria', 'Ano', 'Mês']:
                df_novo[col] = df_novo[col].apply(_formatar_apenas_novos)
            df_novo[col] = df_novo[col].astype(str)

        df_novo_limpo = df_novo.drop(columns=cols_auxiliares)

        # --- 3. LÊ O HISTÓRICO (SEM TOCAR NELE) ---
        try:
            worksheet = planilha.worksheet(nome_aba)
            # get_all_values retorna TUDO como STRING. Isso é perfeito, pois não corrompe o dado.
            todos_valores = worksheet.get_all_values()
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title=nome_aba, rows="1000", cols="30")
            todos_valores = []

        if todos_valores:
            headers_sheets = todos_valores[0]
            dados_sheets = todos_valores[1:]
            existing_df = pd.DataFrame(dados_sheets, columns=headers_sheets)
        else:
            existing_df = pd.DataFrame(columns=header_final)

        # --- 4. FILTRA E CONCATENA ---
        df_historico_mantido = pd.DataFrame()
        
        if not existing_df.empty and 'Data' in existing_df.columns:
            # Converte data só para filtrar, mas mantém o DF original intacto
            datas_temp = pd.to_datetime(existing_df['Data'], errors='coerce')
            filtro_remover = (datas_temp.dt.year == ano_atual) & (datas_temp.dt.month == mes_atual)
            
            # Aqui pegamos as linhas do existing_df ORIGINAL (que são strings puras do sheets)
            # NÃO APLICAMOS NENHUMA FORMATAÇÃO NELE.
            df_historico_mantido = existing_df[~filtro_remover].copy()
        else:
            df_historico_mantido = existing_df

        # Garante alinhamento de colunas
        df_final = pd.concat([df_historico_mantido, df_novo_limpo], ignore_index=True)
        
        # --- 5. ORDENAÇÃO (Opcional, mas precisa cuidado para não estragar data) ---
        if 'Data' in df_final.columns:
            # Cria coluna auxiliar para ordenar sem estragar a string original
            df_final['_data_sort'] = pd.to_datetime(df_final['Data'], errors='coerce')
            df_final.sort_values(by='_data_sort', inplace=True)
            df_final.drop(columns=['_data_sort'], inplace=True)

        # --- 6. SALVA ---
        worksheet.clear()
        dados_lista = [df_final.columns.tolist()] + df_final.fillna('').values.tolist()
        worksheet.update(dados_lista, value_input_option='USER_ENTERED')
        
        # Formatação Visual (Moeda/Porcentagem) no Google Sheets
        try:
            time.sleep(1)
            num_rows = len(dados_lista)
            if num_rows > 1:
                currency_fmt = {"numberFormat": {"type": "NUMBER", "pattern": "R$ #,##0.00"}}
                cols_moeda = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving']
                for col in cols_moeda:
                    if col in df_final.columns:
                        col_idx = df_final.columns.get_loc(col) + 1
                        letra = _get_column_letter(col_idx)
                        worksheet.format(f"{letra}2:{letra}{num_rows}", currency_fmt)
        except:
            pass

        return True

    except Exception as e:
        traceback.print_exc()
        raise Exception(f"Erro ao salvar: {str(e)}")

def salvar_indicadores_sheets(planilha, df_indicadores):
    """
    Salva indicadores preservando histórico.
    """
    try:
        nome_aba = 'Indicadores_Economicos'
        if df_indicadores.empty: return

        # Prepara o NOVO (Formata aqui)
        linha_atual = df_indicadores.iloc[[0]].copy()
        
        # Formata o novo
        cols_ignorar = ['Ano', 'Mês', 'Data Consulta', 'Mês Ref. Anterior']
        for col in linha_atual.columns:
            if col not in cols_ignorar:
                linha_atual[col] = linha_atual[col].apply(_formatar_apenas_novos)
            linha_atual[col] = linha_atual[col].astype(str)

        ano_ref = int(linha_atual['Ano'].iloc[0])
        mes_ref = str(linha_atual['Mês'].iloc[0])

        try:
            worksheet = planilha.worksheet(nome_aba)
            todos_valores = worksheet.get_all_values()
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title=nome_aba, rows="1000", cols="20")
            todos_valores = []

        if todos_valores:
            headers = todos_valores[0]
            existing_df = pd.DataFrame(todos_valores[1:], columns=headers)
        else:
            existing_df = pd.DataFrame(columns=linha_atual.columns)

        # Filtra histórico (sem tocar nos valores)
        df_mantido = pd.DataFrame()
        if not existing_df.empty:
            # Cria chave temporária só pra filtrar
            existing_df['_chave'] = existing_df['Ano'].astype(str) + '-' + existing_df['Mês'].astype(str)
            chave_atual = f"{ano_ref}-{mes_ref}"
            df_mantido = existing_df[existing_df['_chave'] != chave_atual].copy()
            df_mantido.drop(columns=['_chave'], inplace=True)
        else:
            df_mantido = existing_df

        # Concatena
        df_final = pd.concat([df_mantido, linha_atual], ignore_index=True)
        
        # Ordena
        meses_ordem = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6, 
                       "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}
        try:
            df_final['_mes_num'] = df_final['Mês'].map(lambda x: meses_ordem.get(str(x).lower(), 0))
            df_final.sort_values(by=['Ano', '_mes_num'], inplace=True)
            df_final.drop(columns=['_mes_num'], inplace=True)
        except:
            pass

        worksheet.clear()
        dados_lista = [df_final.columns.tolist()] + df_final.fillna('').values.tolist()
        worksheet.update(dados_lista, value_input_option='USER_ENTERED')
        
        return True

    except Exception as e:
        raise Exception(f"Erro ao salvar indicadores: {str(e)}")

def atualizar_aba_completa(planilha, nome_aba, df_novo):
    """
    Reescreve uma aba inteira (para tabelas auxiliares que não são histórico acumulado).
    Aqui formatamos tudo pois é substituição total.
    """
    try:
        try:
            worksheet = planilha.worksheet(nome_aba)
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title=nome_aba, rows="1000", cols="20")

        df_save = df_novo.copy()
        
        if isinstance(df_save.index, pd.RangeIndex):
             df_save = df_save.reset_index(drop=True)
        
        # Corrige headers duplicados/vazios
        novas_colunas = []
        colunas_existentes = {}
        for col in df_save.columns:
            col_str = str(col).strip()
            if not col_str: col_str = "Coluna_Extra"
            if col_str in colunas_existentes:
                colunas_existentes[col_str] += 1
                col_str = f"{col_str}_{colunas_existentes[col_str]}"
            else:
                colunas_existentes[col_str] = 1
            novas_colunas.append(col_str)
        df_save.columns = novas_colunas
        
        # Formata tudo (pois é aba de configuração/referência)
        for col in df_save.columns:
            if 'codigo' not in col.lower() and 'material' not in col.lower() and 'descrição' not in col.lower():
                df_save[col] = df_save[col].apply(_formatar_apenas_novos)
            df_save[col] = df_save[col].astype(str)

        worksheet.clear()
        dados_lista = [df_save.columns.tolist()] + df_save.values.tolist()
        worksheet.update(dados_lista, value_input_option='USER_ENTERED')
        
        return True

    except Exception as e:
        raise Exception(f"Erro ao atualizar aba {nome_aba}: {str(e)}")  