import pandas as pd
import streamlit as st
from pathlib import Path

@st.cache_data
def carregar_dados(arquivo):
    """Carrega dados de um arquivo Excel carregado pelo usuário."""
    if arquivo is None: return pd.DataFrame()
    try:
        dados = pd.read_excel(arquivo, dtype={'Material': str}, keep_default_na=False)
        for col in ['Material', 'Centro', 'Valor líquido', 'Quantidade']:
            if col not in dados.columns:
                raise ValueError(f"Coluna obrigatória não encontrada no arquivo principal: '{col}'")
        return dados
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo principal: {str(e)}")

@st.cache_data
def carregar_inputs_manuais(ano: int):
    """Carrega os inputs manuais de uma pasta específica baseada no ano."""
    base_path = Path("./Inputs_Manuais")
    file_path = base_path / f"Inputs_Manuais_{ano}.xlsx"

    if not file_path.exists():
        raise FileNotFoundError(f"Arquivo de inputs manuais não encontrado: {file_path}")
    try:
        xls = pd.ExcelFile(file_path)
        if "Itens" not in xls.sheet_names: raise ValueError(f"Aba 'Itens' não encontrada em {file_path.name}.")
        inputs_itens = pd.read_excel(xls, sheet_name="Itens")
        inputs_itens.columns = inputs_itens.columns.str.strip()
        inputs_itens['codigo'] = inputs_itens['codigo'].astype(str)
        if "Fixos" not in xls.sheet_names: raise ValueError(f"Aba 'Fixos' não encontrada em {file_path.name}.")
        inputs_fixos = pd.read_excel(xls, sheet_name='Fixos')
        return inputs_fixos, inputs_itens
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de inputs manuais '{file_path.name}': {str(e)}")

@st.cache_data
def carregar_referencia_itens(ref_file_path: Path):
    """Carrega e prepara o arquivo de referência para Itens."""
    if not ref_file_path or not ref_file_path.exists():
        raise FileNotFoundError(f"Arquivo de referência de Itens não encontrado: {ref_file_path}")
    try:
        referencia = pd.read_excel(ref_file_path, dtype=str)
        referencia.columns = referencia.columns.str.strip().str.lower().str.replace('[^a-z0-9_]', '', regex=True)
        if 'codigo' not in referencia.columns:
            raise ValueError("Coluna 'codigo' não encontrada no arquivo de referência de Itens.")
        return referencia
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de referência de Itens: {str(e)}")

@st.cache_data
def carregar_dados_compras_ano_anterior(ano_anterior: int):
    """Carrega e prepara o arquivo de compras do ano anterior."""
    base_path = Path("./Compras")
    file_path = base_path / f"Compras_{ano_anterior}.xlsx"

    if not file_path.exists():
        raise FileNotFoundError(f"Arquivo de compras do ano anterior não encontrado: {file_path}")
    try:
        xls = pd.ExcelFile(file_path)
        if not xls.sheet_names:
            raise ValueError(f"Nenhuma aba encontrada no arquivo '{file_path.name}'.")
        dados_compras = pd.read_excel(file_path, sheet_name=xls.sheet_names[0])
        if 'Código' not in dados_compras.columns or 'Preço Médio' not in dados_compras.columns:
            raise ValueError(f"Colunas 'Código' ou 'Preço Médio' não encontradas em '{file_path.name}'.")
        dados_compras = dados_compras[['Código', 'Preço Médio']].copy().dropna().drop_duplicates(subset=['Código'])
        dados_compras = dados_compras.rename(columns={'Preço Médio': 'preco_anterior'})
        return dados_compras
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de compras '{file_path.name}': {str(e)}")