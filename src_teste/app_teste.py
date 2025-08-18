import streamlit as st
import pandas as pd
from datetime import datetime
from pathlib import Path
import time
import gspread 
from openpyxl import load_workbook

st.set_page_config(page_title="Saving Docol Consolidado", page_icon="🚽", layout="wide")

from Funções.processamento_de_dados import processar_itens_refatorado, processar_loucas_refatorado, obter_indicadores
from Funções.manipulação_de_arquivos import carregar_dados, carregar_inputs_manuais, carregar_referencia_itens,carregar_dados_compras_ano_anterior
from Funções.indicadores_economicos import coletar_e_calcular_variacoes_indicadores

from Funções.formatação import formatar_dataframe
from Componentes.botões import exibir_botao_voltar, criar_botao_padrao
from Componentes.kpi import exibir_kpis
from Estilo.customizar_estilos import carregar_estilos
from Funções.integração_sheets import autenticar_google_sheets, salvar_dados_sheets

def salvar_excel_local(resultado, modo, ano, mes):
    nome_arquivo = f"Saving_{modo.replace('ç', 'c')}_{ano}.xlsx"
    aba_nome = mes.lower()
    caminho_arquivo = Path(nome_arquivo)
    try:
        mode = 'a' if caminho_arquivo.exists() else 'w'
        with pd.ExcelWriter(caminho_arquivo, engine='openpyxl', mode=mode, if_sheet_exists='replace' if mode == 'a' else None) as writer:
            resultado.to_excel(writer, sheet_name=aba_nome, index=False)
        st.success(f"Dados salvos com sucesso na aba '{aba_nome}' do arquivo '{nome_arquivo}'!")
    except PermissionError:
        st.error("Permissão negada. Verifique se o arquivo Excel não está aberto e tente novamente.")
    except Exception as e:
        st.error(f"Erro ao salvar localmente: {e}")


MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

if 'modo' not in st.session_state:
    st.session_state.modo = "padrão"
if 'resultado' not in st.session_state:
    st.session_state.resultado = pd.DataFrame()

carregar_estilos()
client, planilha = autenticar_google_sheets()

if st.session_state.modo == "padrão":
    exibir_botao_voltar(is_home=True)
    st.markdown("<h1 style='text-align: center;'>Selecione o tipo de Saving</h1>", unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    with col1:
        if criar_botao_padrao("Saving de Itens", "🚰", "itens_button"):
            st.session_state.modo = 'itens'
            st.rerun()
    with col2:
        if criar_botao_padrao("Saving de Louças", "🚽", "loucas_button"):
            st.session_state.modo = 'louças'
            st.rerun()
    st.stop()

exibir_botao_voltar()
modo = st.session_state.modo
titulo = "🚰 Saving de Itens" if modo == 'itens' else "🚽 Saving de Louças"
st.markdown(f"<h1 class='main-title'>{titulo}</h1>", unsafe_allow_html=True)

with st.container(border=True):
    col_data1, col_data2 = st.columns(2)
    with col_data1:
        mes_input_nome = st.selectbox("📆 Selecione o mês", list(MESES_MAP.keys()), index=datetime.now().month - 1)
    with col_data2:
        ano_input = st.number_input("🗓️ Informe o ano", min_value=2020, max_value=2100, value=datetime.now().year)
    main_file = st.file_uploader("📤 Carregue o relatório principal aqui", type=["xlsx", "xls"])

if main_file:
    try:
        dados_principais = carregar_dados(main_file)
    except (ValueError, IOError) as e:
        st.error(f"❌ Erro ao carregar o arquivo principal: {e}")
        st.stop()

    centros = dados_principais['Centro'].unique().astype(str)
    centros_sel = st.multiselect("Selecione os centros:", centros, default=centros)

    if st.button("▶️ Processar Saving", type="primary", use_container_width=True):
        dados_filtrados = dados_principais[dados_principais['Centro'].isin(centros_sel)].copy()
        if dados_filtrados.empty:
            st.warning("Nenhum dado encontrado para os centros selecionados.")
            st.stop()

        try:
            with st.spinner("Carregando arquivos de suporte e indicadores..."):
                inputs_fixos, inputs_itens = carregar_inputs_manuais(ano_input)
                compras_ano_anterior = carregar_dados_compras_ano_anterior(ano_input - 1)
                df_indicadores = coletar_e_calcular_variacoes_indicadores(mes_input_nome, ano_input)

                # Verifica se os indicadores foram carregados corretamente
                if df_indicadores.empty:
                    raise ValueError("Não foi possível coletar os indicadores econômicos para o período.")
                
                # Exibe avisos retornados pelas funções de backend
                _, _, msg_aviso = obter_indicadores(df_indicadores)
                if msg_aviso:
                    st.warning(msg_aviso)
                
                referencia_itens = pd.DataFrame()
                if modo == 'itens':
                    ref_path = Path("./Referencias/Ref_Itens.xlsx")
                    referencia_itens = carregar_referencia_itens(ref_path)

            with st.spinner("Calculando o Saving... Este processo é otimizado e usa cache."):
                start_time = time.time()
                if modo == 'itens':
                    resultado = processar_itens_refatorado(
                        df_original=dados_filtrados, 
                        df_indicadores=df_indicadores, 
                        inputs_fixos=inputs_fixos, 
                        referencia=referencia_itens, 
                        inputs_itens=inputs_itens, 
                        compras_itens=compras_ano_anterior,
                        mes_input=mes_input_nome,
                        ano_input=ano_input
                    )
                elif modo == 'louças':
                    resultado = processar_loucas_refatorado(
                        df_original=dados_filtrados, 
                        dados_ref_loucas=compras_ano_anterior,
                        df_indicadores=df_indicadores
                    )
                
                end_time = time.time()
                st.session_state.resultado = resultado
                st.toast(f"Cálculo concluído em {end_time - start_time:.2f} segundos!", icon="⏱️")
        
        except (FileNotFoundError, ValueError, IOError) as e:
            st.error(f"❌ Erro: {e}")
        except Exception as e:
            st.error(f"Ocorreu um erro inesperado durante o processamento.")
            st.exception(e)

if not st.session_state.resultado.empty:
    resultado_df = st.session_state.resultado
    st.success("Análise concluída. Confira os resultados abaixo.")
    
    total_valor = resultado_df['valor_liquido_total'].sum()
    total_quantidade = resultado_df['quantidade'].sum()
    total_saving = resultado_df['preco_sem_imposto'].mean()
    exibir_kpis(total_valor, total_quantidade, total_saving)
    
    st.write("### Resultados Consolidados")
    resultado_formatado = formatar_dataframe(resultado_df)
    st.dataframe(resultado_formatado, use_container_width=True, hide_index=True)
    
    col1, col2 = st.columns(2)
    with col1:
        if criar_botao_padrao("Salvar Local", "📄", "local_button"):
            salvar_excel_local(resultado_df, modo, ano_input, mes_input_nome)
    with col2:
        if criar_botao_padrao("Salvar no Sheets", "☁️", "sheets_button"):
            df_indicadores_atuais = coletar_e_calcular_variacoes_indicadores(mes_input_nome, ano_input)
            salvar_dados_sheets(planilha, modo, resultado_df)
            st.success("Dados enviados para o Google Sheets!")
else:
    if main_file:
        st.info("Clique no botão 'Processar Saving' para iniciar a análise.")