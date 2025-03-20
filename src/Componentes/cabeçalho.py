import streamlit as st

def exibir_header():
    st.markdown(f"""
        <div class="header">
            <h1>Saving Docol Consolidado</h1>
            <img src="https://docol65anos.com.br/temp/logo-docol.png" alt="Logo da Empresa">
        </div>
    """, unsafe_allow_html=True)