import os
import json
import gspread
import pandas as pd
import numpy as np
import time
import traceback
import re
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
    Formata números para o padrão Brasileiro (Vírgula como decimal).
    """
    if pd.isna(valor) or str(valor).strip() == "":
        return ""
    
    val_str = str(valor).strip()
    
    if ',' in val_str and '.' not in val_str:
        return val_str

    try:
        val_float = float(val_str)
        # Formata com vírgula
        return f"{val_float:.10f}".rstrip('0').rstrip('.').replace('.', ',')
    except:
        return val_str

def _limpar_numero_sheets(valor):
    """
    Limpeza AGRESSIVA para ler dados do Sheets e converter para float Python.
    Remove 'R$', espaços, e trata inverte ponto/vírgula.
    """
    if pd.isna(valor): return 0.0
    s = str(valor).strip()
    if not s: return 0.0
    
    # Remove símbolos de moeda e espaços
    s = s.replace('R$', '').replace('%', '').strip()
    
    try:
        # Se tiver vírgula e ponto (ex: 1.000,50) -> Tira ponto, troca virgula por ponto
        if '.' in s and ',' in s:
            s = s.replace('.', '').replace(',', '.')
        # Se tiver só vírgula (ex: 1000,50) -> Troca por ponto
        elif ',' in s:
            s = s.replace(',', '.')
        # Se tiver só ponto (ex: 1000.50) -> Mantém (padrão Python)
        
        return float(s)
    except:
        return 0.0

def salvar_dados_sheets(planilha, modo, dados):
    """
    Salva dados preservando o histórico INTACTO.
    """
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
                    # Filtra remove dados do mês atual para sobrescrever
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
        
        # Formatação Visual Opcional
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
    """
    Salva indicadores preservando histórico intacto.
    """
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
    """
    Substituição total segura.
    """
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

# --- FUNÇÃO PRINCIPAL: RESUMO ACUMULADO ---
def gerar_resumo_anual_acumulado(planilha, ano_atual):
    """
    Lê a aba 'Historico_Saving_consolidado', converte tudo para número,
    soma o acumulado do ano e recalcula as médias (preço/ref).
    """
    try:
        nome_aba_origem = "Historico_Saving_consolidado"
        nome_aba_destino = f"Resumo_Acumulado_{ano_atual}"
        
        print(f"[RESUMO] Lendo '{nome_aba_origem}' para gerar '{nome_aba_destino}'...")

        # 1. Lê o Histórico Completo
        try:
            worksheet_origem = planilha.worksheet(nome_aba_origem)
            todos_valores = worksheet_origem.get_all_values()
            if not todos_valores: return
            headers = todos_valores[0]
            dados = todos_valores[1:]
            df = pd.DataFrame(dados, columns=headers)
        except gspread.exceptions.WorksheetNotFound:
            print(f"Aba origem '{nome_aba_origem}' não encontrada.")
            return

        # 2. Filtra o Ano Atual
        if 'Data' in df.columns:
            df['Data_dt'] = pd.to_datetime(df['Data'], errors='coerce')
            df['Ano_calc'] = df['Data_dt'].dt.year
            df_ano = df[df['Ano_calc'].astype(str) == str(ano_atual)].copy()
        elif 'Ano' in df.columns:
            df_ano = df[df['Ano'].astype(str) == str(ano_atual)].copy()
        else:
            df_ano = df.copy()

        if df_ano.empty:
            print(f"Sem dados para o ano {ano_atual}.")
            return

        # 3. LIMPEZA NUMÉRICA ROBUSTA
        # Aplica _limpar_numero_sheets em todas as colunas que serão somadas
        cols_soma = ['saving', 'valor_liquido_total', 'quantidade']
        
        for col in cols_soma:
            if col in df_ano.columns:
                df_ano[col] = df_ano[col].apply(_limpar_numero_sheets)

        # 4. AGRUPAMENTO (SOMA)
        # Agrupa por Material (codigo), Centro e Tipo (se existir)
        group_cols = []
        if 'codigo' in df_ano.columns: group_cols.append('codigo')
        elif 'Material' in df_ano.columns: group_cols.append('Material')
        
        if 'centro' in df_ano.columns: group_cols.append('centro')
        if 'tipo' in df_ano.columns: group_cols.append('tipo')
        
        if not group_cols:
            print("Erro: Não encontrei coluna 'codigo' ou 'Material' para agrupar.")
            return

        # Dicionário de Agregação
        agg_dict = {c: 'sum' for c in cols_soma if c in df_ano.columns}
        
        # Para as outras colunas (Descrição, Comprador, etc), pega o PRIMEIRO valor
        cols_texto = [c for c in df_ano.columns if c not in group_cols and c not in cols_soma and c not in ['Data', 'Data_dt', 'Ano_calc']]
        for c in cols_texto:
            agg_dict[c] = 'first'

        # Executa o agrupamento
        df_resumo = df_ano.groupby(group_cols, as_index=False).agg(agg_dict)

        # 5. RECALCULO DE MÉDIAS E PERCENTUAIS (Para manter as mesmas colunas)
        
        # Preço Médio Anual (preco_sem_imposto) = Total Gasto / Total Qtd
        if 'valor_liquido_total' in df_resumo.columns and 'quantidade' in df_resumo.columns:
            df_resumo['preco_sem_imposto'] = np.where(
                df_resumo['quantidade'] > 0,
                df_resumo['valor_liquido_total'] / df_resumo['quantidade'],
                0
            )

        # Ref. Mercado Anual (ref_merc)
        # Se Saving = (Ref - Preço) * Qtd -> Ref = (Saving / Qtd) + Preço
        if 'saving' in df_resumo.columns and 'quantidade' in df_resumo.columns and 'preco_sem_imposto' in df_resumo.columns:
             df_resumo['ref_merc'] = np.where(
                df_resumo['quantidade'] > 0,
                (df_resumo['saving'] / df_resumo['quantidade']) + df_resumo['preco_sem_imposto'],
                0
            )

        # Saving % Anual (saving_perc) = Total Saving / Total Gasto
        if 'saving' in df_resumo.columns and 'valor_liquido_total' in df_resumo.columns:
            df_resumo['saving_perc'] = np.where(
                df_resumo['valor_liquido_total'] != 0,
                (df_resumo['saving'] / df_resumo['valor_liquido_total']) * 100,
                0
            )
            
        # Define Data como o último dia do ano (apenas referência)
        df_resumo['Data'] = f"{ano_atual}-12-31"

        # 6. Salva (A função atualizar_aba_completa já formata para BR)
        atualizar_aba_completa(planilha, nome_aba_destino, df_resumo)
        
        print(f"Resumo Anual atualizado com sucesso em '{nome_aba_destino}'.")

    except Exception as e:
        print(f"Erro ao gerar resumo: {str(e)}")
        traceback.print_exc()