import os
import json
import gspread
import pandas as pd
import numpy as np
import time
import traceback
from dotenv import load_dotenv
from oauth2client.service_account import ServiceAccountCredentials
from gspread.exceptions import APIError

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
    """Formata números para o padrão Brasileiro (Vírgula como decimal)."""
    if pd.isna(valor) or str(valor).strip() == "":
        return ""
    
    val_str = str(valor).strip()
    
    if ',' in val_str and '.' not in val_str:
        return val_str

    try:
        val_float = float(val_str)
        return f"{val_float:.10f}".rstrip('0').rstrip('.').replace('.', ',')
    except:
        return val_str

def _limpar_numero_sheets(valor):
    """Limpeza AGRESSIVA para ler dados do Sheets e converter para float Python."""
    if pd.isna(valor): return 0.0
    s = str(valor).strip()
    if not s: return 0.0
    
    s = s.replace('R$', '').replace('%', '').strip()
    
    try:
        if '.' in s and ',' in s:
            s = s.replace('.', '').replace(',', '.')
        elif ',' in s:
            s = s.replace(',', '.')
        return float(s)
    except:
        return 0.0

def salvar_dados_sheets(planilha, modo, dados):
    """Salva dados preservando o histórico INTACTO."""
    try:
        nome_aba = f"Historico_{modo.replace('ç', 'c').capitalize()}"
        
        if 'codigo' not in dados.columns or 'data' not in dados.columns:
            raise ValueError("Colunas 'data' e 'codigo' são obrigatórias.")

        # --- 1. PREPARA APENAS OS DADOS NOVOS ---
        df_novo = dados.copy()
        df_novo['data'] = pd.to_datetime(df_novo['data'])
        df_novo['Ano'] = df_novo['data'].dt.year
        df_novo['Mês'] = df_novo['data'].dt.month
        
        df_novo.rename(columns={'data': 'Data', 'codigo': 'Material'}, inplace=True)
        
        ano_atual = df_novo['Ano'].iloc[0]
        mes_atual = df_novo['Mês'].iloc[0]
        
        cols_auxiliares = ['Ano', 'Mês']
        header_final = [col for col in df_novo.columns if col not in cols_auxiliares]
        
        # --- 2. FORMATA APENAS O NOVO ---
        for col in df_novo.columns:
            if col not in ['Data', 'Material', 'Descrição', 'descricao_item', 'centro', 'comprador', 'categoria', 'Ano', 'Mês', 'tipo']:
                df_novo[col] = df_novo[col].apply(_formatar_apenas_novos)
            df_novo[col] = df_novo[col].astype(str)

        df_novo_limpo = df_novo.drop(columns=cols_auxiliares)

        # --- 3. LÊ O HISTÓRICO ---
        try:
            worksheet = planilha.worksheet(nome_aba)
            todos_valores = worksheet.get_all_values()
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title=nome_aba, rows="1000", cols="30")
            todos_valores = []

        dados_historico_mantidos = []
        headers = []

        if todos_valores:
            headers = todos_valores[0]
            dados_brutos = todos_valores[1:]
            
            try:
                idx_data = headers.index('Data')
                str_mes_atual = f"{ano_atual}-{mes_atual:02d}"
                
                for linha in dados_brutos:
                    if len(linha) > idx_data and not linha[idx_data].startswith(str_mes_atual):
                        dados_historico_mantidos.append(linha)
                    elif len(linha) > idx_data and not linha[idx_data]:
                        dados_historico_mantidos.append(linha)
            except ValueError:
                dados_historico_mantidos = dados_brutos
        else:
            headers = header_final

        # --- 5. UNIFICAÇÃO ---
        df_novo_limpo = df_novo_limpo.reindex(columns=headers)
        dados_novos_lista = df_novo_limpo.fillna('').values.tolist()
        
        dados_finais = [headers] + dados_historico_mantidos + dados_novos_lista
        
        # --- 6. SALVA ---
        worksheet.clear()
        worksheet.update(dados_finais, value_input_option='USER_ENTERED')
        
        try:
            time.sleep(1)
            num_rows = len(dados_finais)
            if num_rows > 1:
                currency_fmt = {"numberFormat": {"type": "NUMBER", "pattern": "R$ #,##0.00"}}
                cols_moeda = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving']
                for col in cols_moeda:
                    if col in headers:
                        col_idx = headers.index(col) + 1
                        letra = _get_column_letter(col_idx)
                        worksheet.format(f"{letra}2:{letra}{num_rows}", currency_fmt)
        except:
            pass

        return True

    except Exception as e:
        traceback.print_exc()
        raise Exception(f"Erro ao salvar: {str(e)}")

def salvar_indicadores_sheets(planilha, df_indicadores):
    """Salva indicadores preservando histórico intacto."""
    try:
        nome_aba = 'Indicadores_Economicos'
        if df_indicadores.empty: return

        linha_atual = df_indicadores.iloc[[0]].copy()
        
        cols_ignorar = ['Ano', 'Mês', 'Data Consulta', 'Mês Ref. Anterior']
        for col in linha_atual.columns:
            if col not in cols_ignorar:
                linha_atual[col] = linha_atual[col].apply(_formatar_apenas_novos)
            linha_atual[col] = linha_atual[col].astype(str)

        ano_ref = str(linha_atual['Ano'].iloc[0])
        mes_ref = str(linha_atual['Mês'].iloc[0])

        try:
            worksheet = planilha.worksheet(nome_aba)
            todos_valores = worksheet.get_all_values()
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title=nome_aba, rows="1000", cols="20")
            todos_valores = []

        dados_historico = []
        headers = []

        if todos_valores:
            headers = todos_valores[0]
            dados_brutos = todos_valores[1:]
            
            try:
                idx_ano = headers.index('Ano')
                idx_mes = headers.index('Mês')
                
                for linha in dados_brutos:
                    l_ano = str(linha[idx_ano])
                    l_mes = str(linha[idx_mes])
                    if not (l_ano == ano_ref and l_mes == mes_ref):
                         dados_historico.append(linha)
            except:
                 dados_historico = dados_brutos
        else:
            headers = linha_atual.columns.tolist()

        linha_atual = linha_atual.reindex(columns=headers)
        dados_novos = linha_atual.fillna('').values.tolist()
        dados_finais = [headers] + dados_historico + dados_novos
        
        worksheet.clear()
        worksheet.update(dados_finais, value_input_option='USER_ENTERED')
        
        return True

    except Exception as e:
        raise Exception(f"Erro ao salvar indicadores: {str(e)}")

def atualizar_aba_completa(planilha, nome_aba, df_novo):
    """Substituição total segura."""
    try:
        try:
            worksheet = planilha.worksheet(nome_aba)
        except gspread.exceptions.WorksheetNotFound:
            worksheet = planilha.add_worksheet(title=nome_aba, rows="1000", cols="20")

        df_save = df_novo.copy()
        
        if isinstance(df_save.index, pd.RangeIndex):
            df_save = df_save.reset_index(drop=True)
        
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
        
        for col in df_save.columns:
            if 'codigo' not in col.lower() and 'material' not in col.lower() and 'descrição' not in col.lower() and 'comprador' not in col.lower() and 'tipo' not in col.lower():
                df_save[col] = df_save[col].apply(_formatar_apenas_novos)
            df_save[col] = df_save[col].astype(str)

        worksheet.clear()
        dados_lista = [df_save.columns.tolist()] + df_save.values.tolist()
        worksheet.update(dados_lista, value_input_option='USER_ENTERED')
        
        return True

    except Exception as e:
        raise Exception(f"Erro ao atualizar aba {nome_aba}: {str(e)}")

def gerar_resumo_por_item_consolidado(planilha, ano_atual, nome_aba_destino="Saving_por_Item", df_fallback=None):
    print(f"\n[DEBUG] === INICIANDO RESUMO POR ITEM (ANO {ano_atual}) ===")
    nome_aba_origem = "Historico_Saving_consolidado"
    
    df = pd.DataFrame()

    try:
        # --- BLOCO DE LEITURA COM RETRY ---
        tentativas = 0
        max_tentativas = 5
        
        while tentativas < max_tentativas:
            try:
                print(f"[DEBUG] Tentativa de leitura {tentativas+1}/{max_tentativas}...")
                worksheet = planilha.worksheet(nome_aba_origem)
                todos_valores = worksheet.get_all_values()
                
                if todos_valores:
                    headers = todos_valores[0]
                    dados = todos_valores[1:]
                    df = pd.DataFrame(dados, columns=headers)
                
                break 

            except gspread.exceptions.WorksheetNotFound:
                print(f"⚠️ [AVISO] Aba '{nome_aba_origem}' ainda não existe.")
                break 
            except APIError as e:
                if e.response.status_code == 429:
                    wait_time = (tentativas + 1) * 3
                    print(f"⚠️ [COTA] Esperando {wait_time}s...")
                    time.sleep(wait_time)
                    tentativas += 1
                else:
                    print(f"❌ [ERRO API] {e}")
                    break
        
        # --- USO DO FALLBACK ---
        if (df.empty or len(df) == 0) and df_fallback is not None and not df_fallback.empty:
            print("⚠️ [FALLBACK] Histórico vazio ou inacessível. Usando dados da memória (Mês Atual).")
            df = df_fallback.copy()
            cols_map = {'data': 'Data', 'codigo': 'Material', 'descricao_item': 'Descrição'}
            df.rename(columns={k: v for k, v in cols_map.items() if k in df.columns}, inplace=True)
            for col in df.columns:
                df[col] = df[col].astype(str)

        if df.empty:
            print(f"❌ [ERRO] Nenhum dado encontrado.")
            return False

        print(f"[DEBUG] Dados para processar: {len(df)} linhas.")

        # 2. FILTRO DE ANO BLINDADO
        df.columns = df.columns.str.strip()
        col_data = next((c for c in df.columns if c.lower() == 'data'), None)
        
        if col_data:
            df['Data_dt'] = pd.to_datetime(df[col_data], dayfirst=True, errors='coerce')
            df = df.dropna(subset=['Data_dt'])
            df['Ano_calc'] = df['Data_dt'].dt.year
            
            df_ano = df[df['Ano_calc'].astype(str) == str(ano_atual)].copy()
            
            if df_ano.empty:
                print(f"⚠️ [AVISO] Filtro de ano {ano_atual} resultou em 0 linhas.")
                if not df.empty:
                    print("   -> ATIVANDO MODO FALLBACK: Usando todos os dados disponíveis.")
                    df_ano = df.copy()
            
            df = df_ano
        else:
            print("⚠️ [AVISO] Coluna 'Data' não encontrada. Usando todas as linhas.")

        if df.empty:
            return False

        # 3. LIMPEZA NUMÉRICA
        cols_soma = ['saving', 'valor_liquido_total', 'quantidade']
        for col in cols_soma:
            real_col = next((c for c in df.columns if c.lower() == col.lower()), None)
            if real_col:
                df[real_col] = df[real_col].apply(_limpar_numero_sheets)
                df.rename(columns={real_col: col}, inplace=True)

        # 4. DEFINIR COLUNAS DE AGRUPAMENTO
        group_cols = []
        if 'Ano_calc' in df.columns:
            group_cols.append('Ano_calc')

        col_cod = next((c for c in df.columns if c.lower() in ['codigo', 'material']), None)
        if col_cod: 
            df.rename(columns={col_cod: 'codigo'}, inplace=True)
            group_cols.append('codigo')

        col_desc = next((c for c in df.columns if c.lower() in ['descricao_item', 'descrição', 'descricao', 'description']), None)
        if col_desc: 
            df.rename(columns={col_desc: 'descricao_item'}, inplace=True)
            group_cols.append('descricao_item')
        
        col_centro = next((c for c in df.columns if c.lower() == 'centro'), None)
        if col_centro:
            df.rename(columns={col_centro: 'centro'}, inplace=True)
            group_cols.append('centro')

        col_tipo = next((c for c in df.columns if c.lower() == 'tipo'), None)
        if col_tipo: 
            df.rename(columns={col_tipo: 'tipo'}, inplace=True)
            group_cols.append('tipo')

        # 5. EXECUTA O GROUPBY (DADOS NOVOS)
        agg_dict = {}
        for c in cols_soma:
            if c in df.columns:
                agg_dict[c] = 'sum'
            
        cols_info = ['categoria', 'comprador', 'indexador', 'principaismp', 'Categoria', 'Comprador', 'fornecedor', 'Fornecedor']
        for c in cols_info:
            real_c = next((col for col in df.columns if col.lower() == c.lower()), None)
            if real_c:
                agg_dict[real_c] = 'first'

        df_resumo_novo = df.groupby(group_cols, as_index=False).agg(agg_dict)

        if 'Ano_calc' in df_resumo_novo.columns:
            df_resumo_novo.rename(columns={'Ano_calc': 'data'}, inplace=True)

        # --- NOVO BLOCO: MESCLAGEM COM DADOS EXISTENTES (PARA NÃO SOBRESCREVER ANOS ANTERIORES) ---
        try:
            ws_destino = planilha.worksheet(nome_aba_destino)
            dados_antigos = ws_destino.get_all_values()
            if dados_antigos:
                df_antigo = pd.DataFrame(dados_antigos[1:], columns=dados_antigos[0])
                # Remove apenas as linhas do ano atual que já estavam lá para evitar duplicidade
                if 'data' in df_antigo.columns:
                    df_antigo = df_antigo[df_antigo['data'].astype(str) != str(ano_atual)]
                
                # Une o que já existia (outros anos) com o resumo do ano atual
                df_final = pd.concat([df_antigo, df_resumo_novo], ignore_index=True)
            else:
                df_final = df_resumo_novo
        except gspread.exceptions.WorksheetNotFound:
            df_final = df_resumo_novo

        # 6. CÁLCULOS FINAIS SOBRE A BASE CONSOLIDADA
        # Força conversão para garantir que o cálculo do preço médio funcione no concat
        for c in ['saving', 'valor_liquido_total', 'quantidade']:
            if c in df_final.columns:
                df_final[c] = pd.to_numeric(df_final[c].astype(str).str.replace(',', '.'), errors='coerce').fillna(0)

        if 'valor_liquido_total' in df_final.columns and 'quantidade' in df_final.columns:
            df_final['preco_medio'] = np.where(df_final['quantidade'] > 0, df_final['valor_liquido_total'] / df_final['quantidade'], 0)

        if 'saving' in df_final.columns and 'valor_liquido_total' in df_final.columns:
            df_final['saving_perc'] = np.where(df_final['valor_liquido_total'] != 0, (df_final['saving'] / df_final['valor_liquido_total']), 0)

        if 'saving' in df_final.columns:
            # Ordena por ano (data) descendente e depois pelo saving
            df_final.sort_values(by=['data', 'saving'], ascending=[False, True], inplace=True)

        # 7. SALVAR
        print(f"[DEBUG] Salvando {len(df_final)} linhas no resumo (Consolidado Multianual)...")
        return atualizar_aba_completa(planilha, nome_aba_destino, df_final)

    except Exception as e:
        print(f"❌ [ERRO CRÍTICO] Exceção no resumo: {str(e)}")
        traceback.print_exc()
        return False