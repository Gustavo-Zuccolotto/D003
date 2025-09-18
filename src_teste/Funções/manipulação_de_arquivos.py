import pandas as pd
import streamlit as st
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

def _formatar_planilha_pos_salvamento(caminho_arquivo: Path, abas_para_formatar: list):
    """
    Abre um arquivo Excel existente e aplica a formatação de moeda e percentual
    nas abas e colunas especificadas. Esta é a Fase 2 do salvamento.
    """
    try:
        workbook = load_workbook(caminho_arquivo)
        
        currency_format = 'R$ #,##0.00'
        percent_format = '0.00%'

        cols_currency = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving']
        cols_percent = ['saving_perc']

        for sheet_name in abas_para_formatar:
            if sheet_name in workbook.sheetnames:
                worksheet = workbook[sheet_name]
                
                headers = [cell.value for cell in worksheet[1]]
                header_map = {col_name: i + 1 for i, col_name in enumerate(headers)}

                for col_name in cols_currency:
                    if col_name in header_map:
                        col_letter = get_column_letter(header_map[col_name])
                        worksheet.column_dimensions[col_letter].number_format = currency_format

                for col_name in cols_percent:
                    if col_name in header_map:
                        col_letter = get_column_letter(header_map[col_name])
                        worksheet.column_dimensions[col_letter].number_format = percent_format

        workbook.save(caminho_arquivo)
        print(f"Formatos aplicados com sucesso em {caminho_arquivo.name}")

    except Exception as e:
        print(f"Aviso: Não foi possível aplicar a formatação pós-salvamento. Erro: {e}")


# @st.cache_data
def carregar_dados(arquivo):
    if arquivo is None: return pd.DataFrame()
    try:
        dados = pd.read_excel(arquivo, dtype={'Material': str}, keep_default_na=False)
        return dados
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo principal: {str(e)}")


# @st.cache_data
def carregar_inputs_manuais(ano: int):
    base_path = Path("./Inputs_Manuais")
    file_path = base_path / f"Inputs_Manuais_{ano}.xlsx"
    if not file_path.exists(): raise FileNotFoundError(f"Arquivo de inputs manuais não encontrado: {file_path}")
    try:
        xls = pd.ExcelFile(file_path)
        inputs_itens = pd.read_excel(xls, sheet_name="Itens")
        inputs_itens.columns = inputs_itens.columns.str.strip()
        inputs_itens['codigo'] = inputs_itens['codigo'].astype(str)
        inputs_fixos = pd.read_excel(xls, sheet_name='Fixos')
        return inputs_fixos, inputs_itens
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de inputs manuais '{file_path.name}': {str(e)}")


# @st.cache_data
def carregar_referencia_itens(ref_file_path: Path):
    if not ref_file_path or not ref_file_path.exists(): raise FileNotFoundError(f"Arquivo de referência de Itens não encontrado: {ref_file_path}")
    try:
        referencia = pd.read_excel(ref_file_path, dtype=str)
        referencia.columns = referencia.columns.str.strip().str.lower().str.replace('[^a-z0-9_]', '', regex=True)
        return referencia
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de referência de Itens: {str(e)}")


# @st.cache_data
def carregar_dados_compras_ano_anterior(ano_anterior: int):
    base_path = Path("./Compras")
    file_path = base_path / f"Compras_{ano_anterior}.xlsx"
    if not file_path.exists(): raise FileNotFoundError(f"Arquivo de compras do ano anterior não encontrado: {file_path}")
    try:
        xls = pd.ExcelFile(file_path)
        dados_compras = pd.read_excel(file_path, sheet_name=xls.sheet_names[0], dtype={'Código': str}, decimal=',')
        dados_compras.columns = dados_compras.columns.str.strip()
        dados_compras = dados_compras[['Código', 'Preço Médio']].copy().dropna().drop_duplicates(subset=['Código'])
        dados_compras = dados_compras.rename(columns={'Preço Médio': 'preco_anterior'})
        return dados_compras
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de compras '{file_path.name}': {str(e)}")
    

# @st.cache_data- Estava retornando uma linha de indicadores zerada, o que não é desejado.
def carregar_historico_indicadores(caminho_arquivo: Path):
    if not caminho_arquivo.exists(): return pd.DataFrame()
    try:
        with pd.ExcelFile(caminho_arquivo) as xls:
            if "indicadores" in xls.sheet_names:
                return pd.read_excel(xls, sheet_name="indicadores")
            return pd.DataFrame()
    except Exception:
        return pd.DataFrame()

# Em manipulação_de_arquivos.py

def salvar_relatorio_excel_completo(
    caminho_arquivo: Path, 
    df_resultado_mes: pd.DataFrame, 
    nome_aba_mes: str,
    df_historico_indicadores: pd.DataFrame
):
    """
    Salva o relatório em duas fases: primeiro os dados, depois a formatação.
    Versão corrigida para evitar divisão repetida e lidar melhor com tipos.
    """
    try:
        dados_existentes = {}
        if caminho_arquivo.exists():
            with pd.ExcelFile(caminho_arquivo) as xls:
                for sheet_name in xls.sheet_names:
                    # Lê o histórico garantindo que os dados numéricos sejam preservados
                    dados_existentes[sheet_name] = pd.read_excel(xls, sheet_name=sheet_name)
        
        df_historico_saving = dados_existentes.get('historico', pd.DataFrame())
        
        # Garante que as colunas numéricas no histórico antigo sejam do tipo correto
        if not df_historico_saving.empty:
            cols_to_numeric = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']
            for col in cols_to_numeric:
                if col in df_historico_saving.columns:
                    df_historico_saving[col] = pd.to_numeric(df_historico_saving[col], errors='coerce')

        # Garante que o resultado do mês atual também tenha tipos numéricos corretos
        df_resultado_mes_clean = df_resultado_mes.copy()
        for col in ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']:
             if col in df_resultado_mes_clean.columns:
                df_resultado_mes_clean[col] = pd.to_numeric(df_resultado_mes_clean[col], errors='coerce')
        
        # Lógica para remover o mês atual do histórico se ele já existir (prevenindo duplicatas)
        if not df_resultado_mes_clean.empty:
            periodo_atual = pd.to_datetime(df_resultado_mes_clean['data']).iloc[0].to_period('M')
            if not df_historico_saving.empty and 'data' in df_historico_saving.columns:
                df_historico_saving = df_historico_saving.dropna(subset=['data'])
                df_historico_saving['data'] = pd.to_datetime(df_historico_saving['data'])
                df_historico_saving = df_historico_saving[df_historico_saving['data'].dt.to_period('M') != periodo_atual]

        # Concatena o histórico limpo com o novo resultado
        df_historico_final = pd.concat([df_historico_saving, df_resultado_mes_clean], ignore_index=True)
        
        # Ordena e limpa o histórico final
        if not df_historico_final.empty and 'data' in df_historico_final.columns:
            df_historico_final['data'] = pd.to_datetime(df_historico_final['data'], errors='coerce')
            df_historico_final.dropna(subset=['data'], inplace=True)
            df_historico_final = df_historico_final.sort_values(by='data', ascending=True)

        # *** AS LINHAS DE DIVISÃO FORAM REMOVIDAS DAQUI ***
        # A formatação de percentual será feita pela função _formatar_planilha_pos_salvamento

        dados_existentes[nome_aba_mes] = df_resultado_mes_clean
        dados_existentes['historico'] = df_historico_final
        dados_existentes['indicadores'] = df_historico_indicadores

        with pd.ExcelWriter(caminho_arquivo, engine='openpyxl', datetime_format='YYYY-MM-DD') as writer:
            for sheet_name, df_sheet in dados_existentes.items():
                df_sheet.to_excel(writer, sheet_name=sheet_name, index=False)
        
        # A formatação visual será aplicada aqui, sem alterar os dados subjacentes novamente
        abas_a_formatar = list(dados_existentes.keys())
        _formatar_planilha_pos_salvamento(caminho_arquivo, abas_a_formatar)
        
    except Exception as e:
        raise IOError(f"Erro ao salvar o relatório completo: {e}")

# def salvar_relatorio_excel_completo(
#     caminho_arquivo: Path, 
#     df_resultado_mes: pd.DataFrame, 
#     nome_aba_mes: str,
#     df_historico_indicadores: pd.DataFrame
# ):
#     """
#     Salva o relatório em duas fases: primeiro os dados, depois a formatação.
#     """
#     try:
#         dados_existentes = {}
#         if caminho_arquivo.exists():
#             with pd.ExcelFile(caminho_arquivo) as xls:
#                 for sheet_name in xls.sheet_names:
#                     dados_existentes[sheet_name] = pd.read_excel(xls, sheet_name=sheet_name)
        
#         df_historico_saving = dados_existentes.get('historico', pd.DataFrame())
        
#         cols_to_format = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']

#         if not df_historico_saving.empty:
#             # --- INÍCIO DA CORREÇÃO DEFINITIVA ---
#             # Limpa manualmente as colunas que podem ter sido lidas como texto formatado (ex: "R$ 1.234,56")
#             cols_currency_to_clean = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving']
#             for col in cols_currency_to_clean:
#                 if col in df_historico_saving.columns:
#                     # Converte para string, remove R$, espaços, pontos (milhar) e substitui vírgula (decimal) por ponto
#                     df_historico_saving[col] = df_historico_saving[col].astype(str).str.replace('R$', '', regex=False).str.strip().str.replace('.', '', regex=False).str.replace(',', '.', regex=False)

#             # Agora, converte todas as colunas formatáveis para numérico. A conversão funcionará.
#             for col in cols_to_format:
#                 if col in df_historico_saving.columns:
#                     df_historico_saving[col] = pd.to_numeric(df_historico_saving[col], errors='coerce')
#             # --- FIM DA CORREÇÃO DEFINITIVA ---

#         df_resultado_mes_fmt = df_resultado_mes.copy()
#         for col in cols_to_format:
#             if col in df_resultado_mes_fmt.columns:
#                 df_resultado_mes_fmt[col] = pd.to_numeric(df_resultado_mes_fmt[col], errors='coerce')
        
#         if not df_historico_saving.empty:
#             df_historico_saving['data'] = pd.to_datetime(df_historico_saving['data'], errors='coerce')
#         if not df_resultado_mes_fmt.empty:
#             periodo_atual = pd.to_datetime(df_resultado_mes_fmt['data']).iloc[0].to_period('M')
#             if not df_historico_saving.empty:
#                 df_historico_saving = df_historico_saving[pd.to_datetime(df_historico_saving['data']).dt.to_period('M') != periodo_atual]

#         df_historico_final = pd.concat([df_historico_saving, df_resultado_mes_fmt], ignore_index=True)
        
#         if not df_historico_final.empty:
#             df_historico_final['data'] = pd.to_datetime(df_historico_final['data'], errors='coerce')
#             df_historico_final.dropna(subset=['data'], inplace=True)
#             df_historico_final = df_historico_final.sort_values(by='data', ascending=True)

#         if 'saving_perc' in df_historico_final.columns:
#             df_historico_final['saving_perc'] /= 100.0
#         if 'saving_perc' in df_resultado_mes_fmt.columns:
#             df_resultado_mes_fmt['saving_perc'] /= 100.0

#         dados_existentes[nome_aba_mes] = df_resultado_mes_fmt
#         dados_existentes['historico'] = df_historico_final
#         dados_existentes['indicadores'] = df_historico_indicadores

#         with pd.ExcelWriter(caminho_arquivo, engine='openpyxl', datetime_format='YYYY-MM-DD') as writer:
#             for sheet_name, df_sheet in dados_existentes.items():
#                 df_sheet.to_excel(writer, sheet_name=sheet_name, index=False)
        
#         abas_a_formatar = list(dados_existentes.keys())
#         _formatar_planilha_pos_salvamento(caminho_arquivo, abas_a_formatar)
        
#     except Exception as e:
#         raise IOError(f"Erro ao salvar o relatório completo: {e}")