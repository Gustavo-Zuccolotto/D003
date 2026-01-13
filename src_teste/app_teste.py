import streamlit as st
import pandas as pd
from datetime import datetime
from pathlib import Path
import time
import gspread
from openpyxl import load_workbook
import locale

# --- 1. CONFIGURAÇÃO INICIAL E IMPORTS ---
st.set_page_config(page_title="Saving Docol Consolidado", page_icon="💰", layout="wide")

# Módulos refatorados
from Funções.processamento_de_dados import processar_itens_refatorado, processar_loucas_refatorado, obter_indicadores
from Funções.manipulação_de_arquivos import (
    carregar_dados, carregar_inputs_manuais, carregar_referencia_itens, 
    carregar_dados_compras_ano_anterior, carregar_historico_indicadores, 
    salvar_relatorio_excel_completo, carregar_planilha_conversao,
    atualizar_historico_global
)
from Funções.indicadores_economicos import coletar_e_calcular_variacoes_indicadores, atualizar_historico_indicadores
from Funções.historico import carregar_historico_saving, ultimo_periodo
from Funções.metricas_historico import (serie_saving_mensal, kpis_consolidados, top10_maiores_saving_perc, 
                                     top10_menores_saving_perc, metricas_centros, calcular_kpis_do_mes)
from Funções.pdf import gerar_pdf_dashboard

# Módulos de UI e outros
from Componentes.botões import exibir_botao_voltar, criar_botao_padrao
from Componentes.kpi import exibir_kpis
from Estilo.customizar_estilos import carregar_estilos
from Funções.integração_sheets import autenticar_google_sheets, salvar_dados_sheets, salvar_indicadores_sheets

MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

LOGO_DOCOL = "https://i.postimg.cc/8kXpy7rM/logo-docol.png"
LOGO_NEO = "https://i.postimg.cc/jjqqgPv6/logo-neo.png"

# Inicializa variaveis de sessão
if 'resultado' not in st.session_state:
    st.session_state.resultado = pd.DataFrame()

carregar_estilos()

# Autenticação Google Sheets silenciosa
try:
    client, planilha = autenticar_google_sheets()
except Exception as e:
    st.error(f"Erro na conexão com Google Sheets: {e}")

# --- 2. TELA PRINCIPAL DA APLICAÇÃO ---
st.markdown(
    f"""
    <style>
        div[data-testid="stToolbar"] {{
            background-image: url("{LOGO_DOCOL}"), url("{LOGO_NEO}");
            background-repeat: no-repeat;
            background-position: left 10px center, left 100px center;
            background-size: 80px, 80px;
            padding-left: 190px !important;
        }}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(f"<h1 class='main-title'>💰 Saving Único (Itens e Louças)</h1>", unsafe_allow_html=True)

# --- INPUTS DO USUÁRIO ---
with st.container(border=True):
    col_data1, col_data2 = st.columns(2)
    with col_data1:
        mes_input_nome = st.selectbox("📆 Selecione o mês", list(MESES_MAP.keys()), index=datetime.now().month - 1)
    with col_data2:
        ano_input = st.number_input("🗓️ Informe o ano", min_value=2020, max_value=2100, value=datetime.now().year)
    
    main_file = st.file_uploader("📤 Carregue o relatório principal aqui (Completo)", type=["xlsx", "xls"])
    arquivo_conversao = st.file_uploader("🔃 Carregue a Planilha de Conversão (Excel ou CSV)", type=["xlsx", "xls", "csv"])

# --- PROCESSAMENTO PRINCIPAL ---
if main_file and arquivo_conversao: 
    try:
        dados_principais = carregar_dados(main_file)
        mapa_conversao = carregar_planilha_conversao(arquivo_conversao)
    except (ValueError, IOError) as e:
        st.error(f"❌ Erro ao carregar arquivos: {e}")
        st.stop()

    centros = dados_principais['Centro'].unique().astype(str)
    # Seleção de centros (pode ser útil para filtrar o 1002/1003, mas o 1001 será processado internamente)
    centros_sel = st.multiselect("Selecione os centros para processamento:", centros, default=centros)

    if st.button("▶️ Processar Tudo (Consolidado)", type="primary", use_container_width=True):
        dados_filtrados = dados_principais[dados_principais['Centro'].isin(centros_sel)].copy()
        if dados_filtrados.empty:
            st.warning("Nenhum dado encontrado para os centros selecionados.")
            st.stop()

        try:
            with st.spinner("Carregando arquivos e indicadores..."):
                inputs_fixos, inputs_itens = carregar_inputs_manuais(ano_input)
                compras_ano_anterior = carregar_dados_compras_ano_anterior(ano_input - 1)
                
                df_indicadores = coletar_e_calcular_variacoes_indicadores(mes_input_nome, ano_input)
                if df_indicadores.empty:
                    raise ValueError("Não foi possível coletar os indicadores econômicos.")
                st.session_state.df_indicadores = df_indicadores

                _, _, msg_aviso = obter_indicadores(df_indicadores)
                if msg_aviso:
                    st.warning(msg_aviso)

                ref_path = Path("./Referencias/Ref_Itens.xlsx")
                referencia_itens = carregar_referencia_itens(ref_path)

            with st.spinner("Calculando Saving de Itens e Louças..."):
                start_time = time.time()
                
                # --- 1. PROCESSAMENTO DE ITENS (Lógica Padrão) ---
                resultado_itens = processar_itens_refatorado(
                    df_original=dados_filtrados,
                    df_indicadores=df_indicadores,
                    inputs_fixos=inputs_fixos,
                    referencia=referencia_itens,
                    inputs_itens=inputs_itens,
                    compras_itens=compras_ano_anterior,
                    mes_input=mes_input_nome,
                    ano_input=ano_input,
                    df_conversao=mapa_conversao
                )

                # --- 2. PROCESSAMENTO DE LOUÇAS (Lógica Padrão) ---
                resultado_loucas = processar_loucas_refatorado(
                    df_original=dados_filtrados,
                    dados_ref_loucas=compras_ano_anterior,
                    df_indicadores=df_indicadores,
                    df_conversao=mapa_conversao
                )

                # --- 3. CONSOLIDAÇÃO E TRATAMENTO DE CENTROS ---
                
                # Tratamento ITENS: Se for 1001 vira "1001 - Itens", se não mantém (ex: 1002, 1003)
                if not resultado_itens.empty:
                    resultado_itens['centro'] = resultado_itens['centro'].astype(str)
                    mask_1001_itens = resultado_itens['centro'] == '1001'
                    resultado_itens.loc[mask_1001_itens, 'centro'] = '1001 - Itens'
                    # Remove coluna auxiliar de tipo se existir, pois o centro já dirá o que é
                    if 'tipo' in resultado_itens.columns:
                        resultado_itens = resultado_itens.drop(columns=['tipo'])

                # Tratamento LOUÇAS: Tudo vira "1001 - Louças"
                if not resultado_loucas.empty:
                    resultado_loucas['centro'] = '1001 - Louças'
                    if 'tipo' in resultado_loucas.columns:
                        resultado_loucas = resultado_loucas.drop(columns=['tipo'])

                # Concatenação Final
                if resultado_itens.empty and resultado_loucas.empty:
                    st.warning("Nenhum dado gerado.")
                    st.session_state.resultado = pd.DataFrame()
                else:
                    # Une tudo num dataframe só
                    resultado_final = pd.concat([resultado_itens, resultado_loucas], ignore_index=True)
                    st.session_state.resultado = resultado_final
                
                end_time = time.time()
                st.toast(f"Cálculo concluído em {end_time - start_time:.2f} segundos!", icon="✅")

        except Exception as e:
            st.error(f"Ocorreu um erro durante o processamento.")
            st.exception(e)

# --- 4. EXIBIÇÃO DOS RESULTADOS ---
if not st.session_state.resultado.empty:
    resultado_df = st.session_state.resultado

    # O filtro agora considera os novos nomes de centro (1001 - Itens, 1001 - Louças, 1002, etc)
    # Como o usuário seleciona os originais no multiselect (1001, 1002), precisamos ajustar a lógica de exibição
    # Se o usuário selecionou '1001', mostramos tanto '1001 - Itens' quanto '1001 - Louças'
    
    centros_exibicao = []
    for c in centros_sel:
        if str(c) == '1001':
            centros_exibicao.append('1001 - Itens')
            centros_exibicao.append('1001 - Louças')
        else:
            centros_exibicao.append(str(c))
            
    resultado_filtrado = resultado_df[resultado_df['centro'].isin(centros_exibicao)]

    if not resultado_filtrado.empty:
        kpis_para_tela = calcular_kpis_do_mes(resultado_filtrado)
        exibir_kpis(
            total_valor=kpis_para_tela.get('valor_total_consolidado', 0),
            total_quantidade=kpis_para_tela.get('quantidade_total', 0),
            total_saving=kpis_para_tela.get('valor_total_saving', 0),
            media_preco=kpis_para_tela.get('preco_medio_global', 0),
            indice_confiabilidade=kpis_para_tela.get('indice_confiabilidade', 0)
        )
    else:
        st.warning("Nenhum dado para exibir com os filtros atuais.")

    st.write("### Resultados Detalhados (Consolidado)")
    
    column_config = {
        "centro": st.column_config.TextColumn("Centro / Tipo"),
        "valor_liquido_total": st.column_config.NumberColumn("Valor Líquido", format="R$ %.2f"),
        "preco_sem_imposto": st.column_config.NumberColumn("Preço S/ Imp", format="R$ %.2f"),
        "preco_anterior": st.column_config.NumberColumn("Preço Ant.", format="R$ %.2f"),
        "ref_merc": st.column_config.NumberColumn("Ref. Mercado", format="R$ %.2f"),
        "saving": st.column_config.NumberColumn("Saving", format="R$ %.2f"),
        "saving_perc": st.column_config.NumberColumn("Saving %", format="%.2f%%"),
    }
    
    # Reorganiza colunas para 'centro' ficar em destaque
    cols_order = ['data', 'centro', 'codigo', 'descricao_item', 'quantidade', 'valor_liquido_total', 'saving', 'saving_perc']
    # Pega colunas que existem no df
    cols_existentes = [c for c in cols_order if c in resultado_filtrado.columns]
    # Adiciona o resto
    cols_restantes = [c for c in resultado_filtrado.columns if c not in cols_existentes]
    
    st.dataframe(resultado_filtrado[cols_existentes + cols_restantes], use_container_width=True, hide_index=True, column_config=column_config)

    st.write("---")

    col1, col2, col3 = st.columns(3)
    placeholder_mensagens = st.empty()

    # --- BOTÃO SALVAR LOCAL (UNIFICADO) ---
    with col1:
        if criar_botao_padrao("Salvar Excel (Único)", "📄", "local_button"):
            try:
                with st.spinner("Gerando arquivo Excel Consolidado..."):
                    nome_aba_mes = mes_input_nome.lower()
                    nome_arquivo_ano = f"Saving_Geral_{ano_input}.xlsx"
                    caminho_arquivo_ano = Path(nome_arquivo_ano)

                    historico_antigo = carregar_historico_indicadores(caminho_arquivo_ano)
                    df_indicadores_atuais = st.session_state.df_indicadores
                    historico_atualizado = atualizar_historico_indicadores(historico_antigo, df_indicadores_atuais)

                    # Salva TUDO em uma única aba, pois resultado_filtrado já contém Itens e Louças tratados
                    salvar_relatorio_excel_completo(
                        caminho_arquivo=caminho_arquivo_ano,
                        df_resultado_mes=st.session_state.resultado,
                        nome_aba_mes=nome_aba_mes,
                        df_historico_indicadores=historico_atualizado
                    )
                    
                    # Atualiza Histórico Global
                    df_historico_global = atualizar_historico_global(st.session_state.resultado, "consolidado")
                    
                    nome_arquivo_global = f"Historico_Geral.xlsx"
                    st.session_state.arquivo_salvo = Path(nome_arquivo_global)
                    
                    placeholder_mensagens.success(f"Arquivo salvo: '{nome_arquivo_ano}'")

                    # Geração do PDF
                    if not df_historico_global.empty:
                        periodo_max = ultimo_periodo(df_historico_global)
                        kpis = kpis_consolidados(df_historico_global, periodo_max)
                        df_ano_grafico = df_historico_global[df_historico_global['data'].dt.year == ano_input]
                        serie = serie_saving_mensal(df_ano_grafico)
                        
                        top_maiores = top10_maiores_saving_perc(df_historico_global, periodo_max)
                        top_menores = top10_menores_saving_perc(df_historico_global, periodo_max)
                        metricas_centro_pdf = metricas_centros(df_historico_global, periodo_max)
                        report_date_str = periodo_max.strftime('%B de %Y').capitalize() if periodo_max else ""
                        
                        # Tratamento variação
                        cols_ind = [c for c in historico_atualizado.columns if c.startswith('Variação')]
                        df_var_v = pd.DataFrame(columns=['Indicador', 'Variação'])
                        if cols_ind and not historico_atualizado.empty:
                             df_var_h = historico_atualizado[cols_ind].tail(1).T.reset_index()
                             df_var_h.columns = ['Indicador', 'Variação']
                             df_var_v = df_var_h

                        pdf_bytes = gerar_pdf_dashboard(
                            kpis=kpis, serie_grafico=serie, df_top_maiores=top_maiores,
                            df_top_menores=top_menores, df_variacao=df_var_v,
                            df_metricas_centro=metricas_centro_pdf, report_date=report_date_str
                        )
                        
                        nome_pasta = f"Relatorios_{ano_input}"
                        Path(nome_pasta).mkdir(parents=True, exist_ok=True)
                        path_pdf = Path(nome_pasta) / f"Relatorio_Saving_{mes_input_nome}_{ano_input}.pdf"
                        with open(path_pdf, "wb") as f:
                            f.write(pdf_bytes)
                        st.toast("PDF gerado na pasta Relatorios!", icon="📁")

            except Exception as e:
                placeholder_mensagens.error(f"Erro ao salvar: {e}")
                st.exception(e)

    # --- BOTÃO SALVAR SHEETS (AGORA UNIFICADO) ---
    with col2:
        if criar_botao_padrao("Salvar no Sheets (Aba Única)", "☁️", "sheets_button"):
            try:
                with st.spinner("Enviando tabela consolidada para o Google Sheets..."):
                    df_total = st.session_state.resultado
                    
                    # Salva TUDO na aba 'saving_consolidado' (ou nome que preferir)
                    # Não há mais separação de 'itens' e 'louças'
                    if not df_total.empty:
                        salvar_dados_sheets(planilha, 'saving_consolidado', df_total)

                    # Indicadores continuam em aba separada
                    df_ind = getattr(st.session_state, 'df_indicadores', None)
                    if df_ind is not None and not df_ind.empty:
                        salvar_indicadores_sheets(planilha, df_ind)

                    st.success("Google Sheets atualizado! Aba: 'saving_consolidado'")
                        
            except Exception as e:
                st.error(f"Erro ao salvar no Google Sheets: {e}")

    # Dashboard
    nome_arquivo_global_padrao = "Historico_Geral.xlsx"
    with col3:
        if criar_botao_padrao("Gerar Dashboard", "📊", "dashboard_button"):
            if 'arquivo_salvo' not in st.session_state or not st.session_state.arquivo_salvo:
                if Path(nome_arquivo_global_padrao).exists():
                    st.session_state.arquivo_salvo = Path(nome_arquivo_global_padrao)
            
            if hasattr(st.session_state, 'arquivo_salvo') and st.session_state.arquivo_salvo:
                st.session_state.show_dashboard = True
            else:
                st.warning("Histórico não encontrado.")

    if getattr(st.session_state, 'show_dashboard', False):
        st.write("---")
        st.write("### Dashboard Histórico")
        df_hist = carregar_historico_saving(st.session_state.arquivo_salvo)
        
        if not df_hist.empty:
            periodo_max = ultimo_periodo(df_hist)
            kpis = kpis_consolidados(df_hist, periodo_max)
            
            def fmt(v, prefix=""): return f"{prefix}{v:,.2f}"
            
            col_k1, col_k2, col_k3, col_k4 = st.columns(4)
            with col_k1: st.metric("Valor Total", fmt(kpis['valor_total_consolidado'], "R$ "))
            with col_k2: st.metric("Total Saving", fmt(kpis['valor_total_saving'], "R$ "))
            with col_k3: st.metric("Média Saving %", fmt(kpis['media_saving_perc']) + "%")
            with col_k4: st.metric("Confiabilidade", fmt(kpis['indice_confiabilidade']) + "%")
            
            st.line_chart(serie_saving_mensal(df_hist))
            
            # Tabelas de Top 10 e Centros
            c1, c2 = st.columns(2)
            with c1: 
                st.write("**Top 10 Maiores %**")
                st.dataframe(top10_maiores_saving_perc(df_hist, periodo_max), hide_index=True)
            with c2: 
                st.write("**Resumo por Centro**")
                st.dataframe(metricas_centros(df_hist, periodo_max), hide_index=True)
        else:
            st.info("Arquivo de histórico vazio.")

else:
    if main_file and not arquivo_conversao:
        st.info("Aguardando o upload da Planilha de Conversão...")
    elif not main_file:
        st.info("Aguardando upload dos arquivos.")