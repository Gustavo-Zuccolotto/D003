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

def exibir_botao_voltar(is_home=False):
    """
    Exibe o botão de voltar ao menu principal.
    
    Args:
        is_home (bool): Se True, não exibe o botão (já estamos na tela inicial)
    """
    if is_home:
        return False
        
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
