# import streamlit as st
# import pandas as pd

# def exibir_botao_voltar():
#     if 'modo' in st.session_state:
#         if st.button("← Voltar ao Menu", key="voltar"):
#             st.session_state.clear()
#             st.rerun()


# st.title("Processador de Planilhas")

# # # Simula um DataFrame processado
# # df_processado = pd.DataFrame({
# #     "Código": [201, 202, 203],
# #     "Descrição": ["Produto X", "Produto Y", "Produto Z"],
# #     "Valor": [3000, 4500, 3200]
# # })

# # st.write("Dados processados:", df_processado)

# # if st.button("Salvar no Google Sheets"):
# #     aba.clear()
# #     aba.update([df_processado.columns.values.tolist()] + df_processado.values.tolist())
# #     st.success(f"Dados salvos na aba {aba_mes_atual} da Google Sheets!")

# import streamlit as st

# def exibir_botao_voltar():
#     if 'modo' in st.session_state:
#         if st.button("← Voltar ao Menu", key="voltar", 
#                     use_container_width=True,
#                     help="Retorna à tela inicial"):
#             st.session_state.clear()
#             st.rerun()

# def exibir_botao_salvar_sheets():
#     return st.button("💾 Salvar no Google Sheets", 
#                     key="salvar_sheets",
#                     use_container_width=True,
#                     help="Salva os dados processados no Google Sheets")

# def criar_botao_acao(label, icone, key):
#     return st.button(f"{icone} {label}", 
#                     key=key,
#                     use_container_width=True,
#                     help=f"Ação: {label}")

import streamlit as st

def criar_botao_padrao(label, icone=None, key=None, ajuda=None):
    """
    Cria um botão padronizado para a aplicação
    """
    texto = f"{icone} {label}" if icone else label
    return st.button(
        texto,
        key=key or label.lower().replace(" ", "_"),
        help=ajuda or f"Clique para {label.lower()}",
        use_container_width=True
    )

def exibir_botao_voltar():
    if 'modo' in st.session_state:
        if st.button("← Voltar ao Menu", key="voltar", 
                    use_container_width=True,
                    help="Retorna à tela inicial"):
            st.session_state.clear()
            st.session_state.modo = "padrão"
            st.rerun()
        return True
    return False

def botao_salvar_sheets():
    return criar_botao_padrao("Salvar no Google Sheets", "💾", "salvar_sheets")

def botao_download():
    return criar_botao_padrao("Baixar Relatório Processado", "📥", "download_relatorio")
