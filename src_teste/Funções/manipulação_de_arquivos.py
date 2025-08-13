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

def carregar_arquivo_compras(ano_anterior):
    """Carrega o arquivo de compras de um ano específico."""
    compras_folder_path = Path("./Compras") # Usar caminho relativo é melhor
    ref_file = compras_folder_path / f"Compras_{ano_anterior}.xlsx"
    if not ref_file.exists():
        st.error(f"Arquivo de compras do ano anterior não encontrado: {ref_file}.")
        return pd.DataFrame() # Retorna um DataFrame vazio em caso de erro
    
    # Adicionar um try-except é uma boa prática
    try:
        return pd.read_excel(ref_file)
    except Exception as e:
        st.error(f"Erro ao ler o arquivo {ref_file}: {e}")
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
        
        referencia = pd.read_excel(file_path, dtype=str)
        # Normaliza nomes das colunas
        referencia.columns = referencia.columns.str.strip().str.lower().str.replace('[^a-z0-9_]', '', regex=True)
        
        # Encontra a coluna de referência (e.g., 'itensref')
        col_ref = next((col for col in referencia.columns if 'codigo' in col), None)
        if not col_ref:
            st.error("Coluna 'Código' não encontrada no arquivo de referência!")
            st.write("Colunas disponíveis:", referencia.columns.tolist())
            return []
        
        # Limpa e converte os códigos para int
        codigos = (
            referencia[col_ref]
            .astype(str)
            .str.strip()
            .str.replace(r'\D+', '', regex=True) # Remove caracteres não-dígitos
            .str.lstrip('0') # Remove zeros à esquerda
        )
        codigos = codigos[(codigos != '') & (codigos != 'nan')] # Remove vazios e NaNs
        codigos_validos = codigos[codigos.str.isdigit()].astype(int).unique()
        st.success(f"✅ {len(codigos_validos)} códigos válidos carregados do arquivo de referência: {Path(file_path).name}")
        # Amostra de códigos removida daqui
        return codigos_validos.tolist(), referencia
    except Exception as e:
        st.error(f"Erro ao processar códigos de referência: {str(e)}")
        return []

def carregar_inputs_manuais(ano: int):
    """
    Carrega os inputs manuais de uma pasta específica baseada no ano.
    Retorna os DataFrames para inputs fixos, inputs de itens e a taxa de inflação.
    Ajustado para a estrutura das planilhas fornecidas (`Inputs_Manuais_{ano}.xlsx`).
    """
    base_path = Path("C:/NEO/D003/src_teste/Inputs_Manuais")
    file_name = f"Inputs_Manuais_{ano}.xlsx" 
    file_path = base_path / file_name

    if not file_path.exists():
        st.error(f"Arquivo de inputs manuais não encontrado: {file_path}")
        return pd.DataFrame(), pd.DataFrame(), 0.0

    try:
        xls = pd.ExcelFile(file_path)
        inputs_fixos = None
        # Carregar Inputs Itens da aba "Itens"
        if "Itens" in xls.sheet_names:
            inputs_itens = pd.read_excel(xls, sheet_name="Itens")
            inputs_itens.columns = inputs_itens.columns.str.strip()
            inputs_itens['codigo'] = inputs_itens['codigo'].astype(str)
        else:
            st.warning(f"Aba 'Itens' não encontrada em {file_name}. Retornando DataFrame vazio para inputs de itens.")
            inputs_itens = pd.DataFrame()

        if "Fixos" in xls.sheet_names:
            inputs_fixos = pd.read_excel(xls, sheet_name='Fixos')

        st.success(f"✅ Inputs manuais carregados com sucesso de: {file_name}")
        return inputs_fixos, inputs_itens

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