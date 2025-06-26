# import pandas as pd
# import streamlit as st

# def carregar_dados(arquivo):
#     try:
#         if arquivo is None:
#             return pd.DataFrame()
#         dados = pd.read_excel(arquivo, dtype={'Material': str}, keep_default_na=False)
#         for col in ['Material', 'Centro']:
#             if col not in dados.columns:
#                 st.error(f"Coluna obrigatória não encontrada: {col}")
#                 return pd.DataFrame()
#         return dados
#     except Exception as e:
#         st.error(f"Erro ao carregar arquivo: {str(e)}")
#         return pd.DataFrame()

# def carregar_codigos_ref(arquivo):
#     try:
#         if arquivo is None:
#             return []
#         df = pd.read_excel(arquivo, dtype=str)
#         df.columns = df.columns.str.strip().str.lower().str.replace('[^a-z0-9_]', '', regex=True)
#         col_ref = next((col for col in df.columns if 'itensref' in col), None)
#         if not col_ref:
#             st.error("Coluna 'Itens Ref' não encontrada!")
#             st.write("Colunas disponíveis:", df.columns.tolist())
#             return []
#         codigos = (
#             df[col_ref]
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)
#             .str.lstrip('0')
#         )
#         codigos = codigos[(codigos != '') & (codigos != 'nan')]
#         codigos_validos = codigos[codigos.str.isdigit()].astype(int).unique()
#         st.success(f"✅ {len(codigos_validos)} códigos válidos carregados!")
#         st.write("Amostra de códigos:", codigos_validos[:10])
#         return codigos_validos.tolist()
#     except Exception as e:
#         st.error(f"Erro ao processar códigos: {str(e)}")
#         return []

import pandas as pd
import streamlit as st
from pathlib import Path

def carregar_dados(arquivo):
    """
    Carrega dados de um arquivo Excel, validando a presença de colunas obrigatórias.
    Retorna um DataFrame do pandas ou um DataFrame vazio em caso de erro.
    """
    try:
        if arquivo is None:
            return pd.DataFrame()
        dados = pd.read_excel(arquivo, dtype={'Material': str}, keep_default_na=False)
        for col in ['Material', 'Centro']:
            if col not in dados.columns:
                st.error(f"Coluna obrigatória não encontrada: {col}")
                return pd.DataFrame()
        return dados
    except Exception as e:
        st.error(f"Erro ao carregar arquivo: {str(e)}")
        return pd.DataFrame()

def carregar_codigos_ref(file_path):
    """
    Carrega códigos de referência de um arquivo Excel, limpando e validando-os.
    A coluna esperada para os códigos de referência é identificada por 'itensref' no nome.
    """
    try:
        if not file_path or not Path(file_path).exists():
            st.error(f"Arquivo de referência não encontrado: {file_path}")
            return []
        
        df = pd.read_excel(file_path, dtype=str)
        # Normaliza nomes das colunas
        df.columns = df.columns.str.strip().str.lower().str.replace('[^a-z0-9_]', '', regex=True)
        
        # Encontra a coluna de referência (e.g., 'itensref')
        col_ref = next((col for col in df.columns if 'itensref' in col), None)
        if not col_ref:
            st.error("Coluna 'Itens Ref' não encontrada no arquivo de referência!")
            st.write("Colunas disponíveis:", df.columns.tolist())
            return []
        
        # Limpa e converte os códigos para int
        codigos = (
            df[col_ref]
            .astype(str)
            .str.strip()
            .str.replace(r'\D+', '', regex=True) # Remove caracteres não-dígitos
            .str.lstrip('0') # Remove zeros à esquerda
        )
        codigos = codigos[(codigos != '') & (codigos != 'nan')] # Remove vazios e NaNs
        codigos_validos = codigos[codigos.str.isdigit()].astype(int).unique()
        
        st.success(f"✅ {len(codigos_validos)} códigos válidos carregados do arquivo de referência: {Path(file_path).name}")
        # Amostra de códigos removida daqui
        return codigos_validos.tolist()
    except Exception as e:
        st.error(f"Erro ao processar códigos de referência: {str(e)}")
        return []

def carregar_inputs_manuais(ano: int):
    """
    Carrega os inputs manuais de uma pasta específica baseada no ano.
    Retorna os DataFrames para inputs fixos, inputs de itens e a taxa de inflação.
    Ajustado para a estrutura das planilhas fornecidas (`Inputs_Manuais_{ano}.xlsx`).
    """
    base_path = Path("C:/NEO/D003/src_teste/Inputs_Manuais") # Ajuste este caminho conforme necessário
    file_name = f"Inputs_Manuais_{ano}.xlsx" # Assume que o nome do arquivo segue este padrão
    file_path = base_path / file_name

    if not file_path.exists():
        st.error(f"Arquivo de inputs manuais não encontrado: {file_path}")
        return pd.DataFrame(), pd.DataFrame(), 0.0

    try:
        xls = pd.ExcelFile(file_path)
        
        # Carregar Inputs Itens da aba "Itens"
        if "Itens" in xls.sheet_names:
            inputs_itens = pd.read_excel(xls, sheet_name="Itens")
            inputs_itens.columns = inputs_itens.columns.str.strip()
            inputs_itens['Código'] = inputs_itens['Código'].astype(str)
        else:
            st.warning(f"Aba 'Itens' não encontrada em {file_name}. Retornando DataFrame vazio para inputs de itens.")
            inputs_itens = pd.DataFrame()

        # Carregar Taxa Financeira (Inflation) da aba "% Taxa Financeira"
        inflacao = 0.0
        if "% Taxa Financeira" in xls.sheet_names:
            df_taxa = pd.read_excel(xls, sheet_name="% Taxa Financeira", header=None)
            # A inflação está na célula C2, que corresponde a iloc[1, 2] (linha 2, coluna 3, base 0)
            inflacao = df_taxa.iloc[1, 2]
            if pd.isna(inflacao):
                st.warning("Valor de inflação não encontrado na célula C2 da aba '% Taxa Financeira'. Usando 0.0.")
                inflacao = 0.0
            if inflacao > 1: # Assumindo que pode ser inserido como 5 para 5%
                inflacao = inflacao / 100
        else:
            st.warning(f"Aba '% Taxa Financeira' não encontrada em {file_name}. Usando inflação de 0.0.")
            inflacao = 0.0

        # Inputs Fixos: Esta seção foi adicionada com valores de exemplo, pois uma aba "Inputs Fixos"
        # não foi observada nas planilhas de exemplo fornecidas.
        # VOCÊ DEVE AJUSTAR ISSO PARA A FORMA REAL COMO SEUS INPUTS FIXOS SÃO FORNECIDOS
        # (e.g., de uma aba específica, se existirem).
        inputs_fixos_data = {
            'Nome do Parâmetro': ['% Frete de Aquisição', '% Perda de Fusão', 'Prêmio', 'Prêmio Metal'],
            'Valor': [0.05, 0.03, 10.0, 5.0] # Valores de exemplo, ajuste conforme necessário
        }
        inputs_fixos = pd.DataFrame(inputs_fixos_data)
        st.warning("Aba 'Inputs Fixos' não foi fornecida nas planilhas de exemplo. Usando valores de exemplo para inputs fixos. POR FAVOR, VERIFIQUE E AJUSTE ESSES VALORES NO CÓDIGO OU FORNEÇA A PLANILHA CORRETA.")

        st.success(f"✅ Inputs manuais carregados com sucesso de: {file_name}")
        return inputs_fixos, inputs_itens, float(inflacao)

    except FileNotFoundError:
        st.error(f"Erro: O arquivo de inputs manuais '{file_path.name}' não foi encontrado na pasta '{base_path}'.")
        return pd.DataFrame(), pd.DataFrame(), 0.0
    except Exception as e:
        st.error(f"Erro ao carregar inputs manuais do arquivo '{file_path.name}': {str(e)}")
        return pd.DataFrame(), pd.DataFrame(), 0.0

def carregar_referencia_por_modo(modo: str):
    """
    Determina e retorna o caminho completo para o arquivo de referência
    baseado no modo (itens/louças). O nome do arquivo NÃO inclui o ano,
    pois o arquivo de referência é único para todos os anos.
    """
    base_path = Path("C:/NEO/D003/src_teste/Referencias") # Ajuste este caminho conforme necessário
    if modo == 'itens':
        file_name = f"Ref_Itens.xlsx"
    elif modo == 'louças':
        file_name = f"Ref_Loucas.xlsx"
    else:
        st.error("Modo de saving desconhecido para carregar arquivo de referência.")
        return None
    
    file_path = base_path / file_name
    
    if not file_path.exists():
        st.error(f"Arquivo de referência para '{modo}' não encontrado: {file_path}")
        return None
    
    return file_path