import streamlit as st
import pandas as pd
from datetime import datetime
from pathlib import Path
import time
import gspread 
from openpyxl import load_workbook

# --- 1. CONFIGURAÇÃO INICIAL E IMPORTS ---

st.set_page_config(page_title="Saving Docol Consolidado", page_icon="🚽", layout="wide")

# Módulos refatorados: apenas as funções principais são importadas.
from Funções.processamento_de_dados import processar_itens_refatorado, processar_loucas_refatorado, obter_indicadores
from Funções.manipulação_de_arquivos import carregar_dados, carregar_inputs_manuais, carregar_referencia_itens, carregar_dados_compras_ano_anterior, carregar_historico_indicadores, salvar_relatorio_excel_completo
from Funções.indicadores_economicos import coletar_e_calcular_variacoes_indicadores, atualizar_historico_indicadores

# Módulos de UI e outros
from Funções.formatação import formatar_dataframe
from Componentes.botões import exibir_botao_voltar, criar_botao_padrao
from Componentes.kpi import exibir_kpis
from Estilo.customizar_estilos import carregar_estilos
from Funções.integração_sheets import autenticar_google_sheets, salvar_dados_sheets, salvar_indicadores_sheets


MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

# --- 2. INICIALIZAÇÃO E TELA DE SELEÇÃO ---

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

# --- 3. TELA PRINCIPAL DA APLICAÇÃO ---

exibir_botao_voltar()
modo = st.session_state.modo
titulo = "🚰 Saving de Itens" if modo == 'itens' else "🚽 Saving de Louças"
st.markdown(f"<h1 class='main-title'>{titulo}</h1>", unsafe_allow_html=True)

# --- INPUTS DO USUÁRIO ---
with st.container(border=True):
    col_data1, col_data2 = st.columns(2)
    with col_data1:
        mes_input_nome = st.selectbox("📆 Selecione o mês", list(MESES_MAP.keys()), index=datetime.now().month - 1)
    with col_data2:
        ano_input = st.number_input("🗓️ Informe o ano", min_value=2020, max_value=2100, value=datetime.now().year)
    main_file = st.file_uploader("📤 Carregue o relatório principal aqui", type=["xlsx", "xls"])

# --- PROCESSAMENTO PRINCIPAL (SÓ OCORRE APÓS CARREGAR ARQUIVO) ---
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
                # --- ETAPA DE CARREGAMENTO DE DADOS ---
                inputs_fixos, inputs_itens = carregar_inputs_manuais(ano_input)
                compras_ano_anterior = carregar_dados_compras_ano_anterior(ano_input - 1)
                df_indicadores = coletar_e_calcular_variacoes_indicadores(mes_input_nome, ano_input)

                # Verifica se os indicadores foram carregados corretamente
                if df_indicadores.empty:
                    raise ValueError("Não foi possível coletar os indicadores econômicos para o período.")
                
                # Armazena os indicadores na session state para uso posterior
                st.session_state.df_indicadores = df_indicadores
                print(f"=== DEBUG: Indicadores armazenados na session state ===")
                print(f"Indicadores shape: {df_indicadores.shape}")
                print(f"Indicadores colunas: {list(df_indicadores.columns)}")
                print(f"Conteúdo dos indicadores:")
                print(df_indicadores)
                print(f"=== FIM DEBUG session state ===")
                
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
                # --- ETAPA DE PROCESSAMENTO ---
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

# --- 4. EXIBIÇÃO DOS RESULTADOS ---
if not st.session_state.resultado.empty:
    resultado_df = st.session_state.resultado

    # 1. APLICA O FILTRO NOVAMENTE SOBRE OS DADOS EM MEMÓRIA
    # Isso garante que a exibição sempre corresponda à seleção atual do filtro
    resultado_filtrado = resultado_df[resultado_df['centro'].isin(centros_sel)]

    st.success("Análise concluída. Confira os resultados abaixo.")

    # 2. CALCULA OS KPIs COM BASE NOS DADOS JÁ FILTRADOS
    if not resultado_filtrado.empty:
        itens_nao_zero = resultado_filtrado[resultado_filtrado['ref_merc'] != 0]['ref_merc'].count()
        total_itens = len(resultado_filtrado)
        total_valor = resultado_filtrado['valor_liquido_total'].sum()
        total_quantidade = resultado_filtrado['quantidade'].sum()
        total_saving = pd.to_numeric(resultado_filtrado['saving'], errors='coerce').sum()
        media_preco = resultado_filtrado['preco_sem_imposto'].mean()
        indice_confiabilidade = (itens_nao_zero / total_itens) * 100 if total_itens > 0 else 0
        exibir_kpis(total_valor, total_quantidade, total_saving, media_preco, indice_confiabilidade)
    else:
        st.warning("Nenhum dado para exibir com os centros selecionados.")

    st.write("### Resultados Consolidados")
    
    # 3. CORRIGE O FORMATO DAS COLUNAS PROBLEMÁTICAS ANTES DE EXIBIR
    # Criamos uma cópia para não alterar os dados originais em memória
    resultado_para_exibir = resultado_filtrado.copy()
    
    # Converte as colunas com números e texto para o tipo string (texto)
    # Isso resolve o erro 'pyarrow.lib.ArrowInvalid'
    if 'saving' in resultado_para_exibir.columns:
        resultado_para_exibir['saving'] = resultado_para_exibir['saving'].astype(str)
    if 'saving_perc' in resultado_para_exibir.columns:
        resultado_para_exibir['saving_perc'] = resultado_para_exibir['saving_perc'].astype(str)
        
    st.dataframe(resultado_para_exibir, use_container_width=True, hide_index=True)

    st.write("---") 

    if st.button("🔍 Testar Indicadores", help="Testa se os indicadores estão sendo coletados corretamente"):
        try:
            df_test = coletar_e_calcular_variacoes_indicadores(mes_input_nome, ano_input)
            if not df_test.empty:
                st.success(f"✅ Indicadores coletados com sucesso! Shape: {df_test.shape}")
                st.write("Conteúdo dos indicadores:")
                st.dataframe(df_test)
            else:
                st.error("❌ Falha ao coletar indicadores")
        except Exception as e:
            st.error(f"❌ Erro ao testar indicadores: {e}")
    
    col1, col2 = st.columns(2)
    
    placeholder_mensagens = st.empty()

    with col1:
        if criar_botao_padrao("Salvar Local", "📄", "local_button"):
            try:
                with st.spinner("Preparando e salvando relatório completo..."):
                    # 1. Define os nomes do arquivo e da aba do mês
                    nome_aba_mes = mes_input_nome.lower()
                    nome_arquivo_saving = f"Saving_{modo.replace('ç', 'c')}_{ano_input}.xlsx"
                    caminho_arquivo_saving = Path(nome_arquivo_saving)
                    
                    print(f"=== DEBUG INFO ===")
                    print(f"Arquivo: {nome_arquivo_saving}")
                    print(f"Aba do mês: {nome_aba_mes}")
                    print(f"Modo: {modo}")
                    print(f"Ano: {ano_input}")
                    
                    # 2. Carrega o histórico antigo (como antes)
                    historico_antigo = carregar_historico_indicadores(caminho_arquivo_saving)
                    print(f"Histórico antigo carregado: {len(historico_antigo)} registros")
                    if not historico_antigo.empty:
                        print(f"Colunas do histórico antigo: {list(historico_antigo.columns)}")
                        print(f"Primeiras linhas do histórico antigo:")
                        print(historico_antigo.head())
                    
                    # 3. Pega os indicadores já coletados durante o processamento
                    df_indicadores_atuais = st.session_state.df_indicadores
                    print(f"Indicadores atuais: {len(df_indicadores_atuais)} registros")
                    if not df_indicadores_atuais.empty:
                        print(f"Colunas dos indicadores atuais: {list(df_indicadores_atuais.columns)}")
                        print(f"Conteúdo dos indicadores atuais:")
                        print(df_indicadores_atuais)
                    
                    # 4. Atualiza o histórico com os novos dados (como antes)
                    historico_atualizado = atualizar_historico_indicadores(historico_antigo, df_indicadores_atuais)
                    print(f"Histórico atualizado: {len(historico_atualizado)} registros")
                    if not historico_atualizado.empty:
                        print(f"Colunas do histórico atualizado: {list(historico_atualizado.columns)}")
                        print(f"Primeiras linhas do histórico atualizado:")
                        print(historico_atualizado.head())
                    
                    print(f"Salvando resultado com {len(st.session_state.resultado)} linhas")
                    salvar_relatorio_excel_completo(
                        caminho_arquivo=caminho_arquivo_saving,
                        df_resultado_mes=st.session_state.resultado,
                        nome_aba_mes=nome_aba_mes,
                        df_historico_indicadores=historico_atualizado
                    )
                    print(f"=== SALVAMENTO CONCLUÍDO ===")
                
                # Envia a mensagem de sucesso para o placeholder
                placeholder_mensagens.success(f"Relatório e indicadores salvos com sucesso em '{nome_arquivo_saving}'!")

            except (PermissionError, IOError, ValueError) as e:
                placeholder_mensagens.error(f"Erro ao salvar: {e}")
            except Exception as e:
                placeholder_mensagens.error("Ocorreu um erro inesperado ao salvar.")
                st.exception(e)
    with col2:
        if criar_botao_padrao("Salvar no Sheets", "☁️", "sheets_button"):
            try:
                # Salva os dados de saving
                salvar_dados_sheets(planilha, modo, resultado_df)
                
                # Salva os indicadores econômicos se disponíveis
                df_indicadores_atuais = getattr(st.session_state, 'df_indicadores', None)
                if df_indicadores_atuais is not None and not df_indicadores_atuais.empty:
                    salvar_indicadores_sheets(planilha, df_indicadores_atuais)
                    st.success("Dados e indicadores econômicos enviados para o Google Sheets!")
                else:
                    st.success("Dados enviados para o Google Sheets!")
            except Exception as e:
                st.error(f"Erro ao salvar no Google Sheets: {e}")
else:
    if main_file:
        st.info("Clique no botão 'Processar Saving' para iniciar a análise.")