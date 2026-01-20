import streamlit as st
import numpy as np
import pandas as pd
from datetime import datetime
from pathlib import Path
import time
import gspread
from openpyxl import load_workbook
import locale
from Funções.integração_sheets import atualizar_aba_completa
from Funções.manipulação_de_arquivos import ler_aba_como_df
from Funções.manipulação_de_arquivos import (carregar_ref_compradores)
from Funções.processamento_de_dados import (enriquecer_com_compradores)

# --- 1. CONFIGURAÇÃO INICIAL E IMPORTS ---
st.set_page_config(page_title="Saving Docol Consolidado", page_icon="💰", layout="wide")

# Módulos refatorados
from Funções.processamento_de_dados import processar_itens_refatorado, processar_loucas_refatorado, obter_indicadores
from Funções.manipulação_de_arquivos import (
    carregar_dados, carregar_inputs_manuais, carregar_referencia_itens, 
    carregar_dados_compras_ano_anterior, carregar_historico_indicadores, 
    salvar_relatorio_excel_completo, carregar_planilha_conversao,
    atualizar_historico_global, carregar_mo_tm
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
    st.stop()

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

if 'pagina_atual' not in st.session_state:
    st.session_state.pagina_atual = 'home'

# --- FUNÇÃO DA TELA DE CONFIGURAÇÕES ---
def renderizar_configuracoes():
    URL_PLANILHA = "https://docs.google.com/spreadsheets/d/1B6FXiMB_AF5gQ8rfzBpmY7EJApcORLV3jzMraaoK4MI/edit?gid=28127707#gid=28127707" 

    st.markdown("## ⚙️ Painel de Edição de Dados (Google Sheets)")
    
    col_nav1, col_nav2 = st.columns([0.2, 0.8])
    with col_nav1:
        if st.button("⬅️ Voltar para Calculadora", type="secondary"):
            st.session_state.pagina_atual = 'home'
            st.rerun()    
    with col_nav2:
        st.link_button("↗️ Abrir Planilha no Navegador", URL_PLANILHA)

    st.write("---") 

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["Inputs Fixos", "Ref. Itens", "Conversão", "Inputs Itens", "Ref. Compras", "Ref. Compradores"])

    # --- ABA 1: INPUTS FIXOS ---
    with tab1:
        st.info("Aqui você altera os parâmetros globais. (Lógica de linha única)")
        try:
            df_fixos = ler_aba_como_df(planilha, "Inputs_Fixos")
            if not df_fixos.empty:
                cols_nums = ['mo', 'perda_fusao_perc', 'frete_aquisicao_perc', 'premio_metal', 'premio']
                for col in cols_nums:
                    if col in df_fixos.columns:
                        df_fixos[col] = pd.to_numeric(df_fixos[col].astype(str).str.replace(',', '.'), errors='coerce').fillna(0.0)

                with st.form("form_fixos"):
                    c1, c2, c3 = st.columns(3)
                    novo_mo = c1.number_input("M.O.", value=float(df_fixos['mo'].iloc[0]) if len(df_fixos) > 0 else 0.0, format="%.2f")
                    novo_perda = c2.number_input("Perda Fusão %", value=float(df_fixos['perda_fusao_perc'].iloc[0]) if len(df_fixos) > 0 else 0.0, format="%.4f")
                    novo_frete = c3.number_input("Frete Aquisição %", value=float(df_fixos['frete_aquisicao_perc'].iloc[0]) if len(df_fixos) > 0 else 0.0, format="%.4f")
                    
                    c4, c5 = st.columns(2)
                    novo_premio_metal = c4.number_input("Prêmio Metal", value=float(df_fixos['premio_metal'].iloc[0]) if len(df_fixos) > 0 else 0.0, format="%.4f")
                    novo_premio = c5.number_input("Prêmio", value=float(df_fixos['premio'].iloc[0]) if len(df_fixos) > 0 else 0.0, format="%.4f")

                    if st.form_submit_button("💾 Salvar Alterações em Inputs_Fixos"):
                        df_fixos.at[0, 'mo'] = novo_mo
                        df_fixos.at[0, 'perda_fusao_perc'] = novo_perda
                        df_fixos.at[0, 'frete_aquisicao_perc'] = novo_frete
                        df_fixos.at[0, 'premio_metal'] = novo_premio_metal
                        df_fixos.at[0, 'premio'] = novo_premio
                        atualizar_aba_completa(planilha, "Inputs_Fixos", df_fixos)
                        st.success("Parâmetros fixos atualizados com sucesso!")
                        time.sleep(1)
                        st.rerun()
            else:
                st.warning("Aba Inputs_Fixos está vazia.")
        except Exception as e:
            st.error(f"Erro ao carregar Fixos: {e}")

    # --- ABA 2: REF ITENS ---
    with tab2:
        st.write("Adicione ou edite materiais.")
        try:
            df_ref = ler_aba_como_df(planilha, "Ref_Itens")
            df_editado_ref = st.data_editor(df_ref, num_rows="dynamic", use_container_width=True, key="editor_ref")
            if st.button("💾 Salvar Ref_Itens"):
                atualizar_aba_completa(planilha, "Ref_Itens", df_editado_ref)
                st.success("Ref_Itens atualizada!")
        except Exception as e:
            st.error(f"Erro: {e}")

    # --- ABA 3: CONVERSÃO ---
    with tab3:
        st.write("Tabela de Conversão de Unidades.")
        try:
            df_conv = ler_aba_como_df(planilha, "Conversao")
            df_editado_conv = st.data_editor(df_conv, num_rows="dynamic", use_container_width=True, key="editor_conv")
            if st.button("💾 Salvar Conversao"):
                atualizar_aba_completa(planilha, "Conversao", df_editado_conv)
                st.success("Conversão atualizada!")
        except Exception as e:
            st.error(f"Erro: {e}")

    # --- ABA 4: INPUTS ITENS ---
    with tab4:
        st.write("Preços mensais por item.")
        try:
            df_itens = ler_aba_como_df(planilha, "Inputs_Itens")
            df_editado_itens = st.data_editor(df_itens, num_rows="dynamic", use_container_width=True, key="editor_itens")
            if st.button("💾 Salvar Inputs_Itens"):
                atualizar_aba_completa(planilha, "Inputs_Itens", df_editado_itens)
                st.success("Inputs_Itens atualizada!")
        except Exception as e:
            st.error(f"Erro: {e}")

    # --- ABA 5: REF COMPRAS ---
    with tab5:
        ano_atual = datetime.now().year
        nome_aba_atual = f"Compras_{ano_atual}"
        nome_aba_anterior = f"Compras_{ano_atual-1}"
        
        aba_selecionada = nome_aba_anterior 

        try:
            todas_abas = [ws.title for ws in planilha.worksheets()]
            if nome_aba_atual in todas_abas:
                aba_selecionada = nome_aba_atual
                st.success(f"📅 Detectamos a tabela do ano atual: **{aba_selecionada}**. Editando ela.")
            else:
                st.info(f"ℹ️ Tabela '{nome_aba_atual}' não encontrada. Editando referência do ano anterior: **{aba_selecionada}**.")

            df_compras = ler_aba_como_df(planilha, aba_selecionada)
            if 'Preço Médio' in df_compras.columns:
                 df_compras['Preço Médio'] = pd.to_numeric(df_compras['Preço Médio'].astype(str).str.replace(',', '.'), errors='coerce')

            df_editado_compras = st.data_editor(
                df_compras, 
                num_rows="dynamic", 
                use_container_width=True, 
                key=f"editor_compras_{aba_selecionada}",
                column_config={
                    "Preço Médio": st.column_config.NumberColumn(format="R$ %.2f")
                }
            )
            
            if st.button(f"💾 Salvar em {aba_selecionada}"):
                atualizar_aba_completa(planilha, aba_selecionada, df_editado_compras)
                st.success(f"Dados salvos na aba {aba_selecionada} com sucesso!")

        except Exception as e:
            st.error(f"Erro ao carregar compras: {e}")
        
    # --- ABA 6: REF COMPRADORES ---
    with tab6:
        st.write("Defina Categoria e Comprador por **Código do Material** (Match Exato).")
        st.info("O sistema compara o código do item processado com a coluna **Material** desta tabela.")
        try:
            df_comp = carregar_ref_compradores(planilha)
            
            df_editado_comp = st.data_editor(
                df_comp, 
                num_rows="dynamic", 
                use_container_width=True, 
                key="editor_compradores",
                column_config={
                    "Material": st.column_config.TextColumn("Código Material (ex: 100010...)"),
                    "Categoria": st.column_config.TextColumn("Categoria"),
                    "Comprador": st.column_config.TextColumn("Comprador")
                }
            )
            
            if st.button("💾 Salvar Ref_Compradores"):
                atualizar_aba_completa(planilha, "Ref_Compradores", df_editado_comp)
                st.success("Tabela de Compradores atualizada!")
        except Exception as e:
            st.error(f"Erro: {e}")

# --- LÓGICA DE NAVEGAÇÃO ---

if st.session_state.pagina_atual == 'config':
    renderizar_configuracoes()
else:
    # --- TELA HOME ---
    col_titulo, col_botao = st.columns([0.85, 0.15])

    with col_titulo:
        st.markdown(f"<h1 class='main-title'> Saving Consolidado (Itens + Louças)</h1>", unsafe_allow_html=True)

    with col_botao:
        st.write("") 
        st.write("") 
        if st.button("⚙️ Config"):
            st.session_state.pagina_atual = 'config'
            st.rerun()

    with st.container(border=True):
        col_data1, col_data2 = st.columns(2)
        with col_data1:
            mes_input_nome = st.selectbox("📆 Selecione o mês", list(MESES_MAP.keys()), index=datetime.now().month - 1)
        with col_data2:
            ano_input = st.number_input("🗓️ Informe o ano", min_value=2020, max_value=2100, value=datetime.now().year)
        
        st.info("ℹ️ As tabelas de Conversão, Inputs Manuais e Referências serão carregadas automaticamente do Google Sheets.")
        
        main_file = st.file_uploader("📤 Carregue o relatório mensal (Excel Exportado)", type=["xlsx", "xls"])

    if main_file: 
        try:
            dados_principais = carregar_dados(main_file)
            with st.spinner("Carregando tabela de conversão do Google Sheets..."):
                mapa_conversao = carregar_planilha_conversao(planilha)

        except (ValueError, IOError) as e:
            st.error(f"❌ Erro ao carregar dados: {e}")
            st.stop()

        centros = dados_principais['Centro'].unique().astype(str)
        centros_sel = st.multiselect("Selecione os centros para processamento:", centros, default=centros)

        if st.button("▶️ Processar Tudo (Consolidado)", type="primary", use_container_width=True):
            dados_filtrados = dados_principais[dados_principais['Centro'].isin(centros_sel)].copy()
            if dados_filtrados.empty:
                st.warning("Nenhum dado encontrado para os centros selecionados.")
                st.stop()

            try:
                with st.spinner("Conectando ao Sheets e baixando inputs..."):
                    # 1. Carregamento de TODAS as tabelas necessárias
                    inputs_fixos, inputs_itens = carregar_inputs_manuais(planilha, ano_input)
                    df_mo_tm = carregar_mo_tm(planilha)
                    compras_ano_anterior = carregar_dados_compras_ano_anterior(planilha, ano_input - 1)
                    referencia_itens = carregar_referencia_itens(planilha)
                    
                    # --- CORREÇÃO 1: Carregar a tabela de compradores aqui ---
                    tabela_compradores = carregar_ref_compradores(planilha) 

                    df_indicadores = coletar_e_calcular_variacoes_indicadores(mes_input_nome, ano_input)
                    if df_indicadores.empty:
                        raise ValueError("Não foi possível coletar os indicadores econômicos.")
                    st.session_state.df_indicadores = df_indicadores

                    _, _, msg_aviso = obter_indicadores(df_indicadores)
                    if msg_aviso:
                        st.warning(msg_aviso)

                with st.spinner("Calculando Saving de Itens e Louças..."):
                    start_time = time.time()
                    
                    resultado_itens = processar_itens_refatorado(
                        df_original=dados_filtrados,
                        df_indicadores=df_indicadores,
                        inputs_fixos=inputs_fixos,
                        referencia=referencia_itens,
                        inputs_itens=inputs_itens,
                        compras_itens=compras_ano_anterior,
                        mes_input=mes_input_nome,
                        ano_input=ano_input,
                        df_conversao=mapa_conversao,
                        df_mo_tm=df_mo_tm
                    )
                    
                    if not resultado_itens.empty:
                        resultado_itens['tipo'] = 'Itens'

                    resultado_loucas = processar_loucas_refatorado(
                        df_original=dados_filtrados,
                        dados_ref_loucas=compras_ano_anterior,
                        df_indicadores=df_indicadores,
                        df_conversao=mapa_conversao
                    )

                    if not resultado_loucas.empty:
                        resultado_loucas['tipo'] = 'Louças'

                    if resultado_itens.empty and resultado_loucas.empty:
                        st.warning("Nenhum dado gerado.")
                        st.session_state.resultado = pd.DataFrame()
                    else:
                        resultado_final = pd.concat([resultado_itens, resultado_loucas], ignore_index=True)
                        
                        # --- CORREÇÃO 2 e 3: Usar a variável correta e remover parêntese extra ---
                        resultado_final = enriquecer_com_compradores(resultado_final, tabela_compradores)
                        
                        st.session_state.resultado = resultado_final
                    
                    end_time = time.time()
                    st.toast(f"Cálculo concluído em {end_time - start_time:.2f} segundos!", icon="✅")

            except Exception as e:
                st.error(f"Ocorreu um erro durante o processamento.")
                st.exception(e)

    if not st.session_state.resultado.empty:
        resultado_df = st.session_state.resultado
        resultado_filtrado = resultado_df[resultado_df['centro'].isin(centros_sel)]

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
            "tipo": st.column_config.TextColumn("Categoria (Tipo)"),
            "centro": st.column_config.TextColumn("Centro"),
            "fornecedor": st.column_config.TextColumn("Fornecedor"),
            "uf": st.column_config.TextColumn("UF"),
            "valor_liquido_total": st.column_config.NumberColumn("Valor Líquido", format="R$ %.2f"),
            "preco_sem_imposto": st.column_config.NumberColumn("Preço S/ Imp", format="R$ %.2f"),
            "preco_anterior": st.column_config.NumberColumn("Preço Ant.", format="R$ %.2f"),
            "ref_merc": st.column_config.NumberColumn("Ref. Mercado", format="R$ %.2f"),
            "saving": st.column_config.NumberColumn("Saving", format="R$ %.2f"),
            "saving_perc": st.column_config.NumberColumn("Saving %", format="%.2f%%"),
        }
        
        cols_order = ['data', 'tipo', 'centro', 'codigo', 'descricao_item', 'quantidade', 'valor_liquido_total', 'saving', 'saving_perc']
        cols_existentes = [c for c in cols_order if c in resultado_filtrado.columns]
        cols_restantes = [c for c in resultado_filtrado.columns if c not in cols_existentes]
        
        st.dataframe(resultado_filtrado[cols_existentes + cols_restantes], use_container_width=True, hide_index=True, column_config=column_config)

        st.write("---")

        col1, col2, col3 = st.columns(3)
        placeholder_mensagens = st.empty()

        # --- BOTÃO SALVAR LOCAL ---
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

                        salvar_relatorio_excel_completo(
                            caminho_arquivo=caminho_arquivo_ano,
                            df_resultado_mes=st.session_state.resultado,
                            nome_aba_mes=nome_aba_mes,
                            df_historico_indicadores=historico_atualizado
                        )
                        
                        df_historico_global = atualizar_historico_global(st.session_state.resultado, "consolidado")
                        
                        nome_arquivo_global = f"Historico_Geral.xlsx"
                        st.session_state.arquivo_salvo = Path(nome_arquivo_global)
                        
                        placeholder_mensagens.success(f"Arquivo salvo: '{nome_arquivo_ano}'")

                        if not df_historico_global.empty:
                            periodo_max = ultimo_periodo(df_historico_global)
                            kpis = kpis_consolidados(df_historico_global, periodo_max)
                            df_ano_grafico = df_historico_global[df_historico_global['data'].dt.year == ano_input]
                            serie = serie_saving_mensal(df_ano_grafico)
                            
                            top_maiores = top10_maiores_saving_perc(df_historico_global, periodo_max)
                            top_menores = top10_menores_saving_perc(df_historico_global, periodo_max)
                            metricas_centro_pdf = metricas_centros(df_historico_global, periodo_max)
                            report_date_str = periodo_max.strftime('%B de %Y').capitalize() if periodo_max else ""
                            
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

        # --- BOTÃO SALVAR SHEETS (MODIFICADO COM RESUMO ACUMULADO) ---
        # --- DENTRO DO BOTÃO SALVAR SHEETS ---
        with col2:
            if criar_botao_padrao("Salvar no Sheets", "☁️", "sheets_button"):
                try:
                    with st.spinner("Enviando dados para Saving_consolidado e Saving_por_Item..."):
                        # 1. Cópia detalhada (Para a aba Saving_consolidado)
                        df_envio_detalhado = st.session_state.resultado.copy()

                        # --- CORREÇÃO: CRIA A ABA AGRUPADA INCLUINDO A DATA ---
                        # Agrupa ignorando Centro, UF e Fornecedor, mas MANTÉM A DATA
                        df_por_item = df_envio_detalhado.groupby(['data', 'codigo', 'descricao_item', 'tipo'], as_index=False).agg({
                            'quantidade': 'sum',
                            'valor_liquido_total': 'sum',
                            'saving': 'sum'
                        })
                        
                        # Recalcula o % para o totalizado
                        df_por_item['saving_perc'] = (df_por_item['saving'] / df_por_item['valor_liquido_total'].replace(0, np.nan)) * 100

                        # 3. AJUSTE PARA O BI (Decimal 0.1879) nas duas tabelas
                        for df in [df_envio_detalhado, df_por_item]:
                            if 'saving_perc' in df.columns:
                                df['saving_perc'] = pd.to_numeric(df['saving_perc'], errors='coerce').fillna(0) / 100
                            
                            # Limpeza de formatos para o Sheets não dar erro
                            df.replace([np.inf, -np.inf], np.nan, inplace=True)
                            df.fillna(0, inplace=True)

                        # 4. SALVAMENTO NAS DUAS ABAS
                        # Aba 1: Detalhada (com UF, Fornecedor, Centro)
                        sucesso_detalhe = salvar_dados_sheets(planilha, 'Saving_consolidado', df_envio_detalhado)
                        
                        # Aba 2: POR ITEM (Agrupada apenas por Código e Data)
                        sucesso_item = salvar_dados_sheets(planilha, 'Saving_por_Item', df_por_item)
                        
                        sucesso_ind = False
                        if 'df_indicadores' in st.session_state and not st.session_state.df_indicadores.empty:
                            # Esta função deve saber lidar com a aba "Histórico_Indicadores" ou similar
                            # Se 'salvar_indicadores_sheets' apenas adicionar linhas, ótimo.
                            # Se ela espera um DF acumulado, a lógica pode variar, mas a chamada é essa:
                            sucesso_ind = salvar_indicadores_sheets(planilha, st.session_state.df_indicadores)
                        else:
                            st.warning("Indicadores não encontrados na sessão para salvar.")
                        
                        if sucesso_detalhe and sucesso_item:
                            st.success("✅ Sucesso! Abas 'Saving_consolidado' e 'Saving_por_Item' atualizadas.")
                            if sucesso_ind:
                                st.success(" Indicadores também foram salvos!")
                            
                except Exception as e:
                    st.error(f"Erro ao salvar: {e}")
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
        if not main_file:
            st.info("Aguardando upload do Relatório Mensal (Excel).")