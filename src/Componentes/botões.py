import streamlit as st

def exibir_botao_voltar():
    if 'modo' in st.session_state:
        if st.button("← Voltar ao Menu", key="voltar"):
            st.session_state.clear()
            st.rerun()