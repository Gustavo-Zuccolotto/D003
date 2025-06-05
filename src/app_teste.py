import streamlit as st
import gspread 
import pandas as pd
from datetime import datetime

st.set_page_config(page_title="Saving Docol Consolidado", page_icon="🛁", layout="wide")

from Funções.processamento_de_dados import processar_itens, processar_loucas
from Funções.manipulação_de_arquivos import carregar_dados, carregar_codigos_ref
from Funções.formatação import formatar_dataframe
from Componentes.cabeçalho import exibir_header
from Componentes.botões import exibir_botao_voltar, botao_salvar_sheets, botao_download, criar_botao_padrao
from Componentes.kpi import exibir_kpis
from Estilo.customizar_estilos import carregar_estilos
from Funções.integração_sheets import autenticar_google_sheets, salvar_dados_sheets

# Autenticação e configuração inicial
client, planilha = autenticar_google_sheets()
carregar_estilos()
exibir_header()
exibir_botao_voltar()

# Lógica principal da aplicação
if 'modo' not in st.session_state:
    st.session_state.modo = "padrão"
    st.session_state.resultado = pd.DataFrame()

# Tela de seleção inicial
if st.session_state.modo == "padrão":
    st.markdown("<h1 style='text-align: center; margin-bottom: 40px;'>Selecione o tipo de Saving</h1>", unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    with col1:
        if criar_botao_padrao("Saving de Itens", "🚰", "itens_button"):
            st.session_state.modo = 'itens'
            st.rerun()
            
    with col2:
        if criar_botao_padrao("Saving de Louças", "🚽", "loucas_button"):
            st.session_state.modo = 'louças'
            st.rerun()

    # Logo centralizada
    st.markdown("""
        <div style="display: flex; justify-content: center; margin-top: 80px;">
            <img src="https://docol65anos.com.br/temp/logo-docol.png" style="height: 120px;">
        </div>
    """, unsafe_allow_html=True)
    
    st.stop()

# Configurar interface após seleção
modo = st.session_state.modo
titulo = "🚰 Saving de Itens" if modo == 'itens' else "🚽 Saving de Louças"

# Header dinâmico
st.markdown(f"""
    <div class="header">
        <h1>{titulo}</h1>
        <img src="https://docol65anos.com.br/temp/logo-docol.png" alt="Logo Docol">
    </div>
""", unsafe_allow_html=True)

# Fluxo principal de processamento
with st.expander("📁 PASSO 1 - CARREGAR LISTA DE REFERÊNCIA", expanded=True):
    ref_file = st.file_uploader("Arquivo com a coluna de referência", type=["xlsx"])
    codigos_ref = carregar_codigos_ref(ref_file) if ref_file else []

with st.expander("📊 PASSO 2 - CARREGAR RELATÓRIO PARA ANÁLISE", expanded=True):
    main_file = st.file_uploader("Arquivo do relatório principal", type=["xlsx"])

if main_file and codigos_ref:
    dados = carregar_dados(main_file)
    
    if not dados.empty:
        centros = dados['Centro'].unique().astype(str)
        centros_sel = st.multiselect(
            "Selecione os centros:", 
            centros, 
            default=centros,
            key=f"centros_{modo}"
        )

        try:
            # Processamento dos dados
            # Na parte do processamento:
            if modo == 'itens':
                resultado = processar_itens(dados, codigos_ref, centros_sel)
            else:
    # Passa o ref_file apenas para louças
                resultado = processar_loucas(dados, codigos_ref, centros_sel, ref_file)

            st.session_state.resultado = resultado  # Armazena para possível reuso

            if not resultado.empty:
                # Cálculo dos KPIs
                total_valor = resultado['Valor Total Líquido'].sum()
                total_quantidade = resultado['Quantidade'].sum()
                preco_medio_global = total_valor / total_quantidade if total_quantidade > 0 else 0

                # Exibição dos resultados
                exibir_kpis(total_valor, total_quantidade, preco_medio_global)

                st.write("### Resultados Consolidados por Material")
                resultado_formatado = formatar_dataframe(resultado)
                st.dataframe(
                    resultado_formatado,
                    height=500,
                    use_container_width=True,
                    hide_index=True
                )

                # Botões de ação
                col1, col2 = st.columns(2)
                with col1:
                    st.download_button(
                        label="📥 Baixar Relatório Processado",
                        data=st.session_state.resultado.to_csv(
                            index=False, 
                            sep=';', 
                            decimal=',', 
                            encoding='utf-8-sig'
                        ).encode('utf-8-sig'),
                        file_name=f"relatorio_{modo}_processado.csv",
                        mime="text/csv",
                        use_container_width=True,
                        key="download_button"
                    )
                
                with col2:
                    if botao_salvar_sheets():
                        try:
                            if 'Data' not in resultado.columns:
                                if 'Dt Lanct' in dados.columns:
                                    resultado['Data'] = pd.to_datetime(
                                        dados['Dt Lanct'],
                                        dayfirst=True
                                    ).dt.strftime('%d/%m/%Y')
                                else:
                                    resultado['Data'] = datetime.now().strftime('%d/%m/%Y')
                            
                            # Salva no Google Sheets
                            salvar_dados_sheets(planilha, modo, resultado)
                            st.success(f"Dados salvos na aba '{modo}' do Google Sheets!")
                        except Exception as e:
                            st.error(f"Erro ao salvar: {str(e)}")
            else:
                st.warning("Nenhum item encontrado com os critérios informados!")
                
        except Exception as e:
            st.error(f"Erro no processamento: {str(e)}")
