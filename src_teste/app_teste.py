import streamlit as st
import pandas as pd
from datetime import datetime
from pathlib import Path
import time
import gspread
from openpyxl import load_workbook

# --- 1. CONFIGURAÇÃO INICIAL E IMPORTS ---
print("--- DEBUG: Script app_teste.py iniciado ---")

st.set_page_config(page_title="Saving Docol Consolidado", page_icon="🚽", layout="wide")
print("--- DEBUG: st.set_page_config executado ---")

# Módulos refatorados: apenas as funções principais são importadas.
from Funções.processamento_de_dados import processar_itens_refatorado, processar_loucas_refatorado, obter_indicadores
from Funções.manipulação_de_arquivos import carregar_dados, carregar_inputs_manuais, carregar_referencia_itens, carregar_dados_compras_ano_anterior, carregar_historico_indicadores, salvar_relatorio_excel_completo
from Funções.indicadores_economicos import coletar_e_calcular_variacoes_indicadores, atualizar_historico_indicadores
from Funções.historico import carregar_historico_saving, ultimo_periodo
from Funções.metricas_historico import (serie_saving_mensal,kpis_consolidados, top10_maiores_saving_perc, 
                                        top10_menores_saving_perc, metricas_centros, calcular_kpis_do_mes, serie_saving_mensal_ano_anterior)
from Funções.pdf import gerar_pdf_dashboard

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
LOGO_DOCOL = "https://docol65anos.com.br/temp/logo-docol.png"
LOGO_NEO = "https://i.postimg.cc/bwbpYm6d/logo-removebg-preview.png"

if 'modo' not in st.session_state:
    st.session_state.modo = "padrão"
if 'resultado' not in st.session_state:
    st.session_state.resultado = pd.DataFrame()

print(f"--- DEBUG: Session state inicializado. Modo atual: {st.session_state.modo} ---")

carregar_estilos()
print("--- DEBUG: carregar_estilos() executado ---")

print("--- DEBUG: Tentando autenticar com Google Sheets... ---")
client, planilha = autenticar_google_sheets()
print("--- DEBUG: Autenticação com Google Sheets CONCLUÍDA. ---")

if st.session_state.modo == "padrão":
    print("--- DEBUG: Entrando no bloco de modo 'padrão' (tela de seleção) ---")
    exibir_botao_voltar(is_home=True)
    # ... O resto do seu arquivo continua a partir daqui ...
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
    st.markdown(f"""
        <div style="display: flex; justify-content: center; align-items: center; gap: 35px; margin-top: 80px;">
            <img src="{LOGO_DOCOL}" style="height: 70px;">
            <img src="{LOGO_NEO}" style="height: 70px;">
        </div>
    """, unsafe_allow_html=True)
    st.stop()

# --- 3. TELA PRINCIPAL DA APLICAÇÃO ---
st.markdown(
    f"""
    <style>
        /* Seleciona o container principal do header */
        div[data-testid="stToolbar"] {{
            /* Adiciona as duas imagens como fundo */
            background-image: url("{LOGO_DOCOL}"), url("{LOGO_NEO}");

            /* Impede que as imagens se repitam */
            background-repeat: no-repeat;

            /* Posiciona as imagens: a primeira a 10px da esquerda, a segunda a 80px da esquerda */
            background-position: left 10px center, left 100px center;

            /* Define o tamanho das imagens de fundo */
            background-size: 80px, 80px; /* Tamanho da LOGO_NEO, Tamanho da LOGO_DOCOL */

            /* CRÍTICO: Adiciona um padding à esquerda para não sobrepor o conteúdo original do header */
            padding-left: 150px !important;
        }}
    </style>
    """,
    unsafe_allow_html=True,
)
modo = st.session_state.modo
titulo = "🚰 Saving de Itens" if modo == 'itens' else "🚽 Saving de Louças"
exibir_botao_voltar()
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
    # Chama a nova função passando os dados já filtrados pelos centros
        kpis_para_tela = calcular_kpis_do_mes(resultado_filtrado)
    
    # Exibe os KPIs calculados
        exibir_kpis(
        total_valor=kpis_para_tela.get('valor_total_consolidado', 0),
        total_quantidade=kpis_para_tela.get('quantidade_total', 0),
        total_saving=kpis_para_tela.get('valor_total_saving', 0),
        media_preco=kpis_para_tela.get('preco_medio_global', 0),
        indice_confiabilidade=kpis_para_tela.get('indice_confiabilidade', 0)
    )
    else:
        st.warning("Nenhum dado para exibir com os centros selecionados.")

    st.write("### Resultados Consolidados")

    # --- INÍCIO DA ALTERAÇÃO DE FORMATAÇÃO ---

    # 1. Define a configuração das colunas para formatação na tela
    column_config = {
        "valor_liquido_total": st.column_config.NumberColumn("Valor Líquido Total", format="R$ %.2f"),
        "preco_sem_imposto": st.column_config.NumberColumn("Preço S/ Imposto", format="R$ %.2f"),
        "preco_anterior": st.column_config.NumberColumn("Preço Anterior", format="R$ %.2f"),
        "ref_merc": st.column_config.NumberColumn("Ref. Mercado", format="R$ %.2f"),
        "saving": st.column_config.NumberColumn("Saving", format="R$ %.2f"),
        "saving_perc": st.column_config.NumberColumn("Saving %", format="%.2f%%"),
    }

    # 2. Prepara uma cópia para exibição, convertendo colunas para numérico
    # O 'coerce' transforma os '-' em Nulo (NaN), que o Streamlit ignora na formatação
    resultado_para_exibir = resultado_filtrado.copy()
    cols_to_format = ['valor_liquido_total', 'preco_sem_imposto', 'preco_anterior', 'ref_merc', 'saving', 'saving_perc']
    for col in cols_to_format:
        if col in resultado_para_exibir.columns:
            resultado_para_exibir[col] = pd.to_numeric(resultado_para_exibir[col], errors='coerce')

    # 3. Exibe o DataFrame com a formatação aplicada
    st.dataframe(resultado_para_exibir, use_container_width=True, hide_index=True, column_config=column_config)

    # --- FIM DA ALTERAÇÃO DE FORMATAÇÃO ---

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

    col1, col2, col3 = st.columns(3)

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
                        month_map = {'jan': 'Jan', 'fev': 'Feb', 'mar': 'Mar', 'abr': 'Apr',
                                     'mai': 'May', 'jun': 'Jun', 'jul': 'Jul', 'ago': 'Aug',
                                     'set': 'Sep', 'out': 'Oct', 'nov': 'Nov', 'dez': 'Dec'}
                        meses_traduzidos = historico_atualizado['Mês'].str.lower().replace(month_map)

                        # 3. Convert the TRANSLATED column to datetime
                        meses_formatados = pd.to_datetime(meses_traduzidos, errors='coerce').dt.strftime('%b/%y')
                        if len(meses_formatados) >= 2:
                            # If we have at least two months, create the title with both
                            mes_atual, mes_anterior = meses_formatados.iloc[-1], meses_formatados.iloc[-2]
                            titulo_indicadores = f"Variação {mes_atual}-{mes_anterior} Indicadores"
                        elif len(meses_formatados) == 1:
                            # If we only have one month, the title just shows that month
                            mes_atual = meses_formatados.iloc[-1]
                            titulo_indicadores = f"Indicadores de {mes_atual}"
                        else:
                            # Fallback if no months are found
                            titulo_indicadores = "Variação Mensal Indicadores"

                        st.session_state.titulo_indicadores = titulo_indicadores

                        # --- PERCENTAGE FORMATTING LOGIC ---
                        cols_indicadores = [col for col in historico_atualizado.columns if col.startswith('Variação') or col.startswith('SMM')]
                        df_variacao_para_pdf = historico_atualizado[cols_indicadores].tail(1).copy()

                        # Format numeric columns as percentage strings
                        for col in df_variacao_para_pdf.columns:
                            if col != 'Mês':
                                df_variacao_para_pdf[col] = pd.to_numeric(df_variacao_para_pdf[col], errors='coerce').apply(
                                    lambda x: f'{x:.3f}%' if pd.notna(x) else '-'
                                )

                        # Armazena no session_state para uso posterior
                        st.session_state.df_variacao = df_variacao_para_pdf
                        print("DataFrame de variação dos indicadores capturado para o PDF.")
                        print(st.session_state.df_variacao)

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

                # Armazena o caminho do arquivo salvo para o dashboard
                st.session_state.arquivo_salvo = caminho_arquivo_saving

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

# --- SEÇÃO: Dashboard Histórico (Independente) ---
if hasattr(st.session_state, 'arquivo_salvo') and st.session_state.arquivo_salvo:
    st.write("---")
    # Use um container para o cabeçalho e o botão
    header_container = st.container()
    with header_container:
        dash_col1, dash_col2 = st.columns([3, 1]) # Coluna do título e do botão
        with dash_col1:
            st.write("### Dashboard Histórico")

        # --- BOTÃO DE PDF FICA AQUI ---
        with dash_col2:
            # Coleta todos os dados necessários para o PDF
            df_hist = carregar_historico_saving(st.session_state.arquivo_salvo)
            if not df_hist.empty:
                df_ano = df_hist[df_hist['data'].dt.year == ano_input]
                periodo_max = ultimo_periodo(df_hist)
                serie = serie_saving_mensal(df_ano)
                # serie_anterior = serie_saving_mensal_ano_anterior(df_hist, periodo_max=periodo_max)
                kpis = kpis_consolidados(df_hist, periodo_max)

                top_maiores_perc = top10_maiores_saving_perc(df_hist, periodo_max)
                top_menores_perc = top10_menores_saving_perc(df_hist, periodo_max)
                metricas_centro = metricas_centros(df_hist, periodo_max)

                # --- TRECHO MODIFICADO: Recuperar dados do session_state ---
                # Usamos .get() com um default para evitar erros caso o botão "Salvar" não tenha sido clicado
                titulo_indicadores = st.session_state.get('titulo_indicadores', 'Variação Mensal Indicadores')

                df_variacao_horizontal = st.session_state.get('df_variacao', pd.DataFrame())

                if periodo_max:
                    report_date_str = periodo_max.strftime('%B de %Y').capitalize() # e.g., "Agosto de 2025"
                else:
                    report_date_str = "" # Fallback if no date is found
                # 2. Transpose it to make it vertical
                if not df_variacao_horizontal.empty:
                    # .T swaps rows and columns
                    df_variacao_vertical = df_variacao_horizontal.T.reset_index()
                    # Rename the new columns
                    df_variacao_vertical.columns = ['Indicador', 'Variação']
                else:
                    # Create an empty frame with correct columns if no data exists
                    df_variacao_vertical = pd.DataFrame(columns=['Indicador', 'Variação'])

                # 3. Pass the NEW vertical DataFrame to the PDF function
                pdf_bytes = gerar_pdf_dashboard(
                    kpis=kpis,
                    serie_grafico=serie,
                    # serie_grafico_anterior = serie_anterior,
                    df_top_maiores=top_maiores_perc,
                    df_top_menores=top_menores_perc,
                    df_variacao=df_variacao_vertical, # Pass the new transposed version!
                    df_metricas_centro=metricas_centro,
                    report_date=report_date_str # New argument
                )
                # --- INÍCIO DA LÓGICA DE SALVAMENTO AUTOMÁTICO ---
                try:
                    # 1. Define o nome da pasta e do arquivo com base nas variáveis de input
                    nome_pasta_destino = f"Saving_{modo.replace('ç', 'c').capitalize()}_{ano_input}"
                    caminho_pasta = Path(nome_pasta_destino)
                    
                    # 2. Cria a pasta, se ela não existir
                    caminho_pasta.mkdir(parents=True, exist_ok=True)
                    
                    # 3. Define o nome do arquivo PDF
                    # (Usando o mesmo padrão do botão de download para consistência)
                    nome_arquivo_pdf = f"Saving_{modo.replace('ç', 'c')}_{mes_input_nome}_{ano_input}.pdf"
                    caminho_completo_pdf = caminho_pasta / nome_arquivo_pdf
                    
                    # 4. Escreve os bytes do PDF no arquivo
                    with open(caminho_completo_pdf, "wb") as f:
                        f.write(pdf_bytes)
                    
                    # 5. (Opcional) Mostra uma mensagem de sucesso para o usuário
                    st.toast(f"Relatório salvo em: {caminho_completo_pdf}", icon="📁")

                except Exception as e:
                    # Mostra um erro se o salvamento falhar, mas não impede o download
                    st.error(f"Falha ao salvar o PDF no servidor: {e}")
                # --- FIM DA LÓGICA DE SALVAMENTO AUTOMÁTICO ---

                # Oferece o botão de download
                st.download_button(
                    label="Baixar PDF",
                    data=pdf_bytes,
                    file_name=f"Relatório_Saving_{modo.replace('ç', 'c')}_{mes_input_nome}_{ano_input}.pdf",
                    mime="application/pdf"
                )

    if df_hist.empty:
        st.info("Nenhum histórico encontrado ainda.")
    else:
        periodo_max = ultimo_periodo(df_hist)

        # TOP ROW: 5 colunas - Gráfico (1-2) + KPIs (3-4) + vazio (5)
        col1, col2, col3, col4, col5 = st.columns(5)

        with col1:
            st.write("**Evolução do Saving Mensal**")
            serie = serie_saving_mensal(df_hist)
            serie_ano_anterior = serie_saving_mensal_ano_anterior(df_hist, periodo_max)
            if not serie.empty:
                st.line_chart(serie)
            else:
                st.info("Sem dados para o gráfico.")

        with col2:
            # Continuação do gráfico (vazio para manter proporção)
            st.write("")

        with col3:
            kpis = kpis_consolidados(df_hist, periodo_max)

            # Formatação dos valores
            import locale
            try:
                locale.setlocale(locale.LC_ALL, 'pt_BR.UTF-8')
            except:
                locale.setlocale(locale.LC_ALL, 'Portuguese_Brazil.1252')

            valor_f = locale.format_string('%.2f', kpis['valor_total_consolidado'], grouping=True)
            qtd_f = locale.format_string('%d', kpis['quantidade_total'], grouping=True)

            st.metric("Valor Total Consolidado", f"R$ {valor_f}")
            st.metric("Quantidade Total", qtd_f)

        with col4:
            saving_f = locale.format_string('%.2f', kpis['valor_total_saving'], grouping=True)
            preco_f = locale.format_string('%.2f', kpis['preco_medio_global'], grouping=True)


            st.metric("Valor Total Saving", f"R$ {saving_f}")
            st.metric("Preço Médio Global", f"R$ {preco_f}")


        with col5:
            conf_f = locale.format_string('%.1f', kpis['indice_confiabilidade'], grouping=True)
            perc_f = locale.format_string('%.2f', kpis['media_saving_perc'], grouping=True)

            st.metric("Índice Confiabilidade", f"{conf_f}%")
            st.metric("Média Saving %", f"{perc_f}%")

        # MIDDLE ROW: 2 colunas - Top highest, Top lowest
        st.write("---")
        col_mid1, col_mid2 = st.columns(2)

        with col_mid1:
            st.write("**Top 10 Maiores Saving %**")
            top_maiores_perc = top10_maiores_saving_perc(df_hist, periodo_max)
            if not top_maiores_perc.empty:
                st.dataframe(top_maiores_perc, use_container_width=True, hide_index=True)
            else:
                st.info("Sem dados de saving percentual.")

        with col_mid2:
            st.write("**Top 10 Menores Saving %**")
            top_menores_perc = top10_menores_saving_perc(df_hist, periodo_max)
            if not top_menores_perc.empty:
                st.dataframe(top_menores_perc, use_container_width=True, hide_index=True)
            else:
                st.info("Sem dados de saving percentual.")

        # BOTTOM ROW: 1 coluna - Métricas por Centro (todos os centros)
        st.write("---")
        st.write("**Métricas por Centro**")
        metricas_centro = metricas_centros(df_hist, periodo_max)
        if not metricas_centro.empty:
            st.dataframe(metricas_centro, use_container_width=True, hide_index=True)
        else:
            st.info("Sem dados de centro.")

else:
    if main_file:
        st.info("Clique no botão 'Processar Saving' para iniciar a análise.")