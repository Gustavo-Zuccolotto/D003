import streamlit as st
from Funções.processamento_de_dados import processar_itens, processar_loucas
from Funções.manipulação_de_arquivos import carregar_dados, carregar_codigos_ref
from Funções.formatação import formatar_dataframe
from Componentes.cabeçalho import exibir_header
from Componentes.botões import exibir_botao_voltar
from Componentes.kpi import exibir_kpis
from Estilo.customizar_estilos import carregar_estilos


# Configuração inicial
st.set_page_config(page_title="Saving Docol Consolidado", page_icon="🛁", layout="wide")
carregar_estilos()  # Carrega os estilos CSS
# Exibir cabeçalho
exibir_header()

# Exibir botão de voltar
exibir_botao_voltar()

# Lógica principal da aplicação
if 'modo' not in st.session_state:
    st.session_state.modo = "padrão"
    

# Tela de seleção inicial
if st.session_state.modo == "padrão":
    st.markdown("<h1 style='text-align: center; margin-bottom: 40px;'>Selecione o tipo de Saving</h1>", unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🚰 Saving de Itens", key="itens_button"):
            st.session_state.modo = 'itens'
            st.rerun()
            
    with col2:
        if st.button("🚽 Saving de Louças", key="loucas_button"):
            st.session_state.modo = 'loucas'
            st.rerun()

    # Espaçamento entre os botões
    st.markdown("<div style='margin-top: 50px;'></div>", unsafe_allow_html=True)
    
    # Logo centralizada
    st.markdown(f"""
        <div style="display: flex; justify-content: center; margin-top: 80px;">
            <img src="https://docol65anos.com.br/temp/logo-docol.png" style="height: 120px;">
        </div>
    """, unsafe_allow_html=True)
    
    st.stop()

# Configurar interface após seleção
modo = st.session_state.modo
titulo = "🚰 Saving de Itens" if modo == 'itens' else "🚽 Saving de Louças"

# E atualize o header para usar a variável titulo:
st.markdown(f"""
    <style>
        /* Mantenha todos os estilos anteriores */
    </style>
    <div class="header">
        <h1>{titulo}</h1>  <!-- Título dinâmico aqui -->
        <img src="https://docol65anos.com.br/temp/logo-docol.png" alt="Logo da Empresa">
    </div>
""", unsafe_allow_html=True)

# Fluxo principal da aplicação
with st.expander("📁 PASSO 1 - CARREGAR LISTA DE REFERÊNCIA", expanded=True):
    ref_file = st.file_uploader("Arquivo com a coluna 'Itens Ref'", type=["xlsx"])
    codigos_ref = carregar_codigos_ref(ref_file) if ref_file else []

with st.expander("📊 PASSO 2 - CARREGAR RELATÓRIO PARA ANÁLISE", expanded=True):
    main_file = st.file_uploader("Arquivo do relatório principal", type=["xlsx"])

if main_file and codigos_ref:
    dados = carregar_dados(main_file)
    
    if modo == 'itens':
        centros = dados['Centro'].unique().astype(str)
        centros_sel = st.multiselect("Selecione os centros:", centros, default=centros)
    else:
        centros = dados['Centro'].unique().astype(str)
        centros_sel = st.multiselect("Selecione os centros:", centros, default=centros)

    if not dados.empty:
        try:
            if modo == 'itens':
                resultado = processar_itens(dados, codigos_ref, centros_sel)
            else:
                resultado = processar_loucas(dados, codigos_ref, centros_sel)

            if not resultado.empty:
                # Cálculo dos totais
                total_valor = resultado['Valor Total Líquido'].sum()
                total_quantidade = resultado['Quantidade'].sum()
                preco_medio_global = total_valor / total_quantidade if total_quantidade > 0 else 0

                # Exibir KPIs
                exibir_kpis(total_valor, total_quantidade, preco_medio_global)

                # Tabela consolidada
                st.write("### Resultados Consolidados por Material")
                resultado_formatado = formatar_dataframe(resultado)
                st.dataframe(resultado_formatado, height=500, use_container_width=True)

                # Botão de download
                st.download_button(
                    label="📥 Baixar Relatório Processado",
                    data=resultado.to_csv(index=False, sep=';', decimal=',', encoding='utf-8-sig').encode('utf-8-sig'),
                    file_name="relatorio_processado.csv",
                    mime="text/csv",
                    use_container_width=True,
                    key="download_button"
                )

            else:
                st.warning("Nenhum item encontrado com os critérios informados!")
                
        except Exception as e:
            st.error(f"Erro no processamento: {str(e)}")