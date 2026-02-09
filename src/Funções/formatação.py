import pandas as pd
import locale
import streamlit as st

def formatar_dataframe(df):
    df_formatado = df.copy()
    colunas_numericas = {
        'Valor Total Líquido': '%.2f',
        'Quantidade': '%d',
        'Preço unitário sem imposto': '%.2f'
    }
    for coluna, formato in colunas_numericas.items():
        if coluna in df_formatado.columns:
            try:
                df_formatado[coluna] = pd.to_numeric(df_formatado[coluna], errors='coerce')
                df_formatado[coluna] = df_formatado[coluna].apply(
                    lambda x: locale.format_string(formato, x, grouping=True) if pd.notnull(x) else ''
                )
            except Exception as e:
                st.error(f"Erro ao formatar coluna {coluna}: {str(e)}")
    return df_formatado