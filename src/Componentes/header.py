# In a file like Componentes/header.py or at the top of app_teste.py
import streamlit as st

LOGO_DOCOL = "assets/logo_docol.png"
LOGO_NEO = "assets/logo_neo.png"

def exibir_header_customizado():
    """Cria um header customizado com logos usando colunas e markdown."""
    col1, col2 = st.columns([8, 2]) # Divide a tela em uma coluna grande e uma pequena

    with col1:
        st.image(LOGO_DOCOL, caption="Logo Docol", width=120)
        st.image(LOGO_NEO, caption="Logo Neo", width=120)
    
    # A coluna da direita (col2) fica vazia, empurrando as logos para a esquerda.
    # Você poderia adicionar outros elementos aqui se quisesse.