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
from Funções.integração_sheets import gerar_resumo_por_item_consolidado # Adicione no import lá em cima
from Funções.manipulação_de_arquivos import gerar_base_compras_novo_ano

# --- 1. CONFIGURAÇÃO INICIAL E IMPORTS ---
st.set_page_config(page_title="Saving Docol Consolidado", page_icon="💰", layout="wide")

# Módulos refatorados
from Funções.processamento_de_dados import processar_itens_refatorado, processar_loucas_refatorado, obter_indicadores, exibir_ultra_debug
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

    st.markdown("## ⚙️ Painel de Edição (Google Sheets)")
    
    col_nav1, col_nav2 = st.columns([0.2, 0.8])
    with col_nav1:
        if st.button("⬅️ Voltar", type="secondary"):
            st.session_state.pagina_atual = 'home'
            st.rerun()    
    with col_nav2:
        st.link_button("↗️ Abrir Planilha", URL_PLANILHA)

    st.info("💡 As alterações são salvas diretamente no Google Sheets. Aguarde a confirmação de sucesso.")

    # Organizando em Abas lógicas para caber tudo
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "📊 Inputs Gerais", 
        "📅 Prazos & País", 
        "🛠️ MO & Técnica", 
        "📦 Cadastros Itens",
        "🛒 Compras",
        "Inputs Anuais"
    ])

    # ---------------------------------------------------------------------
    # ABA 1: INPUTS FIXOS (Mantido sua lógica original)
    # ---------------------------------------------------------------------
    with tab1:
        st.subheader("Parâmetros Globais")
        try:
            df_fixos = ler_aba_como_df(planilha, "Inputs_Fixos")
            # Limpeza numérica necessária para o Sheets
            cols_nums = ['mo', 'perda_fusao_perc', 'frete_aquisicao_perc', 'premio_metal', 'premio']
            for col in cols_nums:
                if col in df_fixos.columns:
                    df_fixos[col] = pd.to_numeric(df_fixos[col].astype(str).str.replace(',', '.'), errors='coerce').fillna(0.0)

            with st.form("form_fixos"):
                c1, c2, c3 = st.columns(3)
                # Pega valores com segurança (iloc[0] se existir)
                val_mo = float(df_fixos['mo'].iloc[0]) if len(df_fixos) > 0 else 0.0
                val_perda = float(df_fixos['perda_fusao_perc'].iloc[0]) if len(df_fixos) > 0 else 0.0
                val_frete = float(df_fixos['frete_aquisicao_perc'].iloc[0]) if len(df_fixos) > 0 else 0.0
                
                novo_mo = c1.number_input("M.O. Geral", value=val_mo, format="%.2f")
                novo_perda = c2.number_input("Perda Fusão %", value=val_perda, format="%.4f")
                novo_frete = c3.number_input("Frete Aquisição %", value=val_frete, format="%.4f")
                
                c4, c5 = st.columns(2)
                val_pm = float(df_fixos['premio_metal'].iloc[0]) if len(df_fixos) > 0 else 0.0
                val_p = float(df_fixos['premio'].iloc[0]) if len(df_fixos) > 0 else 0.0

                novo_premio_metal = c4.number_input("Prêmio Metal", value=val_pm, format="%.4f")
                novo_premio = c5.number_input("Prêmio", value=val_p, format="%.4f")

                if st.form_submit_button("💾 Salvar Inputs Fixos"):
                    # Atualiza o DF na memória
                    df_fixos.at[0, 'mo'] = novo_mo
                    df_fixos.at[0, 'perda_fusao_perc'] = novo_perda
                    df_fixos.at[0, 'frete_aquisicao_perc'] = novo_frete
                    df_fixos.at[0, 'premio_metal'] = novo_premio_metal
                    df_fixos.at[0, 'premio'] = novo_premio
                    
                    atualizar_aba_completa(planilha, "Inputs_Fixos", df_fixos)
                    st.success("Salvo com sucesso!")
                    time.sleep(1)
                    st.rerun()
        except Exception as e:
            st.error(f"Erro Inputs Fixos: {e}")

    # ---------------------------------------------------------------------
    # ABA 2: PRAZOS E PAÍS (Novos pedidos)
    # ---------------------------------------------------------------------
    with tab2:
        c_prazo, c_pais = st.columns(2)
        
        with c_prazo:
            st.subheader("📅 Prazos Fornecedor")
            try:
                df_prazos = ler_aba_como_df(planilha, "Prazo_Medio_Fornecedor")
                # Editor
                df_prazos_edit = st.data_editor(df_prazos, key="ed_prazo", num_rows="dynamic", use_container_width=True)
                if st.button("💾 Salvar Prazos"):
                    atualizar_aba_completa(planilha, "Prazo_Medio_Fornecedor", df_prazos_edit)
                    st.success("Prazos salvos!")
            except Exception as e:
                st.warning("Aba 'Prazo_Medio_Fornecedor' não encontrada ou vazia.")

        with c_pais:
            st.subheader("🌍 País Fornecedor")
            try:
                df_pais = ler_aba_como_df(planilha, "País_Fornecedor")
                df_pais_edit = st.data_editor(df_pais, key="ed_pais", num_rows="dynamic", use_container_width=True)
                if st.button("💾 Salvar Países"):
                    atualizar_aba_completa(planilha, "País_Fornecedor", df_pais_edit)
                    st.success("Países salvos!")
            except Exception as e:
                st.warning("Aba 'País_Fornecedor' não encontrada ou vazia.")
        
        st.write("---")
        st.subheader("👤 Compradores")
        try:
            df_comp = carregar_ref_compradores(planilha)
            df_comp_edit = st.data_editor(df_comp, key="ed_comp", num_rows="dynamic", use_container_width=True)
            if st.button("💾 Salvar Compradores"):
                atualizar_aba_completa(planilha, "Ref_Compradores", df_comp_edit)
                st.success("Salvo!")
        except:
            st.error("Erro Ref_Compradores")

    # ---------------------------------------------------------------------
    # ABA 3: MO E TÉCNICA (Novo pedido MO + Conversão)
    # ---------------------------------------------------------------------
    with tab3:
        st.subheader("🛠️ Mão de Obra (MO_TM)")
        try:
            df_mo = ler_aba_como_df(planilha, "MO_TM")
            # Formata visualmente se tiver dados
            config_cols = {}
            if not df_mo.empty and 'mo_base_tm' in df_mo.columns:
                 # Garante que é número
                 df_mo['mo_base_tm'] = pd.to_numeric(df_mo['mo_base_tm'].astype(str).str.replace(',', '.'), errors='coerce')
                 config_cols = {"mo_base_tm": st.column_config.NumberColumn("MO Base (R$)", format="%.2f")}

            df_mo_edit = st.data_editor(df_mo, key="ed_mo", num_rows="dynamic", use_container_width=True, column_config=config_cols)
            
            if st.button("💾 Salvar MO_TM"):
                atualizar_aba_completa(planilha, "MO_TM", df_mo_edit)
                st.success("Mão de obra salva!")
        except Exception as e:
            st.warning(f"Aba 'MO_TM' com erro ou inexistente: {e}")

        st.divider()
        st.subheader("Conversão de Unidades")
        try:
            df_conv = ler_aba_como_df(planilha, "Conversao")
            df_conv_edit = st.data_editor(df_conv, key="ed_conv", num_rows="dynamic", use_container_width=True)
            if st.button("💾 Salvar Conversão"):
                atualizar_aba_completa(planilha, "Conversao", df_conv_edit)
                st.success("Salvo!")
        except: pass

    # ---------------------------------------------------------------------
    # ABA 4: CADASTROS ITENS
    # ---------------------------------------------------------------------
    with tab4:
        st.subheader("Ref. Itens (Cadastro Geral)")
        try:
            df_ref = ler_aba_como_df(planilha, "Ref_Itens")
            df_ref_edit = st.data_editor(df_ref, key="ed_ref", num_rows="dynamic", use_container_width=True)
            if st.button("💾 Salvar Ref. Itens"):
                atualizar_aba_completa(planilha, "Ref_Itens", df_ref_edit)
                st.success("Salvo!")
        except: pass

        st.divider()
        st.subheader("Inputs Itens (Preços Manuais)")
        try:
            df_input_it = ler_aba_como_df(planilha, "Inputs_Itens")
            df_input_it_edit = st.data_editor(df_input_it, key="ed_in_it", num_rows="dynamic", use_container_width=True)
            if st.button("💾 Salvar Inputs Itens"):
                atualizar_aba_completa(planilha, "Inputs_Itens", df_input_it_edit)
                st.success("Salvo!")
        except: pass

    # ---------------------------------------------------------------------
    # ABA 5: COMPRAS
    # ---------------------------------------------------------------------
    with tab5:
        ano_anterior = datetime.now().year -1
        nome_aba_atual = f"Compras_{ano_anterior}"
        nome_aba_anterior = f"Compras_{ano_anterior -1}"
        
        # Lógica de seleção automática de aba
        aba_selecionada = nome_aba_anterior
        try:
            todas_abas = [ws.title for ws in planilha.worksheets()]
            if nome_aba_atual in todas_abas:
                aba_selecionada = nome_aba_atual
                st.success(f"Editando tabela do ano atual: **{aba_selecionada}**")
            else:
                st.info(f"Tabela '{nome_aba_atual}' não achada. Editando ano anterior: **{aba_selecionada}**")
            
            df_compras = ler_aba_como_df(planilha, aba_selecionada)
        
    
            
            # Limpeza de preço
            if 'Preço Médio' in df_compras.columns:
                 df_compras['Preço Médio'] = pd.to_numeric(df_compras['Preço Médio'].astype(str).str.replace(',', '.'), errors='coerce')

            df_compras_edit = st.data_editor(
                df_compras, 
                key="ed_comp_anual", 
                num_rows="dynamic", 
                use_container_width=True,
                column_config={"Preço Médio": st.column_config.NumberColumn(format="R$ %.2f")}
            )

            if st.button(f"💾 Salvar {aba_selecionada}"):
                atualizar_aba_completa(planilha, aba_selecionada, df_compras_edit)
                st.success("Histórico de compras salvo!")

        except Exception as e:
            st.error(f"Erro ao carregar compras: {e}")
    
    # ---------------------------------------------------------------------
    # ABA 6: INPUTS ANUAIS (CORRIGIDO)
    # ---------------------------------------------------------------------
    with tab6:
        st.subheader("Inputs Anuais (Metas e Orçamento)")
        
        nome_aba_inputs = "Inputs_Anuais"

        try:
            # 1. Carregar dados
            df_ref = ler_aba_como_df(planilha, nome_aba_inputs)
            
            # --- TRATAMENTO PRÉ-EDIÇÃO (Texto -> Número) ---
            if df_ref.empty:
                df_ref = pd.DataFrame(columns=["ano", "meta_anual", "orçamento"])
            
            # Converte 'ano' para número
            df_ref['ano'] = pd.to_numeric(df_ref['ano'], errors='coerce').fillna(datetime.now().year).astype(int)

            if df_ref['meta_anual'].dtype == 'O': 
                df_ref['meta_anual'] = df_ref['meta_anual'].astype(str).str.replace('%', '').str.replace(',', '.').replace('nan', '0')
                df_ref['meta_anual'] = pd.to_numeric(df_ref['meta_anual'], errors='coerce')

            # Converte 'orçamento' (de "R$ 1.000,00" para 1000.00)
            if df_ref['orçamento'].dtype == 'O':
                df_ref['orçamento'] = (df_ref['orçamento'].astype(str)
                                       .str.replace('R$', '', regex=False)
                                       .str.replace('.', '', regex=False) 
                                       .str.replace(',', '.', regex=False))
                df_ref['orçamento'] = pd.to_numeric(df_ref['orçamento'], errors='coerce')

            # --- EDITOR VISUAL (Configura as colunas) ---
            df_editado = st.data_editor(
                df_ref,
                key="ed_ref_anuais",  # <--- CORREÇÃO: Mudei o nome da key para não dar conflito
                num_rows="dynamic",
                use_container_width=True,
                column_config={
                    "ano": st.column_config.NumberColumn(
                        "Ano",
                        format="%d", 
                        min_value=2020,
                        max_value=2050,
                        step=1
                    ),
                    "meta_anual": st.column_config.NumberColumn(
                        "Meta Anual (%)",
                        format="%.2f%%", 
                        min_value=0.0,
                        max_value=1.0,
                        step=0.001
                    ),
                    "orçamento": st.column_config.NumberColumn(
                        "Orçamento Total",
                        format="R$ %.2f", 
                        min_value=0.0,
                        step=1000.0
                    )
                }
            )

            if st.button("💾 Salvar Inputs Anuais"):
                
                # --- TRATAMENTO PÓS-EDIÇÃO (Número -> Texto Formatado BR) ---
                df_salvar = df_editado.copy()
                
                # Formata Meta: 0.04 -> "4,00%"
                df_salvar['meta_anual'] = df_salvar['meta_anual'].apply(lambda x: f"{x*100:.2f}%".replace('.', ','))
                
                # Formata Orçamento: 1000.50 -> "R$ 1.000,50"
                def formatar_moeda(valor):
                    try:
                        return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                    except: return valor
                
                df_salvar['orçamento'] = df_salvar['orçamento'].apply(formatar_moeda)

                # Salva
                atualizar_aba_completa(planilha, nome_aba_inputs, df_salvar)
                st.success("✅ Inputs Anuais atualizados com sucesso!")

        except Exception as e:
            st.error(f"Erro ao carregar Inputs Anuais: {e}")

# --- RENDERIZAÇÃO DAS TELAS ---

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
            
            # --- INITIALIZE VARIABLES TO AVOID "VARIABLE NOT DEFINED" ERRORS ---
            df_prazos = pd.DataFrame() 
            
            with st.spinner("Carregando dados do Google Sheets..."):
                mapa_conversao = carregar_planilha_conversao(planilha)
                
                # 1. Load All Auxiliary Tables
                inputs_fixos, inputs_itens = carregar_inputs_manuais(planilha, ano_input)
                st.session_state.inputs_fixos_guardados = inputs_fixos
                
                df_mo_tm = carregar_mo_tm(planilha)
                compras_ano_anterior = carregar_dados_compras_ano_anterior(planilha, ano_input - 1)
                referencia_itens = carregar_referencia_itens(planilha)
                tabela_compradores = carregar_ref_compradores(planilha) 

                # --- CRITICAL FIX: FORCE LOAD OF DEADLINES TABLE ---
                # --- CORREÇÃO: CARREGAR PRAZOS (COM LIMPEZA DE VÍRGULA) ---
                try:
                    # 1. Conecta na aba
                    aba_prazos = planilha.worksheet("Prazo_Medio_Fornecedor")
                    
                    # 2. Baixa dados
                    dados_prazos = aba_prazos.get_all_records()
                    df_prazos = pd.DataFrame(dados_prazos)
                    
                    # 3. Tratamento Numérico (PT-BR)
                    if not df_prazos.empty:
                        # Pega coluna B (Dias)
                        cols = df_prazos.columns.tolist()
                        if len(cols) >= 2:
                            col_dias = cols[1]
                            
                            # A MÁGICA: Converte pra texto -> Tira ponto de milhar -> Troca vírgula por ponto
                            # Ex: "1.200,50" -> "1200,50" -> "1200.50"
                            # Ex: "180,00"   -> "180,00"  -> "180.00"
                            df_prazos[col_dias] = (
                                df_prazos[col_dias]
                                .astype(str)
                                .str.replace('.', '', regex=False) # Remove ponto de milhar se houver
                                .str.replace(',', '.', regex=False) # Transforma vírgula decimal em ponto
                            )
                            
                            # Agora converte para float seguro
                            df_prazos[col_dias] = pd.to_numeric(df_prazos[col_dias], errors='coerce').fillna(30)
                        
                except Exception as e:
                    st.warning(f"⚠️ Erro ao carregar Prazos: {e}")
                    df_prazos = pd.DataFrame()
                # -------------------------------------------------------
                # -------------------------------------------------------

                df_indicadores = coletar_e_calcular_variacoes_indicadores(mes_input_nome, ano_input)
                if df_indicadores.empty:
                    raise ValueError("Não foi possível coletar os indicadores econômicos.")
                st.session_state.df_indicadores = df_indicadores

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
                    st.session_state.inputs_fixos_guardados = inputs_fixos
                    df_mo_tm = carregar_mo_tm(planilha)
                    compras_ano_anterior = carregar_dados_compras_ano_anterior(planilha, ano_input - 1)
                    referencia_itens = carregar_referencia_itens(planilha)
                    
                    # --- CORREÇÃO 1: Carregar a tabela de compradores aqui ---
                    tabela_compradores = carregar_ref_compradores(planilha)

                    try:
                        # 1. Seleciona a aba pelo nome no Google Sheets
                        aba_prazos = planilha.worksheet("Prazo_Medio_Fornecedor")
                        
                        # 2. Baixa todos os dados como lista de dicionários
                        dados_prazos = aba_prazos.get_all_records()
                        
                        # 3. Transforma em DataFrame
                        df_prazos = pd.DataFrame(dados_prazos)
                        
                        # 4. Tratamento de colunas (Garante que a coluna de dias é número)
                        if not df_prazos.empty:
                            # Pega o nome da segunda coluna (onde estão os dias) dinamicamente
                            col_dias = df_prazos.columns[1] 
                            # Força converter para numero, erros viram NaN, depois preenche com 30
                            df_prazos[col_dias] = pd.to_numeric(df_prazos[col_dias], errors='coerce').fillna(30)
                            
                    except Exception as e:
                     st.warning(f"⚠️ Aviso: Não foi possível carregar a aba 'Prazo_Medio_Fornecedor'. Usando padrão 30 dias. Erro: {e}")
                     df_prazos = pd.DataFrame()
                    # -----------------------------------------------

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
                        df_mo_tm=df_mo_tm,
                        df_prazos=df_prazos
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
                        # 1. Consolida Itens e Louças
                        resultado_final = pd.concat([resultado_itens, resultado_loucas], ignore_index=True)
                        
                        # 2. Enriquece com dados de compradores
                        resultado_final = enriquecer_com_compradores(resultado_final, tabela_compradores)

                        # ==============================================================================
                        # 🧹 FILTRO DE HIGIENE (OUTLIERS) - NOVO
                        # ==============================================================================
                        # Regra: Remove itens com Saving Percentual maior que 100% ou menor que -100%
                        # Motivo: Evitar contaminação do histórico e dos relatórios com dados sujos.
                        
                        # Garante que é numérico para não dar erro na comparação
                        resultado_final['saving_perc'] = pd.to_numeric(resultado_final['saving_perc'], errors='coerce').fillna(0)

                        mask_outlier = (resultado_final['saving_perc'] > 100) | (resultado_final['saving_perc'] < -100)
                        qtd_outliers = mask_outlier.sum()

                        if qtd_outliers > 0:
                            st.warning(f"⚠️ **Filtro de Higiene Ativado:** {qtd_outliers} itens foram excluídos do resultado deste mês por apresentarem Saving % absurdo (> 100% ou < -100%).")
                            
                            # Mantém apenas os dados confiáveis (O til '~' inverte a seleção)
                            resultado_final = resultado_final[~mask_outlier].copy()
                        else:
                            st.info("✅ Nenhum outlier extremo (>100% ou <-100%) detectado neste mês.")
                        # ==============================================================================
                        
                        # 3. Salva no estado da sessão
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

        df_display = resultado_filtrado.copy()

        # Multiplica por 100 para o Streamlit exibir "10.00%" em vez de "0.10%"
        # Isso NÃO afeta os downloads nem o salvamento no Sheets
        if 'saving_perc' in df_display.columns:
            df_display['saving_perc'] = df_display['saving_perc'] * 100
        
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
        
        st.dataframe(df_display[cols_existentes + cols_restantes], use_container_width=True, hide_index=True, column_config=column_config)

        # --- COLE ISTO AQUI (ANTES DOS BOTÕES DE SALVAR) ---
        if 'inputs_fixos_guardados' in st.session_state:
            exibir_ultra_debug(
                df_resultado=resultado_filtrado, # Usa o filtrado para pegar o que vc tá vendo
                df_indicadores=st.session_state.df_indicadores,
                inputs_fixos=st.session_state.inputs_fixos_guardados
            )
        # ---------------------------------------------------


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
                    with st.spinner("Enviando dados..."):
                        # 1. SALVAR DETALHADO (Mantido igual)
                        # Isso garante que o histórico no Sheets esteja atualizado com o mês atual
                        df_envio_detalhado = st.session_state.resultado.copy()
                        
                        # Limpeza antes de enviar
                        df_envio_detalhado.replace([np.inf, -np.inf], np.nan, inplace=True)
                        df_envio_detalhado.fillna(0, inplace=True)

                        sucesso_detalhe = salvar_dados_sheets(planilha, 'Saving_consolidado', df_envio_detalhado)
                        
                        time.sleep(2) # Pausa para a API

                        # 2. GERAR RESUMO POR ITEM (Mantido igual)
                        st.write("Gerando consolidado por item...")
                        
                        # Prepara o fallback (cópia dos dados atuais)
                        df_atual_memoria = st.session_state.resultado.copy()
                        
                        sucesso_item = gerar_resumo_por_item_consolidado(
                            planilha, 
                            ano_input, 
                            nome_aba_destino='Saving_por_Item',
                            df_fallback=df_atual_memoria
                        )
                        
                        time.sleep(2)
                        
                        # 3. SALVAR INDICADORES (Mantido igual)
                        sucesso_ind = False
                        if 'df_indicadores' in st.session_state and not st.session_state.df_indicadores.empty:
                            sucesso_ind = salvar_indicadores_sheets(planilha, st.session_state.df_indicadores)
                        
                        # =======================================================
                        # 🎄 4. GATILHO DE DEZEMBRO: ATUALIZAR REF_COMPRAS (NOVO)
                        # =======================================================
                        if mes_input_nome == "Dezembro":
                            st.markdown("---")
                            st.info("🎄 Dezembro detectado! Atualizando base `Ref_Compras` com média dos últimos 24 meses...")
                            
                            try:
                                # A. Baixa histórico COMPLETO para calcular
                                ws_hist = planilha.worksheet("Historico_Saving_consolidado")
                                dados_hist = ws_hist.get_all_values()
                                
                                if dados_hist:
                                    df_hist_completo = pd.DataFrame(dados_hist[1:], columns=dados_hist[0])
                                    
                                    # B. Gera a nova base (Regra dos 24 meses)
                                    # Certifique-se de ter importado essa função no topo!
                                    df_ref_compras_atualizada = gerar_base_compras_novo_ano(df_hist_completo)
                                    
                                    if not df_ref_compras_atualizada.empty:
                                        # C. SOBRESCREVE a aba Ref_Compras
                                        # A função atualizar_aba_completa limpa a aba e cola o novo conteúdo
                                        atualizar_aba_completa(planilha, "Ref_Compras", df_ref_compras_atualizada)
                                        
                                        st.success(f"✅ `Ref_Compras` atualizada com sucesso! ({len(df_ref_compras_atualizada)} itens recalculados).")
                                    else:
                                        st.warning("⚠️ Não foi possível gerar a nova base de compras (retorno vazio).")
                                else:
                                    st.warning("⚠️ Histórico de Saving vazio. Não foi possível atualizar Ref_Compras.")
                                    
                            except Exception as e_dez:
                                st.error(f"Erro ao atualizar Ref_Compras em Dezembro: {e_dez}")
                        # =======================================================

                        # Confirmação Final
                        if sucesso_detalhe and sucesso_item:
                            st.success("✅ Sucesso! Histórico atualizado e Resumo por Item recalculado.")
                            if sucesso_ind:
                                st.success("Indicadores também foram salvos!")
                        else:
                            st.warning("Ocorreu um problema em uma das etapas de salvamento.")
                            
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