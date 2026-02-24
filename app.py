import streamlit as st
import numpy as np
import pandas as pd
from datetime import datetime
from pathlib import Path
import time
from openpyxl import load_workbook
import locale
from PIL import Image 

# Módulos refatorados
from src.Funções.processamento_de_dados import (
    processar_itens_refatorado, processar_loucas_refatorado, obter_indicadores, 
    exibir_ultra_debug, enriquecer_com_compradores, calcular_kpis_do_mes
)

from src.Funções.manipulação_de_arquivos import (
    carregar_dados, carregar_inputs_manuais, carregar_referencia_itens, 
    carregar_dados_compras_ano_anterior, carregar_planilha_conversao,
    carregar_mo_tm, gerar_base_compras_novo_ano, ler_aba_como_df, 
    carregar_ref_compradores
)

from src.Funções.integração_local import (
    salvar_dados_local, salvar_indicadores_local, 
    gerar_resumo_por_item_consolidado, atualizar_aba_completa,
    configurar_caminho_local  # <--- ADICIONE ESTA NOVA FUNÇÃO
)

from src.Funções.indicadores_economicos import (
    coletar_e_calcular_variacoes_indicadores, atualizar_historico_indicadores
)

# Módulos de UI e outros
from src.Componentes.botões import exibir_botao_voltar, criar_botao_padrao
from src.Componentes.kpi import exibir_kpis
from src.Estilo.customizar_estilos import carregar_estilos

# (Adicione junto aos outros imports da src.Funcoes)
from src.Funções.projecoes_orcamento import inicializar_aba_projecoes, criar_pool_hibrido, gerar_orcamento_anual

img_icone = Image.open("mini-neo.png")

# --- 1. CONFIGURAÇÃO INICIAL E IMPORTS ---
st.set_page_config(
    page_title="Saving Docol", 
    page_icon=img_icone, 
    layout="wide"
)
MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

LOGO_DOCOL = "https://i.postimg.cc/8kXpy7rM/logo-docol.png"
LOGO_NEO = "https://i.postimg.cc/qRyWnqt8/logo-neo.png"

# Inicializa variaveis de sessão
if 'resultado' not in st.session_state:
    st.session_state.resultado = pd.DataFrame()

carregar_estilos()

# Conexão Local (planilha agora é o caminho do arquivo)
try:
    # Apenas pega o caminho do arquivo (string)
    planilha = configurar_caminho_local()
except Exception as e:
    st.error(f"Erro ao configurar arquivo local: {e}")
    st.stop()

# --- 2. TELA PRINCIPAL DA APLICAÇÃO ---
st.markdown(
    f"""
    <style>
        div[data-testid="stToolbar"] {{
            background-image: url("{LOGO_DOCOL}"), url("{LOGO_NEO}");
            background-repeat: no-repeat;
            background-position: left 10px center, left 140px center;
            background-size: 120px, 120px;
            padding-left: 300px !important;
        }}
    </style>
    """,
    unsafe_allow_html=True,
)

if 'pagina_atual' not in st.session_state:
    st.session_state.pagina_atual = 'home'


# --- FUNÇÃO DA TELA DE CONFIGURAÇÕES 
def renderizar_configuracoes():
    st.markdown("##  Painel de Edição (Excel Local / SharePoint)")
    
    col_nav1, col_nav2 = st.columns([0.2, 0.8])
    with col_nav1:
        if st.button("⬅ Voltar", type="secondary"):
            st.session_state.pagina_atual = 'home'
            st.rerun()    
    
    st.info(f"Arquivo local: `{planilha}`")

    # --- DEFINIÇÃO DAS 5 ABAS (ADICIONADO MO TM) ---
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "Fornecedores e Compradores", 
        "Cadastros & Custos", 
        "Ref. Compras (Histórico)",
        "Inputs Anuais",
        "MO TM",
        "Orçamento & Projeções" # <--- NOVA ABA
    ])

    # ---------------------------------------------------------------------
    # ABA 1: PRAZOS E PAÍS
    # ---------------------------------------------------------------------
    with tab1:
        c_prazo, c_pais = st.columns(2)
        
        with c_prazo:
            st.subheader(" Prazos Fornecedor")
            try:
                df_prazos = ler_aba_como_df(planilha, "Prazo_Medio_Fornecedor")
                df_prazos_edit = st.data_editor(df_prazos, key="ed_prazo", num_rows="dynamic", use_container_width=True)
                if st.button(" Salvar Prazos"):
                    atualizar_aba_completa(planilha, "Prazo_Medio_Fornecedor", df_prazos_edit)
                    st.success("Prazos salvos!")
            except Exception as e:
                st.warning("Aba 'Prazo_Medio_Fornecedor' não encontrada.")

        with c_pais:
            st.subheader(" País Fornecedor")
            try:
                df_pais = ler_aba_como_df(planilha, "País_Fornecedor")
                df_pais_edit = st.data_editor(df_pais, key="ed_pais", num_rows="dynamic", use_container_width=True)
                if st.button(" Salvar Países"):
                    atualizar_aba_completa(planilha, "País_Fornecedor", df_pais_edit)
                    st.success("Países salvos!")
            except Exception as e:
                st.warning("Aba 'País_Fornecedor' não encontrada.")
        
        st.write("---")
        st.subheader(" Compradores")
        try:
            df_comp = carregar_ref_compradores(planilha)
            df_comp_edit = st.data_editor(df_comp, key="ed_comp", num_rows="dynamic", use_container_width=True)
            if st.button(" Salvar Compradores"):
                atualizar_aba_completa(planilha, "Ref_Compradores", df_comp_edit)
                st.success("Salvo!")
        except:
            st.error("Erro Ref_Compradores")

    
    # ---------------------------------------------------------------------
    # ABA 2: CADASTROS & CUSTOS (ITEM)
    # ---------------------------------------------------------------------
    with tab2:
        # === 1. REF. ITENS (Cadastro Geral) ===
        # Cabeçalho com ícone de ajuda
        c_titulo_ref, c_help_ref = st.columns([0.9, 0.1])

        with c_titulo_ref:
            st.subheader("Ref. Itens (Cadastro Geral)")

        with c_help_ref:
            msg_help = """** Guia de Indexadores**

            🔹 Inox → LME - Níquel
            🔹 Latão → Cobre
            🔹 Importados → Euro ou Dólar
            🔹 O-ring → IGP-M
            🔹 Solda → Prata
            🔹 Eletrônicos → Cobre"""
            
            st.markdown("## ℹ️", help=msg_help)

        # Tabela Ref_Itens
        try:
            df_ref = ler_aba_como_df(planilha, "Ref_Itens")
            df_ref_edit = st.data_editor(df_ref, key="ed_ref", num_rows="dynamic", use_container_width=True)
            if st.button(" Salvar Ref. Itens"):
                atualizar_aba_completa(planilha, "Ref_Itens", df_ref_edit)
                st.success("Salvo!")
        except: pass

        st.divider()
        
        # === 2. INPUTS ITENS (Preços, Taxas, MO...) ===
        st.subheader("Inputs Itens (Preços, Taxas, MO, Frete)")

        try:
            df_input_it = ler_aba_como_df(planilha, "Inputs_Itens")
            
            # Limpeza e conversão de números
            cols_percent = ['mo', 'pf', 'frete', 'mercado_perc']
            cols_valor = ['premio', 'taxa_internacao', 'numero_dias']
            
            for col in cols_percent + cols_valor:
                if col in df_input_it.columns:
                    df_input_it[col] = df_input_it[col].astype(str).str.replace('%', '').str.replace('R$', '')
                    
                    def converter_para_editor(x):
                        if ',' in x: return x.replace('.', '').replace(',', '.')
                        return x
                    
                    df_input_it[col] = df_input_it[col].apply(converter_para_editor)
                    df_input_it[col] = pd.to_numeric(df_input_it[col], errors='coerce').fillna(0.0)
                    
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
            
            if st.button(" Salvar Inputs Itens"):
                atualizar_aba_completa(planilha, "Inputs_Itens", df_input_it_edit)
                st.success("Salvo com sucesso!")

        except Exception as e:
            st.error(f"Erro ao carregar Inputs Itens: {e}")

        st.divider()
        
        # === 3. TABELA DE CONVERSÃO (Unidades) ===
        st.subheader(" Tabela de Conversão (Unidades)")
        st.info("Cadastre aqui as unidades 'estranhas' (ex: RL, CX, PT) e o fator para a unidade básica.")
        
        try:
            nome_aba_conversao = "Conversao" 
            df_conv = ler_aba_como_df(planilha, nome_aba_conversao)
            
            col_cfg_conv = {
                "Material": st.column_config.TextColumn("Material (Código)", required=True),
                "Unidade de medida do pedido": st.column_config.TextColumn("Unidade (Ex: RL)", required=True),
                "Conversão na unidade de medida básica": st.column_config.NumberColumn("Fator de Conversão", step=0.001, format="%.4f")
            }

            df_conv_edit = st.data_editor(
                df_conv,
                key="ed_conversao",
                num_rows="dynamic",
                use_container_width=True,
                column_config=col_cfg_conv
            )

            if st.button(" Salvar Conversão"):
                atualizar_aba_completa(planilha, nome_aba_conversao, df_conv_edit)
                st.success(" Tabela de Conversão atualizada com sucesso!")

        except Exception as e:
            st.error(f"Erro ao carregar a aba 'Conversao': {e}")

    # ---------------------------------------------------------------------
    # ABA 3: COMPRAS (REF_COMPRAS)
    # ---------------------------------------------------------------------
    with tab3:
        st.subheader("Referência de Compras (Ref_Compras)")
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
            if st.button(f" Salvar Ref_Compras"):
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

            if st.button(" Salvar Inputs Anuais"):
                df_salvar = df_editado.copy()
                df_salvar['meta_anual'] = df_salvar['meta_anual'].apply(lambda x: f"{x*100:.2f}%".replace('.', ','))
                
                def formatar_moeda(valor):
                    try: return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                    except: return valor
                
                df_salvar['orçamento'] = df_salvar['orçamento'].apply(formatar_moeda)

                atualizar_aba_completa(planilha, "Inputs_Anuais", df_salvar)
                st.success(" Inputs Anuais atualizados com sucesso!")

        except Exception as e:
            st.error(f"Erro ao carregar Inputs Anuais: {e}")

    # ---------------------------------------------------------------------
    # ABA 5: MO TM (MÃO DE OBRA TEMPO MÁQUINA)
    # ---------------------------------------------------------------------
    with tab5:
        st.subheader(" Mão de Obra e Tempo Máquina (MO TM)")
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

            if st.button(" Salvar MO TM"):
                # Salva usando a função que já formata para o Excel
                atualizar_aba_completa(planilha, "MO TM", df_mo_tm_edit)
                st.success(" Tabela MO TM atualizada com sucesso!")

        except Exception as e:
            st.error(f"Erro ao carregar MO TM: {e}")

    # ---------------------------------------------------------------------
    # ABA 6: ORÇAMENTO E PROJEÇÕES (NOVO)
    # ---------------------------------------------------------------------
    with tab6:
        st.subheader(" 📈 Projeções Econômicas para o Orçamento (Forecast)")
        st.write("Preencha os valores futuros esperados. O sistema usará os dados reais do passado e engatará nestas projeções.")
        
        ano_orcamento = st.number_input("Ano Base do Orçamento (Ex: 2026)", min_value=2024, max_value=2100, value=datetime.now().year + 1)
        
        try:
            # Puxa e cria as colunas se não existirem
            df_proj = inicializar_aba_projecoes(planilha, ano_orcamento)
            
            st.info("💡 **Dica:** Preencha os valores em dólar para metais (ex: 9800.50), inflação em percentual decimal (ex: 0.50), e moedas em reais (ex: 5.70).")
            
            df_proj_edit = st.data_editor(
                df_proj,
                key="ed_projecoes",
                num_rows="dynamic",
                use_container_width=True
            )
            
            if st.button(" Salvar Tabela de Projeções"):
                atualizar_aba_completa(planilha, "Projecoes_Indicadores", df_proj_edit)
                st.success("Projeções salvas com sucesso!")
                
        except Exception as e:
            st.error(f"Erro ao carregar aba de projeções: {e}")

# --- RENDERIZAÇÃO DAS TELAS ---

if st.session_state.pagina_atual == 'config':
    renderizar_configuracoes()
else:
    # --- TELA HOME (CÓDIGO LIMPO E UNIFICADO) ---
    # Layout: Título (80%) | Área de Controles (20%)
    col_titulo, col_controles = st.columns([0.80, 0.20])

    with col_titulo:
        st.markdown(f"<h1 class='main-title'> Saving Consolidado </h1>", unsafe_allow_html=True)

    with col_controles:
        # Espaçamento para alinhar verticalmente
        st.write("") 
        st.write("") 
        
        # Divide a área de controles: Dev (35%) | Config (65%)
        c_dev, c_btn = st.columns([0.35, 0.65])
        
        with c_dev:
            # Switch Dev compacto
            st.toggle("Dev", key="show_dev_mode")
            
        with c_btn:
            # Botão Config compacto e estilizado
            if criar_botao_padrao("Configurações", "", "btn_home_config"):
                st.session_state.pagina_atual = 'config'
                st.rerun()

    # --- ÁREA DE FILTROS (CONTAINER) ---
    with st.container(border=True):
        col_data1, col_data2 = st.columns([0.5, 0.5])
        
        with col_data1:
            mes_input_nome = st.selectbox("Selecione o mês", list(MESES_MAP.keys()), index=datetime.now().month - 1)
        
        with col_data2:
            raw_ano = st.number_input(
                "Informe o ano", 
                min_value=2020, 
                max_value=2100, 
                value=int(datetime.now().year), 
                step=1
            )
            ano_input = int(raw_ano)
            
        st.info("ℹ As tabelas de Conversão, Inputs Manuais e Referências serão carregadas automaticamente do Excel.")
        
        main_file = st.file_uploader("Carregue o relatório mensal (Excel Exportado)", type=["xlsx", "xls"])  
    
    # =======================================================================
    # 🚀 MÓDULO DE PLANEJAMENTO E ORÇAMENTO (GATILHO DE JANEIRO)
    # =======================================================================
    # =======================================================================
    # 🚀 MÓDULO DE PLANEJAMENTO E ORÇAMENTO (GATILHO OBRIGATÓRIO DE JANEIRO)
    # =======================================================================
    # =======================================================================
    # 🚀 MÓDULO DE PLANEJAMENTO E ORÇAMENTO (GATILHO OBRIGATÓRIO DE JANEIRO)
    # =======================================================================
    if mes_input_nome == "Janeiro":
        with st.container(border=True):
            st.markdown(f"### 🚀 Planejamento Orçamentário ({ano_input})")
            st.warning("⚠️ **Ação Necessária:** O mês de Janeiro exige o preenchimento das projeções econômicas para o ano. Preencha a tabela abaixo antes de gerar o orçamento.")
            
            try:
                # Puxa a tabela e garante que ela tem as colunas do ano selecionado
                df_proj = inicializar_aba_projecoes(planilha, ano_input)
                st.info("💡 **Dica:** Dólar em Reais (ex: 5.70), Inflação em decimal (ex: 0.50 = 0,5%), Metais em USD (ex: 9800.50).")
                
                # Exibe a tabela de edição AQUI MESMO NA HOME
                df_proj_edit = st.data_editor(
                    df_proj,
                    key="ed_projecoes_home",
                    num_rows="dynamic",
                    use_container_width=True
                )
                
                # O botão mágico
                # O botão mágico
                if criar_botao_padrao(f"Salvar Projeções e Gerar Orçamento {ano_input}", "📊", "btn_orcamento"):
                    with st.spinner("Salvando projeções e processando cálculo Base Zero para o ano todo..."):
                        
                        # Salva o que a pessoa acabou de preencher na tela
                        atualizar_aba_completa(planilha, "Projecoes_Indicadores", df_proj_edit)
                        
                        # ---> MUDANÇA AQUI: CARREGA TUDO DIRETO DO ARQUIVO LOCAL! <---
                        # Não depende mais do arquivo mensal do SAP nem do session_state
                        df_hist_real = ler_aba_como_df(planilha, "Indicadores_Economicos")
                        compras_memoria = carregar_dados_compras_ano_anterior(planilha, ano_input - 1)
                        _, inputs_memoria = carregar_inputs_manuais(planilha, ano_input)
                        ref_memoria = carregar_referencia_itens(planilha)
                        mo_memoria = carregar_mo_tm(planilha)

                        if compras_memoria.empty:
                            st.error("❌ Aba 'Ref_Compras' vazia. Impossível gerar orçamento sem histórico da última compra.")
                        else:
                            # Cria o Pool Híbrido
                            pool_hibrido = criar_pool_hibrido(df_hist_real, df_proj_edit, ano_input)
                            
                            # Dispara o motor de cálculo
                            df_orcamento = gerar_orcamento_anual(
                                df_compras=compras_memoria, 
                                inputs_itens=inputs_memoria, 
                                referencia=ref_memoria,    
                                df_mo_tm=mo_memoria,              
                                df_pool_hibrido=pool_hibrido, 
                                ano_base=ano_input,
                                planilha=planilha
                            )
                            
                            if not df_orcamento.empty:
                                # Salva na memória global para o Ultra Debug poder acessar depois
                                st.session_state['orcamento_df'] = df_orcamento
                                st.session_state['orcamento_pool'] = pool_hibrido
                                st.session_state['orcamento_ano'] = ano_input
                                
                                # Oculta as colunas de "matemática" do usuário normal e mostra só os meses
                                cols_para_mostrar = ['codigo', 'descricao_item', 'indexador', 'principaismp', 'data_preco_anterior'] + [c for c in df_orcamento.columns if '/' in c]
                                
                                st.success(f"🎉 Projeções salvas e Orçamento de {ano_input} gerado com sucesso (Aba: 'Valor_Orcado')!")
                                st.dataframe(df_orcamento[cols_para_mostrar].head(20), use_container_width=True)
            except Exception as e:
                st.error(f"Erro na geração do orçamento: {e}")

    if main_file: 
        try:
            dados_principais = carregar_dados(main_file)
            
            # --- INITIALIZE VARIABLES TO AVOID "VARIABLE NOT DEFINED" ERRORS ---
            df_prazos = pd.DataFrame() 
            
            with st.spinner("Carregando dados do Excel..."):
                mapa_conversao = carregar_planilha_conversao(planilha)
                st.session_state.mapa_conversao = mapa_conversao # NOVO
                    
                # 1. Load All Auxiliary Tables
                inputs_fixos, inputs_itens = carregar_inputs_manuais(planilha, ano_input)
                st.session_state.inputs_fixos_guardados = inputs_fixos
                st.session_state.inputs_itens = inputs_itens # NOVO
                    
                df_mo_tm = carregar_mo_tm(planilha)
                st.session_state.df_mo_tm = df_mo_tm # NOVO
                
                compras_ano_anterior = carregar_dados_compras_ano_anterior(planilha, ano_input - 1)
                st.session_state.compras_ano_anterior = compras_ano_anterior # NOVO
                    
                referencia_itens = carregar_referencia_itens(planilha)
                st.session_state.referencia_itens = referencia_itens # NOVO
                    
                tabela_compradores = carregar_ref_compradores(planilha) 
                st.session_state.tabela_compradores = tabela_compradores # NOVO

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
                    st.warning(f"Aviso: Não foi possível carregar a aba 'Prazo_Medio_Fornecedor'. Usando padrão 30 dias.")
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
            st.error(f"Erro ao carregar dados: {e}")
            st.stop()

        # ==============================================================================
        # 🆕 NOVA FUNCIONALIDADE: CLASSIFICADOR DE ITENS PENDENTES (SANEAMENTO COMPLETO)
        # ==============================================================================
        st.markdown("---")
        
        # 1. PRÉ-CÁLCULO: Conta quantos itens estão pendentes ANTES de abrir o visual
        # (Isso permite mostrar o alerta no título do botão)
        
        # Prepara dados temporários para contagem
        _df_pend = dados_principais.copy()
        if 'Material' in _df_pend.columns:
            _df_pend = _df_pend.dropna(subset=['Material'])
            _df_pend['Material'] = _df_pend['Material'].astype(str)
            _df_pend = _df_pend[_df_pend['Material'].str.strip() != '']
            _df_pend['Material_Clean'] = _df_pend['Material'].str.strip().str.replace(r'\D+', '', regex=True).str.lstrip('0')
            _df_pend = _df_pend[~_df_pend['Material_Clean'].str.startswith('12')] # Tira louças
            _df_pend = _df_pend[_df_pend['Material_Clean'] != '']
        else:
            _df_pend = pd.DataFrame()

        # Prepara referência local
        _ref_local = referencia_itens.copy()
        _col_mat = 'codigo' if 'codigo' in _ref_local.columns else 'material'
        if _col_mat in _ref_local.columns:
            _ref_local = _ref_local.rename(columns={_col_mat: 'codigo'})
            _ref_local['codigo'] = _ref_local['codigo'].astype(str).str.strip().str.replace(r'\D+', '', regex=True).str.lstrip('0')
        
        # Faz o check
        qtd_pendentes = 0
        if not _df_pend.empty and not _ref_local.empty:
            _df_check = _df_pend.merge(_ref_local[['codigo', 'indexador']], left_on='Material_Clean', right_on='codigo', how='left')
            _mask = (_df_check['indexador'].isna()) | (_df_check['indexador'] == '') | (_df_check['indexador'] == 'nan')
            qtd_pendentes = _df_check[_mask]['Material_Clean'].nunique()

        # Define Título e Ícone baseado na quantidade
        if qtd_pendentes > 0:
            titulo_expander = f" Classificar Itens Pendentes ({qtd_pendentes} itens sem indexador)"
            icone_expander = ""
        else:
            titulo_expander = " Classificar Itens (Cadastro Ok)"
            icone_expander = ""

        # --- AGORA SIM CRIA O EXPANDER ---
        with st.expander(titulo_expander, expanded=(qtd_pendentes > 0)):
            
            # --- 0. GESTÃO DE NOVAS OPÇÕES E REMOÇÕES (SESSION STATE) ---
            campos_config = [
                'indexadores', 'categorias', 'compradores',
                'tmat', 'grp_merc', 'umb', 'mp', 'classificacoes'
            ]
            for campo in campos_config:
                if f'novos_{campo}' not in st.session_state: st.session_state[f'novos_{campo}'] = []
                if f'removidos_{campo}' not in st.session_state: st.session_state[f'removidos_{campo}'] = []

            # Se não tiver pendências, mostra msg e encerra o bloco visual
            if qtd_pendentes == 0:
                st.success("Tudo certo! Todos os itens deste mês já possuem indexador cadastrado.")
            
            else:
                # REFAZ A LÓGICA DE PREPARAÇÃO DO DF (Para exibir na tabela)
                # (Reutilizamos a lógica de limpeza para garantir consistência)
                df_orphans = _df_pend.merge(_ref_local[['codigo', 'indexador']], left_on='Material_Clean', right_on='codigo', how='left')
                mask_sem = (df_orphans['indexador'].isna()) | (df_orphans['indexador'] == '') | (df_orphans['indexador'] == 'nan')
                df_orphans = df_orphans[mask_sem].copy().drop_duplicates(subset=['Material_Clean'])

                st.warning(f"Há **{len(df_orphans)} itens** novos. Preencha a tabela abaixo e salve.")

                # --- 2. PREPARAR AS LISTAS BASE ---
                # --- 2. PREPARAR AS LISTAS BASE ---
                def get_base_options(ref_df, cols_ref, current_df, col_current):
                    opts = []
                    if ref_df is not None and not ref_df.empty:
                        for c in cols_ref:
                            if c in ref_df.columns:
                                opts += [str(x) for x in ref_df[c].unique() if str(x) != 'nan' and x]
                    if current_df is not None and not current_df.empty and col_current in current_df.columns:
                        opts += [str(x) for x in current_df[col_current].unique() if str(x) != 'nan' and x]
                    return sorted(list(set(opts)))

                # Pega da sessão as referências atualizadas
                ref_itens_atual = st.session_state.get('referencia_itens', pd.DataFrame())
                tab_compradores_atual = st.session_state.get('tabela_compradores', pd.DataFrame())

                base_lists = {
                    'indexadores': get_base_options(ref_itens_atual, ['indexador'], df_orphans, 'x'),
                    'categorias': get_base_options(tab_compradores_atual, ['Categoria'], df_orphans, 'x'),
                    'compradores': get_base_options(tab_compradores_atual, ['Comprador'], df_orphans, 'x'),
                    'tmat': get_base_options(ref_itens_atual, ['tmat', 'TMat'], df_orphans, 'TMat'),
                    'grp_merc': get_base_options(ref_itens_atual, ['grpmerc', 'Grp.merc.', 'grp.merc.'], df_orphans, 'Grp.merc.'),
                    'umb': get_base_options(ref_itens_atual, ['umb', 'UMB'], df_orphans, 'UMB'),
                    'mp': get_base_options(ref_itens_atual, ['principaismp', 'Principais MP'], df_orphans, 'x'),
                    'classificacoes': ["Direto", "Indireto", "Consumo"]
                }

                # --- 3. MENU FLUTUANTE UNIFICADO ---
                with st.popover(" Gerenciar Opções (Adicionar / Remover)", use_container_width=True):
                    st.caption("Adicione novos itens ou remova existentes das listas.")
                    
                    def render_campo_compacto(titulo, key_suffix, list_key):
                        st.markdown(f"**{titulo}**")
                        lista_atual = sorted(list(set(base_lists[list_key] + st.session_state[f'novos_{list_key}'])))
                        lista_atual = [x for x in lista_atual if x not in st.session_state[f'removidos_{list_key}']]
                        
                        c_in, c_del = st.columns([0.5, 0.5])
                        with c_in:
                            val_add = st.text_input(f"Novo", key=f"add_{key_suffix}", label_visibility="collapsed", placeholder="Novo...")
                            if st.button(f" Add", key=f"btn_add_{key_suffix}"):
                                if val_add and val_add not in st.session_state[f'novos_{list_key}']:
                                    st.session_state[f'novos_{list_key}'].append(val_add)
                                    if val_add in st.session_state[f'removidos_{list_key}']:
                                        st.session_state[f'removidos_{list_key}'].remove(val_add)
                                    st.rerun()
                        with c_del:
                            val_del = st.selectbox(f"Del", options=[""] + lista_atual, key=f"del_{key_suffix}", label_visibility="collapsed")
                            if st.button(f"🗑️ Del", key=f"btn_del_{key_suffix}"):
                                if val_del and val_del != "":
                                    st.session_state[f'removidos_{list_key}'].append(val_del)
                                    st.rerun()
                        st.divider()

                    render_campo_compacto("1. Indexador", "idx", "indexadores")
                    render_campo_compacto("2. Categoria", "cat", "categorias")
                    render_campo_compacto("3. Comprador", "comp", "compradores")
                    render_campo_compacto("4. TMat", "tmat", "tmat")
                    render_campo_compacto("5. Grp. Merc.", "grp", "grp_merc")
                    render_campo_compacto("6. UMB", "umb", "umb")
                    render_campo_compacto("7. Principais MP", "mp", "mp")
                    render_campo_compacto("8. Classificação", "cls", "classificacoes")

                # --- 4. CONSOLIDAÇÃO FINAL DAS LISTAS ---
                final_opts = {}
                for key, base_list in base_lists.items():
                    consolidado = set(base_list + st.session_state[f'novos_{key}'])
                    blacklist = set(st.session_state[f'removidos_{key}'])
                    final_list = list(consolidado - blacklist)
                    final_opts[key] = sorted(final_list)

                # --- 5. PREPARAR TABELA DE EDIÇÃO ---
                cols_origem = {'TMat': 'TMat', 'Grp.merc.': 'Grp.merc.', 'UMB': 'UMB', 'Classificação': 'Classificação'}
                for col_final, col_orig in cols_origem.items():
                    if col_orig in df_orphans.columns:
                        df_orphans[col_final] = df_orphans[col_orig].astype(str).replace('nan', '')
                    else:
                        df_orphans[col_final] = ""
                
                df_orphans['Novo_Indexador'] = None
                df_orphans['Principais MP'] = None
                df_orphans['Categoria'] = None
                df_orphans['Comprador'] = None

                cols_editor = [
                    'Material_Clean', 'Centro', 'Descrição do item', 
                    'TMat', 'Grp.merc.', 'UMB', 'Classificação',
                    'Novo_Indexador', 'Principais MP',
                    'Categoria', 'Comprador'
                ]
                
                for c in cols_editor:
                    if c not in df_orphans.columns: df_orphans[c] = None

                col_cfg = {
                    "Material_Clean": st.column_config.TextColumn("Material", disabled=True),
                    "Centro": st.column_config.TextColumn("Cen.", disabled=False), 
                    "Descrição do item": st.column_config.TextColumn("Texto breve", disabled=True, width="large"),
                    "Novo_Indexador": st.column_config.SelectboxColumn("Indexador *", options=final_opts['indexadores'], required=True),
                    "TMat": st.column_config.SelectboxColumn("TMat", options=final_opts['tmat']),
                    "Grp.merc.": st.column_config.SelectboxColumn("Grp.merc.", options=final_opts['grp_merc']),
                    "UMB": st.column_config.SelectboxColumn("UMB", options=final_opts['umb']),
                    "Principais MP": st.column_config.SelectboxColumn("Principais MP", options=final_opts['mp']),
                    "Classificação": st.column_config.SelectboxColumn("Classificação", options=final_opts['classificacoes']),
                    "Categoria": st.column_config.SelectboxColumn("Categoria", options=final_opts['categorias']),
                    "Comprador": st.column_config.SelectboxColumn("Comprador", options=final_opts['compradores']),
                }

                st.caption(" Se o item não aparecer no dropdown, cadastre no botão acima.")
                
                df_edicao = st.data_editor(
                    df_orphans[cols_editor],
                    column_config=col_cfg,
                    hide_index=True,
                    use_container_width=True,
                    num_rows="fixed", 
                    key="editor_saneamento"
                )

                # 6. SALVAR
                if st.button(" Salvar Classificações", type="primary", use_container_width=True):
                    # ... (Lógica de salvamento permanece a mesma) ...
                    # Vou abreviar aqui para não repetir o código enorme, 
                    # mantenha o bloco 'if st.button' do passo anterior que estava correto.
                    df_salvar = df_edicao[df_edicao['Novo_Indexador'].notna() & (df_edicao['Novo_Indexador'] != '')].copy()
                    
                    if df_salvar.empty:
                        st.warning("Preencha o Indexador para salvar.")
                    else:
                        try:
                            with st.spinner("Atualizando cadastros..."):
                                df_novos_itens = pd.DataFrame()
                                df_novos_itens['Material'] = df_salvar['Material_Clean']
                                df_novos_itens['Cen.'] = df_salvar['Centro']
                                df_novos_itens['Texto breve material'] = df_salvar['Descrição do item']
                                df_novos_itens['TMat'] = df_salvar['TMat']
                                df_novos_itens['Grp.merc.'] = df_salvar['Grp.merc.']
                                df_novos_itens['UMB'] = df_salvar['UMB']
                                df_novos_itens['Classificação'] = df_salvar['Classificação']
                                df_novos_itens['Indexador'] = df_salvar['Novo_Indexador']
                                df_novos_itens['Principais MP'] = df_salvar['Principais MP']
                                
                                df_ref_itens_atual = ler_aba_como_df(planilha, "Ref_Itens")
                                df_ref_itens_atual.columns = df_ref_itens_atual.columns.str.strip()
                                df_itens_final = pd.concat([df_ref_itens_atual, df_novos_itens], ignore_index=True)
                                col_mat_itens = next((c for c in df_itens_final.columns if c.lower() == 'material'), 'Material')
                                df_itens_final = df_itens_final.drop_duplicates(subset=[col_mat_itens], keep='last')
                                atualizar_aba_completa(planilha, "Ref_Itens", df_itens_final)

                                df_compras_input = df_salvar.dropna(subset=['Categoria', 'Comprador'], how='all')
                                if not df_compras_input.empty:
                                    df_novos_comp = pd.DataFrame()
                                    df_novos_comp['Material'] = df_compras_input['Material_Clean']
                                    df_novos_comp['Categoria'] = df_compras_input['Categoria']
                                    df_novos_comp['Comprador'] = df_compras_input['Comprador']
                                    df_ref_comp_atual = carregar_ref_compradores(planilha)
                                    df_comp_final = pd.concat([df_ref_comp_atual, df_novos_comp], ignore_index=True)
                                    df_comp_final = df_comp_final.drop_duplicates(subset=['Material'], keep='last')
                                    atualizar_aba_completa(planilha, "Ref_Compradores", df_comp_final)

                                st.success(f" Cadastro realizado! {len(df_salvar)} itens atualizados.")
                                time.sleep(1.5)
                                st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao salvar: {e}")

        centros = dados_principais['Centro'].unique().astype(str)
        centros_sel = st.multiselect("Selecione os centros para processamento:", centros, default=centros)

        st.write("") 
        if criar_botao_padrao("Processar Tudo (Consolidado)", "▶", "btn_processar_main"):
            dados_filtrados = dados_principais[dados_principais['Centro'].isin(centros_sel)].copy()
            if dados_filtrados.empty:
                st.warning("Nenhum dado encontrado para os centros selecionados.")
                st.stop()

            try:
                with st.spinner("Conectando ao Excel e baixando inputs..."):
                    # Recarrega inputs para garantir frescor
                    inputs_fixos, inputs_itens = carregar_inputs_manuais(planilha, ano_input)
                    st.session_state.inputs_fixos_guardados = inputs_fixos
                    
                    df_mo_tm = carregar_mo_tm(planilha)
                    compras_ano_anterior = carregar_dados_compras_ano_anterior(planilha, ano_input - 1)
                    referencia_itens = carregar_referencia_itens(planilha)
                    
                    # --- MUDANÇA CRÍTICA: LER HISTÓRICO Do EXCEL () ---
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
                    st.toast(f"Cálculo concluído")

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
                    st.caption(f"ℹ Os indicadores abaixo ignoram visualmente {qtd_filtrados} itens com saving extremo (fora de -100% a +100%) para não distorcer a média.")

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


           # ... (código anterior dos botões de salvar) ...

            # ==============================================================================
            # 🛠️ ÁREA DE DESENVOLVEDOR (TOGGLE DISCRETO)
            # ==============================================================================

            # Renderiza APENAS se o modo estiver ativo
            if st.session_state.get('show_dev_mode', False):
                
                # --- AQUI COMEÇA O SEU CÓDIGO DE DEBUG ORIGINAL ---
                st.markdown("---")
                st.header(" Diagnóstico Forense do Item (Com Cálculo)")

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
                                st.success(f" Data Compra: **{raw_date}**")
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
                                            'LME - Cobre': 'Cobre', 'LME - Zinco': 'Zinco', 'LME - Alumínio': 'Alumínio',
                                            'LME - Chumbo': 'Chumbo', 'LME - Níquel': 'Níquel', 'Dólar': 'Dólar', 'Euro': 'Euro'
                                        }
                                        col_busca = map_debug_local.get(idx_nome, idx_nome)
                                        val_raw = r.get(col_busca)
                                        
                                        if val_raw:
                                            s = str(val_raw).replace('R$', '').replace('%', '').strip()
                                            if ',' in s and '.' in s: s = s.replace('.', '').replace(',', '.')
                                            elif ',' in s: s = s.replace(',', '.')
                                            try: val_base = float(s)
                                            except: val_base = 0.0
                                        
                                        st.success(f" Achei {dt_obj.month}/{dt_obj.year}!")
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
                            
                            val_atual = 0.0
                            if not atual.empty:
                                idx_nome = str(linha['indexador']).strip()
                                map_debug_local = {
                                    'LME - Cobre': 'Cobre', 'LME - Zinco': 'Zinco', 'LME - Alumínio': 'Alumínio',
                                    'LME - Chumbo': 'Chumbo', 'LME - Níquel': 'Níquel', 'Dólar': 'Dólar', 'Euro': 'Euro'
                                }
                                col_busca = map_debug_local.get(idx_nome, idx_nome)
                                raw_atual = atual.iloc[0].get(col_busca)
                                
                                if raw_atual:
                                    s = str(raw_atual).replace('R$', '').replace('%', '').strip()
                                    if ',' in s and '.' in s: s = s.replace('.', '').replace(',', '.')
                                    elif ',' in s: s = s.replace(',', '.')
                                    try: val_atual = float(s)
                                    except: val_atual = 0.0
                            
                            st.write(f"Valor Atual ({idx_nome}): **{val_atual:.4f}**")
                            st.divider()
                            
                            var_dinamica = 0.0
                            if val_base > 0 and val_atual > 0:
                                var_dinamica = (val_atual / val_base) - 1
                                novo_preco_din = linha['preco_anterior'] * (1 + var_dinamica)
                                
                                st.markdown("**🔹 Se usar Dinâmico:**")
                                st.latex(r"\frac{" + f"{val_atual:.4f}" + r"}{" + f"{val_base:.4f}" + r"} - 1 = " + f"{var_dinamica:.2%}")
                                st.success(f"Novo Preço: **R$ {novo_preco_din:.2f}**")
                            else:
                                st.error("Não foi possível calcular dinâmico.")

                            col_var_ytd = f"Variação {idx_nome}"
                            var_ytd = 0.0
                            if not atual.empty:
                                raw_ytd = atual.iloc[0].get(col_var_ytd)
                                if raw_ytd:
                                    s = str(raw_ytd).replace('%','').replace(',','.')
                                    try: var_ytd = float(s)
                                    except: var_ytd = 0.0
                                    if abs(var_ytd) > 2.0: var_ytd = var_ytd / 100
                            
                            novo_preco_ytd = linha['preco_anterior'] * (1 + var_ytd)
                            st.markdown("**🔸 Se usar YTD (Dez Anterior):**")
                            st.write(f"Variação YTD Tabela: `{var_ytd:.2%}`")
                            st.warning(f"Novo Preço YTD: **R$ {novo_preco_ytd:.2f}**")
                            
                            st.divider()
                            ref_merc_real = linha['ref_merc']
                            st.metric("REF MERCADO NA TABELA", f"R$ {ref_merc_real:.2f}")

                    else:
                        st.warning("Item não encontrado nos resultados.")

                # --- ULTRA DEBUG (USANDO DADOS DA NUVEM) ---
                if 'inputs_fixos_guardados' in st.session_state:
                    hist_ind = st.session_state.get('df_hist_indicadores')
                    
                    exibir_ultra_debug(
                        df_resultado=resultado_filtrado, 
                        df_indicadores=st.session_state.df_indicadores,
                        inputs_fixos=st.session_state.inputs_fixos_guardados,
                        df_historico_indicadores=hist_ind 
                    )
                
                

            # ... (CÓDIGO ANTERIOR DO ULTRA DEBUG) ...
            
            st.write("---")

            # Layout centralizado para o único botão restante
            col_esq, col_btn, col_dir = st.columns([1, 2, 1])
            
            with col_btn:
                # Botão Único: Salvar Localmente
                if criar_botao_padrao("Salvar Dados (Excel Local)", "", "save_local_btn"):
                    try:
                        with st.spinner("Salvando no servidor/SharePoint..."):
                            # 1. SALVAR DETALHADO
                            df_envio_detalhado = st.session_state.resultado.copy()
                            df_envio_detalhado.replace([np.inf, -np.inf], np.nan, inplace=True)
                            df_envio_detalhado.fillna(0, inplace=True)

                            sucesso_detalhe = salvar_dados_local(planilha, 'Saving_consolidado', df_envio_detalhado)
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
                                sucesso_ind = salvar_indicadores_local(planilha, st.session_state.df_indicadores)
                            
                            # =======================================================
                            # 4. GATILHO DE DEZEMBRO (COM BACKUP AUTOMÁTICO) 🎄
                            # =======================================================
                            if mes_input_nome == "Dezembro":
                                st.markdown("---")
                                st.info("Dezembro detectado! Iniciando processo de Virada de Ano...")
                                
                                try:
                                    # A) Tenta fazer o BACKUP da Ref_Compras atual
                                    ano_backup = int(ano_input) - 1
                                    nome_aba_backup = f"Ref_Compras_{ano_backup}"
                                    
                                    st.write(f" Criando backup: `{nome_aba_backup}`...")
                                    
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
                                        st.success(f" Backup `{nome_aba_backup}` criado com sucesso!")
                                    else:
                                        st.warning("Aba 'Ref_Compras' original não encontrada para backup.")

                                    # B) Gera a NOVA base
                                    df_hist_completo = ler_aba_como_df(planilha, "Historico_Saving_consolidado")
                                    
                                    if not df_hist_completo.empty:
                                        df_ref_compras_atualizada = gerar_base_compras_novo_ano(df_hist_completo)
                                        
                                        if not df_ref_compras_atualizada.empty:
                                            # C) Sobrescreve a Ref_Compras oficial
                                            atualizar_aba_completa(planilha, "Ref_Compras", df_ref_compras_atualizada)
                                            st.success(f" `Ref_Compras` oficial atualizada para o novo ano!")
                                            
                                except Exception as e_dez:
                                    st.error(f"Erro no processo de Dezembro: {e_dez}")
                            # =======================================================

                            # MENSAGEM FINAL DE SUCESSO
                            if sucesso_detalhe and sucesso_item:
                                st.success(" Processo concluído! Dados salvos no Excel.")
                                if sucesso_ind:
                                    st.caption("Indicadores econômicos também foram salvos.")
                            else:
                                st.warning(" Ocorreu um problema parcial no salvamento. Verifique o arquivo Excel.")
                                
                    except Exception as e:
                        st.error(f" Erro fatal ao salvar: {e}")
    
    # ==============================================================================
    # 🔮 ULTRA DEBUG DO FORECAST (INDEPENDENTE DA PLANILHA MENSAL)
    # ==============================================================================
    if st.session_state.get('show_dev_mode', False):
        if 'orcamento_df' in st.session_state and not st.session_state['orcamento_df'].empty:
            from src.Funções.projecoes_orcamento import exibir_ultra_debug_forecast
            exibir_ultra_debug_forecast(
                st.session_state['orcamento_df'],
                st.session_state['orcamento_pool'],
                st.session_state['orcamento_ano']
            )
