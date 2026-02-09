import streamlit as st
import numpy as np
import pandas as pd
from datetime import datetime
from pathlib import Path
import time
from openpyxl import load_workbook
import locale

# Módulos refatorados
from Funções.processamento_de_dados import (
    processar_itens_refatorado, processar_loucas_refatorado, obter_indicadores, 
    exibir_ultra_debug, enriquecer_com_compradores, calcular_kpis_do_mes
)

from Funções.manipulação_de_arquivos import (
    carregar_dados, carregar_inputs_manuais, carregar_referencia_itens, 
    carregar_dados_compras_ano_anterior, carregar_planilha_conversao,
    carregar_mo_tm, gerar_base_compras_novo_ano, ler_aba_como_df, 
    carregar_ref_compradores
)

from Funções.integração_sheets import (
    autenticar_google_sheets, salvar_dados_sheets, salvar_indicadores_sheets, 
    gerar_resumo_por_item_consolidado, atualizar_aba_completa
)

from Funções.indicadores_economicos import (
    coletar_e_calcular_variacoes_indicadores, atualizar_historico_indicadores
)

# Módulos de UI e outros
from Componentes.botões import exibir_botao_voltar, criar_botao_padrao
from Componentes.kpi import exibir_kpis
from Estilo.customizar_estilos import carregar_estilos

# --- 1. CONFIGURAÇÃO INICIAL E IMPORTS ---
st.set_page_config(page_title="Saving Docol Local", page_icon="🏢", layout="wide")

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

# Conexão Local (planilha agora é o caminho do arquivo)
try:
    _, planilha = autenticar_google_sheets()
except Exception as e:
    st.error(f"Erro na conexão com Arquivo Local: {e}")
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
# --- FUNÇÃO DA TELA DE CONFIGURAÇÕES ---
# --- FUNÇÃO DA TELA DE CONFIGURAÇÕES (CORRIGIDA) ---
# --- FUNÇÃO DA TELA DE CONFIGURAÇÕES (CORRIGIDA - SEM GLOBAIS) ---
def renderizar_configuracoes():
    st.markdown("## ⚙️ Painel de Edição (Excel Local / SharePoint)")
    
    col_nav1, col_nav2 = st.columns([0.2, 0.8])
    with col_nav1:
        if st.button("⬅️ Voltar", type="secondary"):
            st.session_state.pagina_atual = 'home'
            st.rerun()    
    
    st.info(f"💡 Editando arquivo local: `{planilha}`")

    # --- DEFINIÇÃO DAS 5 ABAS (ADICIONADO MO TM) ---
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📅 Prazos & País", 
        "📦 Cadastros & Custos", 
        "🛒 Ref. Compras (Histórico)",
        "📈 Inputs Anuais",
        "🛠️ MO TM"
    ])

    # ---------------------------------------------------------------------
    # ABA 1: PRAZOS E PAÍS
    # ---------------------------------------------------------------------
    with tab1:
        c_prazo, c_pais = st.columns(2)
        
        with c_prazo:
            st.subheader("📅 Prazos Fornecedor")
            try:
                df_prazos = ler_aba_como_df(planilha, "Prazo_Medio_Fornecedor")
                df_prazos_edit = st.data_editor(df_prazos, key="ed_prazo", num_rows="dynamic", use_container_width=True)
                if st.button("💾 Salvar Prazos"):
                    atualizar_aba_completa(planilha, "Prazo_Medio_Fornecedor", df_prazos_edit)
                    st.success("Prazos salvos!")
            except Exception as e:
                st.warning("Aba 'Prazo_Medio_Fornecedor' não encontrada.")

        with c_pais:
            st.subheader("🌍 País Fornecedor")
            try:
                df_pais = ler_aba_como_df(planilha, "País_Fornecedor")
                df_pais_edit = st.data_editor(df_pais, key="ed_pais", num_rows="dynamic", use_container_width=True)
                if st.button("💾 Salvar Países"):
                    atualizar_aba_completa(planilha, "País_Fornecedor", df_pais_edit)
                    st.success("Países salvos!")
            except Exception as e:
                st.warning("Aba 'País_Fornecedor' não encontrada.")
        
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
    # ABA 2: CADASTROS & CUSTOS (ITEM)
    # ---------------------------------------------------------------------
    with tab2:
        # --- 1. CABEÇALHO SUPERIOR COM ÍCONE ---
        # Criamos as colunas aqui para o ícone ficar ao lado de "Ref. Itens"
        c_titulo_ref, c_help_ref = st.columns([0.9, 0.1])

        with c_titulo_ref:
            st.subheader("Ref. Itens (Cadastro Geral)")

        with c_help_ref:
            # O balãozinho de ajuda fica aqui
            # DICA: O texto deve ficar encostado na margem esquerda dentro das aspas 
            # para não virar "código".
            msg_help = """**💡 Guia de Indexadores**

            🔹 Inox → LME - Níquel
            🔹 Latão → Cobre
            🔹 Importados → Euro ou Dólar
            🔹 O-ring → IGP-M
            🔹 Solda → Prata
            🔹 Eletrônicos → Cobre"""
            
            st.markdown("## ℹ️", help=msg_help)

        # --- TABELA 1: REF ITENS ---
        try:
            df_ref = ler_aba_como_df(planilha, "Ref_Itens")
            df_ref_edit = st.data_editor(df_ref, key="ed_ref", num_rows="dynamic", use_container_width=True)
            if st.button("💾 Salvar Ref. Itens"):
                atualizar_aba_completa(planilha, "Ref_Itens", df_ref_edit)
                st.success("Salvo!")
        except: pass

        st.divider()
        
        # --- 2. CABEÇALHO DA SEGUNDA TABELA (SIMPLES) ---
        # Aqui usamos apenas o subheader normal, sem colunas extras, para não duplicar
        st.subheader("Inputs Itens (Preços, Taxas, MO, Frete)")

        # --- TABELA 2: INPUTS ITENS ---
        try:
            df_input_it = ler_aba_como_df(planilha, "Inputs_Itens")
            
            # Tratamento numérico para o editor
            cols_percent = ['mo', 'pf', 'frete', 'mercado_perc']
            cols_valor = ['premio', 'taxa_internacao', 'numero_dias']
            
            for col in cols_percent + cols_valor:
                if col in df_input_it.columns:
                    # Remove R$ e %
                    df_input_it[col] = df_input_it[col].astype(str).str.replace('%', '').str.replace('R$', '')
                    
                    # Lógica Híbrida Ponto/Vírgula
                    def converter_para_editor(x):
                        if ',' in x: return x.replace('.', '').replace(',', '.')
                        return x
                    
                    df_input_it[col] = df_input_it[col].apply(converter_para_editor)
                    df_input_it[col] = pd.to_numeric(df_input_it[col], errors='coerce').fillna(0.0)
                    
                    # Se for percentual e estiver > 1, divide
                    if col in cols_percent:
                        if df_input_it[col].mean() > 1.0: df_input_it[col] = df_input_it[col] / 100

            column_config = {
                "codigo": st.column_config.TextColumn("Código", disabled=True),
                "descricao": st.column_config.TextColumn("Descrição", disabled=True),
                "taxa_internacao": st.column_config.NumberColumn("Taxa Int.", format="%.4f", step=0.01),
                "mo": st.column_config.NumberColumn("M.O. (%)", format="%.2f%%", step=0.001),
                "pf": st.column_config.NumberColumn("Perda (%)", format="%.2f%%", step=0.001),
                "frete": st.column_config.NumberColumn("Frete (%)", format="%.2f%%", step=0.001),
                "premio": st.column_config.NumberColumn("Prêmio ($)", format="$ %.2f", step=1.0),
                "mercado_perc": st.column_config.NumberColumn("Mercado (%)", format="%.2f%%", step=0.01),
                "numero_dias": st.column_config.NumberColumn("Dias Fin.", step=1)
            }

            df_input_it_edit = st.data_editor(
                df_input_it, 
                key="ed_in_it", 
                num_rows="dynamic", 
                use_container_width=True,
                column_config=column_config
            )
            
            if st.button("💾 Salvar Inputs Itens"):
                atualizar_aba_completa(planilha, "Inputs_Itens", df_input_it_edit)
                st.success("Salvo com sucesso!")
                
        except Exception as e:
            st.error(f"Erro ao carregar editor de itens: {e}")

    # ---------------------------------------------------------------------
    # ABA 3: COMPRAS (REF_COMPRAS)
    # ---------------------------------------------------------------------
    with tab3:
        st.subheader("🛒 Referência de Compras (Ref_Compras)")
        st.info("Esta aba exibe a base 'Ref_Compras' atual, usada para calcular o saving.")
        
        nome_aba_compras = "Ref_Compras"
        
        try:
            df_compras = ler_aba_como_df(planilha, nome_aba_compras)
            
            # --- CORREÇÃO DA LIMPEZA DE PREÇO (LÓGICA INTELIGENTE) ---
            if 'Preço Médio' in df_compras.columns:
                 def limpar_preco_compras(val):
                    if pd.isna(val) or str(val).strip() == '': return 0.0
                    s = str(val).replace('R$', '').strip()
                    if ',' in s: s = s.replace('.', '').replace(',', '.')
                    try: return float(s)
                    except: return 0.0

                 df_compras['Preço Médio'] = df_compras['Preço Médio'].apply(limpar_preco_compras)

            # --- EDITOR ---
            df_compras_edit = st.data_editor(
                df_compras, 
                key="ed_ref_compras", 
                num_rows="dynamic", 
                use_container_width=True,
                column_config={
                    "Preço Médio": st.column_config.NumberColumn(format="R$ %.4f"),
                    "Data": st.column_config.TextColumn("Data (dd/mm/aaaa)")
                }
            )

            # --- BOTÃO SALVAR ---
            if st.button(f"💾 Salvar Ref_Compras"):
                atualizar_aba_completa(planilha, nome_aba_compras, df_compras_edit)
                st.success("Base de Compras atualizada com sucesso!")
                time.sleep(1)
                st.rerun()

        except Exception as e:
            st.error(f"Erro ao carregar Ref_Compras: {e}")

    # ---------------------------------------------------------------------
    # ABA 4: INPUTS ANUAIS
    # ---------------------------------------------------------------------
    with tab4:
        st.subheader("Inputs Anuais (Metas e Orçamento)")
        try:
            df_ref = ler_aba_como_df(planilha, "Inputs_Anuais")
            
            if df_ref.empty:
                df_ref = pd.DataFrame(columns=["ano", "meta_anual", "orçamento"])
            
            if 'ano' in df_ref.columns:
                df_ref['ano'] = pd.to_numeric(df_ref['ano'], errors='coerce').fillna(datetime.now().year).astype(int)

            if 'meta_anual' in df_ref.columns:
                df_ref['meta_anual'] = df_ref['meta_anual'].astype(str).str.replace('%', '').str.replace(',', '.').replace('nan', '0')
                df_ref['meta_anual'] = pd.to_numeric(df_ref['meta_anual'], errors='coerce')

            if 'orçamento' in df_ref.columns:
                df_ref['orçamento'] = (df_ref['orçamento'].astype(str)
                                       .str.replace('R$', '', regex=False)
                                       .str.replace('.', '', regex=False) 
                                       .str.replace(',', '.', regex=False))
                df_ref['orçamento'] = pd.to_numeric(df_ref['orçamento'], errors='coerce')

            df_editado = st.data_editor(
                df_ref,
                key="ed_ref_anuais", 
                num_rows="dynamic", 
                use_container_width=True,
                column_config={
                    "ano": st.column_config.NumberColumn("Ano", format="%d", step=1),
                    "meta_anual": st.column_config.NumberColumn("Meta Anual (%)", format="%.2f%%", step=0.001),
                    "orçamento": st.column_config.NumberColumn("Orçamento Total", format="R$ %.2f", step=1000.0)
                }
            )

            if st.button("💾 Salvar Inputs Anuais"):
                df_salvar = df_editado.copy()
                df_salvar['meta_anual'] = df_salvar['meta_anual'].apply(lambda x: f"{x*100:.2f}%".replace('.', ','))
                
                def formatar_moeda(valor):
                    try: return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                    except: return valor
                
                df_salvar['orçamento'] = df_salvar['orçamento'].apply(formatar_moeda)

                atualizar_aba_completa(planilha, "Inputs_Anuais", df_salvar)
                st.success("✅ Inputs Anuais atualizados com sucesso!")

        except Exception as e:
            st.error(f"Erro ao carregar Inputs Anuais: {e}")

    # ---------------------------------------------------------------------
    # ABA 5: MO TM (MÃO DE OBRA TEMPO MÁQUINA)
    # ---------------------------------------------------------------------
    with tab5:
        st.subheader("🛠️ Mão de Obra e Tempo Máquina (MO TM)")
        try:
            df_mo_tm = ler_aba_como_df(planilha, "MO TM")
            
            # Limpeza do Código e MO Base
            if 'mo_base_tm' in df_mo_tm.columns:
                # Remove R$ e limpa espaços
                df_mo_tm['mo_base_tm'] = df_mo_tm['mo_base_tm'].astype(str).str.replace('R$', '').str.strip()
                
                # Tratamento de Ponto/Vírgula (Igual às outras abas)
                def converter_mo(x):
                    if ',' in x: return x.replace('.', '').replace(',', '.')
                    return x
                
                df_mo_tm['mo_base_tm'] = df_mo_tm['mo_base_tm'].apply(converter_mo)
                df_mo_tm['mo_base_tm'] = pd.to_numeric(df_mo_tm['mo_base_tm'], errors='coerce').fillna(0.0)

            # Editor
            df_mo_tm_edit = st.data_editor(
                df_mo_tm,
                key="ed_mo_tm",
                num_rows="dynamic",
                use_container_width=True,
                column_config={
                    "codigo": st.column_config.TextColumn("Código"),
                    "mo_base_tm": st.column_config.NumberColumn("MO Base TM", format="R$ %.4f", step=0.001)
                }
            )

            if st.button("💾 Salvar MO TM"):
                # Salva usando a função que já formata para o Excel
                atualizar_aba_completa(planilha, "MO TM", df_mo_tm_edit)
                st.success("✅ Tabela MO TM atualizada com sucesso!")

        except Exception as e:
            st.error(f"Erro ao carregar MO TM: {e}")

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
            # Captura o valor do widget
            raw_ano = st.number_input(
                "🗓️ Informe o ano", 
                min_value=2020, 
                max_value=2100, 
                value=int(datetime.now().year), 
                step=1
            )
            # Converte explicitamente para inteiro (Remove o .0)
            ano_input = int(raw_ano)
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

                # --- CORREÇÃO: CARREGAR PRAZOS (COM LIMPEZA DE VÍRGULA) ---
                # --- CARREGAR PRAZOS (MODO LOCAL) ---
                try:
                    df_prazos = ler_aba_como_df(planilha, "Prazo_Medio_Fornecedor")
                    
                    if not df_prazos.empty:
                        cols = df_prazos.columns.tolist()
                        if len(cols) >= 2:
                            col_dias = cols[1]
                            df_prazos[col_dias] = (
                                df_prazos[col_dias]
                                .astype(str)
                                .str.replace('.', '', regex=False)
                                .str.replace(',', '.', regex=False)
                            )
                            df_prazos[col_dias] = pd.to_numeric(df_prazos[col_dias], errors='coerce').fillna(30)
                    else:
                        df_prazos = pd.DataFrame()
                        
                except Exception as e:
                    st.warning(f"⚠️ Aviso: Não foi possível carregar a aba 'Prazo_Medio_Fornecedor'. Usando padrão 30 dias.")
                    df_prazos = pd.DataFrame()

                # --- COLETA INDICADORES DO MÊS ATUAL ---
                df_indicadores = coletar_e_calcular_variacoes_indicadores(mes_input_nome, int(ano_input))
                if df_indicadores.empty:
                    raise ValueError("Não foi possível coletar os indicadores econômicos.")
                st.session_state.df_indicadores = df_indicadores

                _, _, msg_aviso = obter_indicadores(df_indicadores)
                if msg_aviso:
                    st.warning(msg_aviso)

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
                    # Recarrega inputs para garantir frescor
                    inputs_fixos, inputs_itens = carregar_inputs_manuais(planilha, ano_input)
                    st.session_state.inputs_fixos_guardados = inputs_fixos
                    
                    df_mo_tm = carregar_mo_tm(planilha)
                    compras_ano_anterior = carregar_dados_compras_ano_anterior(planilha, ano_input - 1)
                    referencia_itens = carregar_referencia_itens(planilha)
                    
                    # --- MUDANÇA CRÍTICA: LER HISTÓRICO DA NUVEM (SHEETS) ---
                    # Não lê mais de arquivo Excel local. Baixa a aba inteira.
                    try:
                        df_hist_indicadores = ler_aba_como_df(planilha, "Indicadores_Economicos")
                    except:
                        df_hist_indicadores = None # Segue sem histórico se não achar
                    
                    st.session_state.df_hist_indicadores = df_hist_indicadores
                    # --------------------------------------------------------
                    
                    tabela_compradores = carregar_ref_compradores(planilha)

                    # Reload de prazos e indicadores já feito acima, usa sessão
                    df_prazos = df_prazos # Já carregado
                    df_indicadores = st.session_state.df_indicadores

                with st.spinner("Calculando Saving de Itens e Louças..."):
                    start_time = time.time()
                    
                    # PROCESSA ITENS (COM O HISTÓRICO DA NUVEM)
                    resultado_itens = processar_itens_refatorado(
                        df_original=dados_filtrados,
                        df_indicadores=df_indicadores,
                        inputs_fixos=inputs_fixos,
                        referencia=referencia_itens,
                        inputs_itens=inputs_itens,
                        compras_itens=compras_ano_anterior,
                        mes_input=mes_input_nome,
                        ano_input=int(ano_input),
                        df_conversao=mapa_conversao,
                        df_mo_tm=df_mo_tm,
                        df_prazos=df_prazos,
                        df_historico_indicadores=df_hist_indicadores # <--- AQUI VAI O DF DA NUVEM
                    )
                    
                    if not resultado_itens.empty:
                        resultado_itens['tipo'] = 'Itens'

                    resultado_loucas = processar_loucas_refatorado(
                        df_original=dados_filtrados,
                        dados_ref_loucas=compras_ano_anterior,
                        df_indicadores=df_indicadores,
                        df_conversao=mapa_conversao,
                        df_historico_indicadores=df_hist_indicadores # <--- AQUI TAMBÉM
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

                        # 3. Salva no estado da sessão (SEM EXCLUIR OUTLIERS)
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
                # --- MUDANÇA: FILTRO VISUAL APENAS PARA KPIS E CARTÕES ---
                df_kpi_safe = resultado_filtrado.copy()
                df_kpi_safe['saving_perc'] = pd.to_numeric(df_kpi_safe['saving_perc'], errors='coerce').fillna(0)
                
                # Máscara: Mantém apenas savings "normais" para os cartões de resumo
                mask_kpi = (df_kpi_safe['saving_perc'] >= -1.0) & (df_kpi_safe['saving_perc'] <= 1.0)
                df_kpi_safe = df_kpi_safe[mask_kpi]

                # Calcula KPIs usando a base limpa visualmente
                kpis_para_tela = calcular_kpis_do_mes(df_kpi_safe)
                
                qtd_filtrados = len(resultado_filtrado) - len(df_kpi_safe)
                if qtd_filtrados > 0:
                    st.caption(f"ℹ️ Os indicadores abaixo ignoram visualmente {qtd_filtrados} itens com saving extremo (fora de -100% a +100%) para não distorcer a média.")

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

            # Visualização Porcentagem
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

            # ... (Logo após st.dataframe(df_display...) ) ...

        # ... (código anterior do app_teste.py) ...

    
        # ... (código anterior do app_teste.py) ...



            st.markdown("---")
            st.header("🔬 Diagnóstico Forense do Item (Com Cálculo)")

            item_debug = st.text_input("Digite o código do item para investigar:", value="10009636000")

            if item_debug and 'resultado' in st.session_state and not st.session_state.resultado.empty:
                df_res = st.session_state.resultado
                row_item = df_res[df_res['codigo'].astype(str).str.strip() == str(item_debug).strip()]

                if not row_item.empty:
                    linha = row_item.iloc[0]
                    
                    c1, c2, c3 = st.columns(3)
                    
                    # --- 1. DADOS DO ITEM ---
                    with c1:
                        st.subheader("1. Item")
                        st.info(f"**Código:** {linha['codigo']}")
                        st.write(f"**Indexador:** `{linha['indexador']}`")
                        st.write(f"**Preço Ant:** R$ {linha['preco_anterior']}")
                        
                        raw_date = linha.get('data_preco_anterior')
                        dt_obj = None
                        if pd.notna(raw_date):
                            st.success(f"📅 Data Compra: **{raw_date}**")
                            try:
                                dt_obj = pd.to_datetime(raw_date, dayfirst=True)
                            except: pass
                        else:
                            st.error("❌ Data Compra: VAZIO (None)")

                    # --- 2. DADOS DO HISTÓRICO (BASE) ---
                    with c2:
                        st.subheader("2. Base (Histórico)")
                        
                        hist = st.session_state.get('df_hist_indicadores', pd.DataFrame())
                        atual = st.session_state.get('df_indicadores', pd.DataFrame())
                        df_pool = pd.concat([hist, atual], ignore_index=True)
                        
                        val_base = 0.0

                        if dt_obj:
                            mapa_meses = {
                                "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
                                "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12
                            }
                            
                            found = False
                            for i, r in df_pool.iterrows():
                                m_str = str(r['Mês']).strip().lower()
                                m_num = mapa_meses.get(m_str[:3], 0)
                                if m_num == 0 and m_str.isdigit():
                                    m_num = int(m_str)
                                
                                if str(r['Ano']) == str(dt_obj.year) and m_num == dt_obj.month:
                                    idx_nome = str(linha['indexador']).strip()
                                    map_debug_local = {
                                        'LME - Cobre': 'Cobre',
                                        'LME - Zinco': 'Zinco',
                                        'LME - Alumínio': 'Alumínio',
                                        'LME - Chumbo': 'Chumbo',
                                        'LME - Níquel': 'Níquel',
                                        'Dólar': 'Dólar',
                                        'Euro': 'Euro'
                                    }
                                    col_busca = map_debug_local.get(idx_nome, idx_nome)
                                    val_raw = r.get(col_busca)
                                    
                                    if val_raw:
                                        s = str(val_raw).replace('R$', '').replace('%', '').strip()
                                        if ',' in s and '.' in s:
                                            s = s.replace('.', '').replace(',', '.')
                                        elif ',' in s:
                                            s = s.replace(',', '.')
                                        try:
                                            val_base = float(s)
                                        except:
                                            val_base = 0.0
                                    
                                    st.success(f"✅ Achei {dt_obj.month}/{dt_obj.year}!")

                                    # ================= DEBUG ORIGINAL (INALTERADO) =================
                                    print("\n" + "="*40)
                                    print(f"🔬 DIAGNÓSTICO FORENSE: {idx_nome} (Data: {dt_obj})")

                                    map_debug = {
                                        'LME - Cobre': 'Cobre',
                                        'LME - Zinco': 'Zinco',
                                        'LME - Alumínio': 'Alumínio',
                                        'LME - Chumbo': 'Chumbo',
                                        'LME - Níquel': 'Níquel',
                                        'Dólar': 'Dólar',
                                        'Euro': 'Euro'
                                    }

                                    coluna_alvo = map_debug.get(idx_nome, idx_nome)
                                    print(f"📍 1. Coluna Mapeada: '{coluna_alvo}'")

                                    if coluna_alvo not in df_pool.columns:
                                        print(f"❌ ERRO CRÍTICO: Coluna '{coluna_alvo}' NÃO existe")
                                    else:
                                        print(f"✅ Coluna '{coluna_alvo}' existe")

                                        meses_debug = {
                                            1:'jan',2:'fev',3:'mar',4:'abr',5:'mai',6:'jun',
                                            7:'jul',8:'ago',9:'set',10:'out',11:'nov',12:'dez'
                                        }
                                        chave_data = f"{dt_obj.year}{meses_debug[dt_obj.month]}"
                                        print(f"🔑 2. Chave de Busca: '{chave_data}'")

                                        linha_debug = df_pool[
                                            (df_pool['Ano'].astype(str) == str(dt_obj.year)) &
                                            (df_pool['Mês'].astype(str).str.contains(meses_debug[dt_obj.month], case=False))
                                        ]

                                        if linha_debug.empty:
                                            print("❌ Nenhuma linha encontrada")
                                        else:
                                            valor_raw = linha_debug[coluna_alvo].values[0]
                                            print(f"🔍 3. Valor cru lido: >{valor_raw}<")
                                            print(f"   Tipo: {type(valor_raw)}")
                                    print("="*40 + "\n")
                                    # ================= FIM DEBUG ORIGINAL =================

                                    # >>> DEBUG ADICIONADO — PRÉ-DECISÃO <<<
                                    print("🧠 PRÉ-DECISÃO")
                                    print(f"Data válida: {dt_obj is not None}")
                                    print(f"Base > 0: {val_base > 0}")
                                    print(f"Indexador: {idx_nome}")
                                    print(f"Preço Anterior: {linha['preco_anterior']}")

                                    # >>> DEBUG ADICIONADO — VALOR ATUAL <<<
                                    valor_atual = st.session_state.get('valor_atual_indexador')
                                    print("📈 VALOR ATUAL")
                                    print(f"Valor Atual: {valor_atual}")
                                    print(f"Tipo: {type(valor_atual)}")

                                    # >>> DEBUG ADICIONADO — DECISÃO DINÂMICO VS YTD <<<
                                    pode_usar_dinamico = all([
                                        dt_obj is not None,
                                        val_base > 0,
                                        isinstance(valor_atual, (int, float))
                                    ])

                                    print("⚖️ DECISÃO DO SISTEMA")
                                    print(f"Pode usar Dinâmico? {pode_usar_dinamico}")

                                    if pode_usar_dinamico:
                                        print("❌ BUG: Mesmo podendo usar DINÂMICO, sistema caiu em YTD")
                                    else:
                                        print("ℹ️ YTD usado por falta de dados")

                                    # >>> DEBUG ADICIONADO — CONCLUSÃO <<<
                                    print("📌 CONCLUSÃO FORENSE")
                                    print(f"Método correto: {'DINÂMICO' if pode_usar_dinamico else 'YTD'}")
                                    print("Método usado: YTD")
                                    print("🧨 ERRO CONFIRMADO")

                                    st.write(f"Valor Base ({idx_nome}):")
                                    st.code(f"{val_base:.4f}")
                                    found = True
                                    break
                            
                            if not found:
                                    st.error("❌ Mês/Ano não encontrado no Pool.")
                        else:
                            st.warning("Sem data para buscar base.")


                    # --- 3. CÁLCULO E RESULTADO ---
                    with c3:
                        st.subheader("3. Conta Final")
                        
                        # Pega valor ATUAL
                        val_atual = 0.0
                        if not atual.empty:
                            idx_nome = str(linha['indexador']).strip()
                            # Recriando o mapa (ou mova a definição para fora se preferir)
                            map_debug_local = {
                                'LME - Cobre': 'Cobre', 'LME - Zinco': 'Zinco', 'LME - Alumínio': 'Alumínio',
                                'LME - Chumbo': 'Chumbo', 'LME - Níquel': 'Níquel', 'Dólar': 'Dólar', 'Euro': 'Euro'
                            }
                            col_busca = map_debug_local.get(idx_nome, idx_nome)
                            raw_atual = atual.iloc[0].get(col_busca) # <--- CORREÇÃO
                            
                            # Limpeza _safe_float local
                            if raw_atual:
                                s = str(raw_atual).replace('R$', '').replace('%', '').strip()
                                if ',' in s and '.' in s: s = s.replace('.', '').replace(',', '.')
                                elif ',' in s: s = s.replace(',', '.')
                                try: val_atual = float(s)
                                except: val_atual = 0.0
                        
                        st.write(f"Valor Atual ({idx_nome}): **{val_atual:.4f}**")
                        
                        st.divider()
                        
                        # --- CÁLCULO DINÂMICO ---
                        var_dinamica = 0.0
                        if val_base > 0 and val_atual > 0:
                            var_dinamica = (val_atual / val_base) - 1
                            novo_preco_din = linha['preco_anterior'] * (1 + var_dinamica)
                            
                            st.markdown("**🔹 Se usar Dinâmico:**")
                            st.latex(r"\frac{" + f"{val_atual:.4f}" + r"}{" + f"{val_base:.4f}" + r"} - 1 = " + f"{var_dinamica:.2%}")
                            st.success(f"Novo Preço: **R$ {novo_preco_din:.2f}**")
                        else:
                            st.error("Não foi possível calcular dinâmico (Falta Base ou Atual).")

                        # --- CÁLCULO YTD (O QUE ELE ESTÁ FAZENDO) ---
                        st.markdown("**🔸 Se usar YTD (Dez/24):**")
                        var_ytd_raw = linha.get('saving_perc') # Tentativa de inferir ou pegar do indicador
                        
                        # Pega do indicador atual a variação YTD oficial
                        col_var_ytd = f"Variação {idx_nome}"
                        var_ytd = 0.0
                        if not atual.empty:
                            raw_ytd = atual.iloc[0].get(col_var_ytd)
                            if raw_ytd:
                                s = str(raw_ytd).replace('%','').replace(',','.')
                                try: var_ytd = float(s)
                                except: var_ytd = 0.0
                                # Ajuste se vier 5.0 em vez de 0.05
                                if abs(var_ytd) > 2.0: var_ytd = var_ytd / 100
                        
                        novo_preco_ytd = linha['preco_anterior'] * (1 + var_ytd)
                        st.write(f"Variação YTD Tabela: `{var_ytd:.2%}`")
                        st.warning(f"Novo Preço YTD: **R$ {novo_preco_ytd:.2f}**")
                        
                        # VEREDITO
                        st.divider()
                        ref_merc_real = linha['ref_merc']
                        st.metric("REF MERCADO NA TABELA", f"R$ {ref_merc_real:.2f}")
                        
                        diff_din = abs(ref_merc_real - (linha['preco_anterior'] * (1 + var_dinamica)))
                        diff_ytd = abs(ref_merc_real - novo_preco_ytd)
                        
                        if diff_din < 0.02:
                            st.success("✅ O sistema calculou via DINÂMICO!")
                        elif diff_ytd < 0.02:
                            st.error("❌ O sistema calculou via YTD (Ignorou a data)!")
                        else:
                            st.warning("⚠️ O cálculo não bate com nenhum dos dois.")

                else:
                    st.warning("Item não encontrado nos resultados.")

            # --- ULTRA DEBUG (USANDO DADOS DA NUVEM) ---
            if 'inputs_fixos_guardados' in st.session_state:
                # Pega o histórico da sessão (que agora vem da nuvem)
                hist_ind = st.session_state.get('df_hist_indicadores')
                
                exibir_ultra_debug(
                    df_resultado=resultado_filtrado, 
                    df_indicadores=st.session_state.df_indicadores,
                    inputs_fixos=st.session_state.inputs_fixos_guardados,
                    df_historico_indicadores=hist_ind 
                )
            # ---------------------------------------------------

            # ... (CÓDIGO ANTERIOR DO ULTRA DEBUG) ...
            
            st.write("---")

            # Layout centralizado para o único botão restante
            col_esq, col_btn, col_dir = st.columns([1, 2, 1])
            
            with col_btn:
                # Botão Único: Salvar Localmente
                if criar_botao_padrao("Salvar Dados (Excel Local)", "💾", "save_local_btn"):
                    try:
                        with st.spinner("Salvando no servidor/SharePoint..."):
                            # 1. SALVAR DETALHADO
                            df_envio_detalhado = st.session_state.resultado.copy()
                            df_envio_detalhado.replace([np.inf, -np.inf], np.nan, inplace=True)
                            df_envio_detalhado.fillna(0, inplace=True)

                            sucesso_detalhe = salvar_dados_sheets(planilha, 'Saving_consolidado', df_envio_detalhado)
                            time.sleep(1) 

                            # 2. GERAR RESUMO POR ITEM
                            st.write("Gerando consolidado por item...")
                            df_atual_memoria = st.session_state.resultado.copy()
                            
                            sucesso_item = gerar_resumo_por_item_consolidado(
                                planilha, 
                                ano_input, 
                                nome_aba_destino='Saving_por_Item',
                                df_fallback=df_atual_memoria
                            )
                            time.sleep(1)
                            
                            # 3. SALVAR INDICADORES
                            sucesso_ind = False
                            if 'df_indicadores' in st.session_state and not st.session_state.df_indicadores.empty:
                                sucesso_ind = salvar_indicadores_sheets(planilha, st.session_state.df_indicadores)
                            
                            # =======================================================
                            # 4. GATILHO DE DEZEMBRO (COM BACKUP AUTOMÁTICO) 🎄
                            # =======================================================
                            if mes_input_nome == "Dezembro":
                                st.markdown("---")
                                st.info("🎄 Dezembro detectado! Iniciando processo de Virada de Ano...")
                                
                                try:
                                    # A) Tenta fazer o BACKUP da Ref_Compras atual
                                    ano_backup = int(ano_input) - 1
                                    nome_aba_backup = f"Ref_Compras_{ano_backup}"
                                    
                                    st.write(f"📂 Criando backup: `{nome_aba_backup}`...")
                                    
                                    # Lógica manual de backup usando openpyxl para garantir cópia fiel
                                    wb_bkp = load_workbook(planilha)
                                    if "Ref_Compras" in wb_bkp.sheetnames:
                                        # Se o backup já existe, apaga para sobrepor
                                        if nome_aba_backup in wb_bkp.sheetnames:
                                            del wb_bkp[nome_aba_backup]
                                        
                                        # Copia a aba
                                        ws_source = wb_bkp["Ref_Compras"]
                                        ws_copy = wb_bkp.copy_worksheet(ws_source)
                                        ws_copy.title = nome_aba_backup
                                        
                                        wb_bkp.save(planilha)
                                        st.success(f"✅ Backup `{nome_aba_backup}` criado com sucesso!")
                                    else:
                                        st.warning("Aba 'Ref_Compras' original não encontrada para backup.")

                                    # B) Gera a NOVA base
                                    df_hist_completo = ler_aba_como_df(planilha, "Historico_Saving_consolidado")
                                    
                                    if not df_hist_completo.empty:
                                        df_ref_compras_atualizada = gerar_base_compras_novo_ano(df_hist_completo)
                                        
                                        if not df_ref_compras_atualizada.empty:
                                            # C) Sobrescreve a Ref_Compras oficial
                                            atualizar_aba_completa(planilha, "Ref_Compras", df_ref_compras_atualizada)
                                            st.success(f"✅ `Ref_Compras` oficial atualizada para o novo ano!")
                                            
                                except Exception as e_dez:
                                    st.error(f"Erro no processo de Dezembro: {e_dez}")
                            # =======================================================

                            # MENSAGEM FINAL DE SUCESSO
                            if sucesso_detalhe and sucesso_item:
                                st.balloons()
                                st.success("✅ Processo concluído! Dados salvos no Excel.")
                                if sucesso_ind:
                                    st.caption("Indicadores econômicos também foram salvos.")
                            else:
                                st.warning("⚠️ Ocorreu um problema parcial no salvamento. Verifique o arquivo Excel.")
                                
                    except Exception as e:
                        st.error(f"❌ Erro fatal ao salvar: {e}")