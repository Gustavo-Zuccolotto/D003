import pandas as pd
import streamlit as st

def carregar_dados(arquivo):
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

def carregar_codigos_ref(arquivo):
    try:
        if arquivo is None:
            return []
        df = pd.read_excel(arquivo, dtype=str)
        df.columns = df.columns.str.strip().str.lower().str.replace('[^a-z0-9_]', '', regex=True)
        col_ref = next((col for col in df.columns if 'itensref' in col), None)
        if not col_ref:
            st.error("Coluna 'Itens Ref' não encontrada!")
            st.write("Colunas disponíveis:", df.columns.tolist())
            return []
        codigos = (
            df[col_ref]
            .astype(str)
            .str.strip()
            .str.replace(r'\D+', '', regex=True)
            .str.lstrip('0')
        )
        codigos = codigos[(codigos != '') & (codigos != 'nan')]
        codigos_validos = codigos[codigos.str.isdigit()].astype(int).unique()
        st.success(f"✅ {len(codigos_validos)} códigos válidos carregados!")
        st.write("Amostra de códigos:", codigos_validos[:10])
        return codigos_validos.tolist()
    except Exception as e:
        st.error(f"Erro ao processar códigos: {str(e)}")
        return []