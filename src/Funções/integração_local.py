import os
import pandas as pd
import numpy as np
import time
import traceback
from openpyxl import load_workbook

PASTA_DADOS = os.getenv("PASTA_DADOS", "Integração google sheets")

# Nome exato do seu arquivo
NOME_ARQUIVO = "Base de Dados - Saving.xlsx"
CAMINHO_ARQUIVO = os.path.join(PASTA_DADOS, NOME_ARQUIVO)


def configurar_caminho_local():
    """Garante que a pasta/arquivo existem e retorna o caminho."""
    _garantir_caminho()
    return CAMINHO_ARQUIVO

def _garantir_caminho():
    """Garante que a pasta e o arquivo Excel existam."""
    if not os.path.exists(PASTA_DADOS):
        os.makedirs(PASTA_DADOS)
    
    if not os.path.exists(CAMINHO_ARQUIVO):
        # Cria um Excel vazio com uma aba 'Init' se não existir
        try:
            with pd.ExcelWriter(CAMINHO_ARQUIVO, engine='openpyxl') as writer:
                pd.DataFrame().to_excel(writer, sheet_name='Init', index=False)
        except Exception as e:
            print(f"Erro ao criar arquivo inicial: {e}")

def _formatar_apenas_novos(valor):
    """Formata números para o padrão Brasileiro (Vírgula como decimal)."""
    if pd.isna(valor) or str(valor).strip() == "":
        return ""
    
    val_str = str(valor).strip()
    if ',' in val_str and '.' not in val_str:
        return val_str

    try:
        val_float = float(val_str)
        # Formata com vírgula e remove zeros excessivos
        return f"{val_float:.10f}".rstrip('0').rstrip('.').replace('.', ',')
    except:
        return val_str

def _limpar_numero_local(valor):
    """Converte string BR (com vírgula) para float Python."""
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

def salvar_dados_local(planilha, modo, dados):
    """
    Lê o histórico do Excel local, remove o mês atual (para evitar duplicata) e salva.
    'planilha' aqui é o caminho do arquivo (string).
    """
    caminho = planilha
    nome_aba = f"Historico_{modo.replace('ç', 'c').capitalize()}"
    
    try:
        # 1. Tenta ler o histórico existente
        try:
            df_historico = pd.read_excel(caminho, sheet_name=nome_aba, dtype=str)
        except (ValueError, FileNotFoundError):
            df_historico = pd.DataFrame()

        # 2. Prepara os dados novos
        df_novo = dados.copy()
        if 'data' in df_novo.columns:
            df_novo['data'] = pd.to_datetime(df_novo['data'])
            df_novo['Ano'] = df_novo['data'].dt.year
            df_novo['Mês'] = df_novo['data'].dt.month
            df_novo.rename(columns={'data': 'Data', 'codigo': 'Material'}, inplace=True)
        
        # Define Ano/Mês atual para substituição
        if not df_novo.empty:
            ano_atual = str(df_novo['Ano'].iloc[0])
            mes_atual = str(df_novo['Mês'].iloc[0])
            
            # Filtra histórico: Mantém tudo que NÃO for do mês/ano atual
            if not df_historico.empty and 'Ano' in df_historico.columns and 'Mês' in df_historico.columns:
                df_historico = df_historico[
                    ~((df_historico['Ano'].astype(str) == ano_atual) & 
                      (df_historico['Mês'].astype(str) == mes_atual))
                ]

        # 3. Formata os dados novos
        for col in df_novo.columns:
             if col not in ['Data', 'Material', 'Descrição', 'descricao_item', 'centro', 'comprador', 'categoria', 'Ano', 'Mês', 'tipo']:
                 df_novo[col] = df_novo[col].apply(_formatar_apenas_novos)
             df_novo[col] = df_novo[col].astype(str)

        # Remove colunas auxiliares antes de salvar
        cols_aux = ['Ano', 'Mês']
        df_novo = df_novo.drop(columns=[c for c in cols_aux if c in df_novo.columns], errors='ignore')

        # 4. Concatena e Salva
        df_final = pd.concat([df_historico, df_novo], ignore_index=True)
        
        # Modo 'a' (append) com replace na aba se ela existir
        with pd.ExcelWriter(caminho, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
            df_final.to_excel(writer, sheet_name=nome_aba, index=False)
            
        return True

    except Exception as e:
        traceback.print_exc()
        raise Exception(f"Erro ao salvar Excel local: {str(e)}")

def salvar_indicadores_local(planilha, df_indicadores):
    """Salva indicadores no Excel local, garantindo que apenas o ULTIMO seja 'ATUAL'."""
    caminho = planilha
    nome_aba = 'Indicadores_Economicos'
    
    if df_indicadores.empty: return

    try:
        linha_atual = df_indicadores.iloc[[0]].copy()
        
        # 1. Garante que a linha nova é a ATUAL
        linha_atual['Tipo_Linha'] = 'ATUAL' 
        
        # Formatação
        cols_ignorar = ['Ano', 'Mês', 'Data Consulta', 'Mês Ref. Anterior', 'Tipo_Linha']
        for col in linha_atual.columns:
            if col not in cols_ignorar:
                linha_atual[col] = linha_atual[col].apply(_formatar_apenas_novos)
            linha_atual[col] = linha_atual[col].astype(str)

        ano_ref = str(linha_atual['Ano'].iloc[0])
        mes_ref = str(linha_atual['Mês'].iloc[0])

        # 2. Lê histórico existente
        try:
            df_hist = pd.read_excel(caminho, sheet_name=nome_aba, dtype=str)
        except (ValueError, FileNotFoundError):
            df_hist = pd.DataFrame()

        # 3. LIMPEZA CRÍTICA: Remove 'ATUAL' de tudo que já estava lá
        if not df_hist.empty and 'Tipo_Linha' in df_hist.columns:
            # Transforma tudo que era 'ATUAL' em vazio ou 'HISTORICO'
            df_hist.loc[df_hist['Tipo_Linha'] == 'ATUAL', 'Tipo_Linha'] = ''

        # 4. Remove duplicata do mês que estamos salvando agora (se já existir)
        if not df_hist.empty and 'Ano' in df_hist.columns and 'Mês' in df_hist.columns:
            df_hist = df_hist[
                ~((df_hist['Ano'].astype(str) == ano_ref) & 
                  (df_hist['Mês'].astype(str) == mes_ref))
            ]

        # 5. Concatena: Histórico Limpo + Linha Atual Nova
        df_final = pd.concat([df_hist, linha_atual], ignore_index=True)

        with pd.ExcelWriter(caminho, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
            df_final.to_excel(writer, sheet_name=nome_aba, index=False)
        
        return True

    except Exception as e:
        raise Exception(f"Erro indicadores Excel: {str(e)}")

def atualizar_aba_completa(planilha, nome_aba, df_novo):
    """Sobrescreve uma aba inteira no arquivo Excel."""
    caminho = planilha 
    try:
        df_save = df_novo.copy()
        if isinstance(df_save.index, pd.RangeIndex):
            df_save = df_save.reset_index(drop=True)
            
        # Formatação
        for col in df_save.columns:
             if 'codigo' not in str(col).lower() and 'material' not in str(col).lower() and 'descrição' not in str(col).lower():
                 df_save[col] = df_save[col].apply(_formatar_apenas_novos)
             df_save[col] = df_save[col].astype(str)

        with pd.ExcelWriter(caminho, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
            df_save.to_excel(writer, sheet_name=nome_aba, index=False)
            
        return True
    except Exception as e:
        print(f"Erro ao salvar aba {nome_aba}: {e}")
        return False

def gerar_resumo_por_item_consolidado(planilha, ano_atual, nome_aba_destino="Saving_por_Item", df_fallback=None):
    """Gera resumo consolidado lendo do Excel local."""
    print(f"\n[DEBUG] === INICIANDO RESUMO POR ITEM (ANO {ano_atual}) ===")
    nome_aba_origem = "Historico_Saving_consolidado"
    caminho = planilha
    
    df = pd.DataFrame()

    try:
        # 1. Lê histórico do Excel
        try:
            print(f"[DEBUG] Lendo histórico do arquivo: {caminho}")
            df = pd.read_excel(caminho, sheet_name=nome_aba_origem, dtype=str)
        except (ValueError, FileNotFoundError):
            print(f"⚠️ [AVISO] Aba '{nome_aba_origem}' não encontrada.")
            df = pd.DataFrame()

        # Fallback se vazio
        if df.empty and df_fallback is not None and not df_fallback.empty:
            print("⚠️ [FALLBACK] Usando dados da memória.")
            df = df_fallback.copy()
            cols_map = {'data': 'Data', 'codigo': 'Material', 'descricao_item': 'Descrição'}
            df.rename(columns={k: v for k, v in cols_map.items() if k in df.columns}, inplace=True)
            for col in df.columns:
                df[col] = df[col].astype(str)

        if df.empty:
            print(f"❌ [ERRO] Nenhum dado encontrado.")
            return False

        # 2. Filtro de Ano
        df.columns = df.columns.str.strip()
        col_data = next((c for c in df.columns if c.lower() == 'data'), None)
        
        if col_data:
            df['Data_dt'] = pd.to_datetime(df[col_data], dayfirst=True, errors='coerce')
            df = df.dropna(subset=['Data_dt'])
            df['Ano_calc'] = df['Data_dt'].dt.year
            
            df_ano = df[df['Ano_calc'].astype(str) == str(ano_atual)].copy()
            if df_ano.empty and not df.empty:
                df_ano = df.copy() # Fallback
            df = df_ano
        
        # 3. Limpeza Numérica
        cols_soma = ['saving', 'valor_liquido_total', 'quantidade']
        for col in cols_soma:
            real_col = next((c for c in df.columns if c.lower() == col.lower()), None)
            if real_col:
                df[real_col] = df[real_col].apply(_limpar_numero_local)
                df.rename(columns={real_col: col}, inplace=True)

        # 4. Agrupamento
        group_cols = []
        if 'Ano_calc' in df.columns: group_cols.append('Ano_calc')
        
        col_cod = next((c for c in df.columns if c.lower() in ['codigo', 'material']), None)
        if col_cod: 
            df.rename(columns={col_cod: 'codigo'}, inplace=True)
            group_cols.append('codigo')

        col_desc = next((c for c in df.columns if c.lower() in ['descricao_item', 'descrição', 'descricao']), None)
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

        agg_dict = {}
        for c in cols_soma:
            if c in df.columns: agg_dict[c] = 'sum'
            
        cols_info = ['categoria', 'comprador', 'indexador', 'principaismp']
        for c in cols_info:
            real_c = next((col for col in df.columns if col.lower() == c.lower()), None)
            if real_c: agg_dict[real_c] = 'first'

        df_resumo_novo = df.groupby(group_cols, as_index=False).agg(agg_dict)
        if 'Ano_calc' in df_resumo_novo.columns:
            df_resumo_novo.rename(columns={'Ano_calc': 'data'}, inplace=True)

        # 5. Mesclagem com outros anos
        try:
            df_antigo = pd.read_excel(caminho, sheet_name=nome_aba_destino, dtype=str)
            if 'data' in df_antigo.columns:
                # Remove o ano que estamos recalculando
                df_antigo = df_antigo[df_antigo['data'].astype(str) != str(ano_atual)]
            df_final = pd.concat([df_antigo, df_resumo_novo], ignore_index=True)
        except:
            df_final = df_resumo_novo

        # 6. Cálculos Finais
        for c in ['saving', 'valor_liquido_total', 'quantidade']:
            if c in df_final.columns:
                df_final[c] = pd.to_numeric(df_final[c], errors='coerce').fillna(0)

        if 'valor_liquido_total' in df_final.columns and 'quantidade' in df_final.columns:
            df_final['preco_medio'] = np.where(df_final['quantidade'] > 0, df_final['valor_liquido_total'] / df_final['quantidade'], 0)

        if 'saving' in df_final.columns and 'valor_liquido_total' in df_final.columns:
            df_final['saving_perc'] = np.where(df_final['valor_liquido_total'] != 0, (df_final['saving'] / df_final['valor_liquido_total']), 0)

        if 'saving' in df_final.columns:
            df_final.sort_values(by=['data', 'saving'], ascending=[False, True], inplace=True)

        print(f"[DEBUG] Salvando {len(df_final)} linhas no resumo.")
        return atualizar_aba_completa(planilha, nome_aba_destino, df_final)

    except Exception as e:
        print(f"❌ [ERRO CRÍTICO] Resumo: {str(e)}")
        traceback.print_exc()
        return False