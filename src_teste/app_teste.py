import streamlit as st
import gspread 
import pandas as pd
from datetime import datetime
from openpyxl import load_workbook
from pathlib import Path
import os
from dateutil.relativedelta import relativedelta
import time

MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

st.set_page_config(page_title="Saving Docol Consolidado", page_icon="🚽", layout="wide")

from Funções.processamento_de_dados_copy import processar_itens_refatorado, _obter_indicadores
from Funções.manipulação_de_arquivos import carregar_dados, carregar_codigos_ref, carregar_inputs_manuais, carregar_referencia_por_modo
from Funções.formatação import formatar_dataframe
from Componentes.cabeçalho import exibir_header
from Componentes.botões import exibir_botao_voltar, criar_botao_padrao
from Componentes.kpi import exibir_kpis
from Estilo.customizar_estilos import carregar_estilos
from Funções.integração_sheets import autenticar_google_sheets, salvar_dados_sheets
from Funções.indicadores_economicos import coletar_e_calcular_variacoes_indicadores

def verificar_abas_existentes(nome_arquivo):
    caminho_arquivo = Path(nome_arquivo)
    if not caminho_arquivo.exists():
        return []
    try:
        book = load_workbook(caminho_arquivo, read_only=True)
        return book.sheetnames
    except Exception as e:
        st.warning(f"Erro ao verificar abas existentes: {e}")
        return []

def salvar_excel_local(resultado, modo, ano, mes):
    nome_arquivo = f"Saving_{modo.replace('ç', 'c')}_{ano}.xlsx"
    aba_nome = mes.lower()
    caminho_arquivo = Path(nome_arquivo)

    try:
        if caminho_arquivo.exists():
            book = load_workbook(caminho_arquivo)
            if aba_nome in book.sheetnames:
                del book[aba_nome]
            book.save(caminho_arquivo)

        with pd.ExcelWriter(
            caminho_arquivo,
            engine='openpyxl',
            mode='a' if caminho_arquivo.exists() else 'w'
        ) as writer:
            resultado.to_excel(writer, sheet_name=aba_nome, index=False)

    except PermissionError:
        raise Exception("Permissão negada ao tentar salvar o arquivo. Verifique se o arquivo está aberto.")
    except Exception as e:
        raise Exception(f"Erro ao salvar localmente: {e}")

def coletar_e_salvar_indicadores(modo, ano, mes_nome, df_indicadores_coletados, salvar_local=True, planilha_sheets=None):
    nome_arquivo = f"Saving_{modo.replace('ç', 'c')}_{ano}.xlsx"
    caminho_arquivo = Path(nome_arquivo)
    indicadores_existentes = pd.DataFrame()

    if salvar_local and caminho_arquivo.exists():
        try:
            book = load_workbook(caminho_arquivo)
            if "indicadores" in book.sheetnames:
                indicadores_existentes = pd.read_excel(caminho_arquivo, sheet_name="indicadores")
        except Exception as e:
            st.warning(f"Erro ao verificar indicadores existentes no arquivo local: {e}")
    elif not salvar_local and planilha_sheets:
        try:
            aba = planilha_sheets.worksheet("indicadores")
            dados = aba.get_all_records()
            indicadores_existentes = pd.DataFrame(dados)
        except gspread.exceptions.WorksheetNotFound:
            indicadores_existentes = pd.DataFrame()
        except Exception as e:
            st.warning(f"Erro ao verificar indicadores existentes no Google Sheets: {e}")
    
    # Use o DataFrame de indicadores coletados diretamente, que já deve conter o mês atual e anterior se disponíveis
    df_ind_to_save = df_indicadores_coletados.copy()

    if salvar_local:
        try:
            if caminho_arquivo.exists():
                book = load_workbook(caminho_arquivo)
                if "indicadores" in book.sheetnames:
                    df_existente = pd.read_excel(caminho_arquivo, sheet_name="indicadores")
                    df_ind_to_save = pd.concat([df_existente, df_ind_to_save], ignore_index=True).drop_duplicates(subset=["Ano", "Mês"])
                    del book["indicadores"]
                    book.save(caminho_arquivo)
            with pd.ExcelWriter(caminho_arquivo, engine='openpyxl', mode='a') as writer:
                df_ind_to_save.to_excel(writer, sheet_name="indicadores", index=False)
            st.success(f"Indicadores de {mes_nome}/{ano} salvos localmente.")
        except Exception as e:
            st.error(f"Erro ao salvar indicadores localmente: {e}")
    else:
        try:
            try:
                aba = planilha_sheets.worksheet("indicadores")
            except gspread.exceptions.WorksheetNotFound:
                aba = planilha_sheets.add_worksheet(title="indicadores", rows="100", cols="20")
                aba.append_row(df_ind_to_save.columns.tolist())
            
            
            if not indicadores_existentes.empty:
                df_ind_to_save['key'] = df_ind_to_save['Ano'].astype(str) + '-' + df_ind_to_save['Mês'].astype(str).str.lower()
                indicadores_existentes['key'] = indicadores_existentes['Ano'].astype(str) + '-' + indicadores_existentes['Mês'].astype(str).str.lower()
                
                new_rows = df_ind_to_save[~df_ind_to_save['key'].isin(indicadores_existentes['key'])].drop(columns=['key'])
                if not new_rows.empty:
                    aba.append_rows(new_rows.values.tolist())
                    st.success(f"Novos indicadores de {mes_nome}/{ano} salvos no Google Sheets.")
                else:
                    st.info(f"Indicadores de {mes_nome}/{ano} já existem no Google Sheets.")
            else:
                aba.append_rows(df_ind_to_save.values.tolist())
                st.success(f"Indicadores de {mes_nome}/{ano} salvos no Google Sheets (planilha vazia anteriormente).")

        except Exception as e:
            st.warning(f"Erro ao salvar indicadores no Google Sheets: {e}")

client, planilha = autenticar_google_sheets()
carregar_estilos()
exibir_botao_voltar()

if 'modo' not in st.session_state:
    st.session_state.modo = "padrão"
    st.session_state.resultado = pd.DataFrame()
    st.session_state.resultado_anterior = {}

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

    st.markdown("""
        <div style="display: flex; justify-content: center; margin-top: 80px;">
            <img src="https://docol65anos.com.br/temp/logo-docol.png" style="height: 120px;">
        </div>
    """, unsafe_allow_html=True)
    st.stop()

modo = st.session_state.modo
titulo = "🚰 Saving de Itens" if modo == 'itens' else "🚽 Saving de Louças"

st.markdown(f"""
    <div class="header">
        <h1>{titulo}</h1>
        <img src="https://docol65anos.com.br/temp/logo-docol.png" alt="Logo Docol">
    </div>
""", unsafe_allow_html=True)

col_data1, col_data2 = st.columns(2)
with col_data1:
    mes_input = st.selectbox("📆 Selecione o mês", list(MESES_MAP.keys()))
with col_data2:
    ano_input = st.number_input("🗓️ Informe o ano", min_value=2020, max_value=2100, value=datetime.now().year)

st.markdown("---") 

with st.expander("📊 CARREGAR RELATÓRIO PARA ANÁLISE", expanded=True):
    main_file = st.file_uploader("Arquivo do relatório principal", type=["xlsx"])

# ... (código do seu app até o 'if main_file:') ...

if main_file:
    # Com o cache, esta função só executa de verdade na primeira vez ou se o arquivo mudar.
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
            # Todas estas funções agora buscam dados do cache, sendo quase instantâneas após a primeira carga.
            inputs_fixos, inputs_itens = carregar_inputs_manuais(ano_input)
            
            # ATENÇÃO: É crucial que a função carregar_arquivo_compras esteja com @st.cache_data
            # Vou assumir que você a criou conforme o Passo 1
            from Funções.manipulação_de_arquivos import carregar_arquivo_compras
            compras = carregar_arquivo_compras(ano_input - 1)
            
            # Verificação se o carregamento falhou
            if compras.empty:
                st.stop() # Para a execução se o arquivo de compras não foi encontrado

            if modo == 'itens':
                codigos_ref_file_path = carregar_referencia_por_modo(modo)
                codigos_ref, referencia = carregar_codigos_ref(codigos_ref_file_path)
            # ... (lógica para 'louças') ...

            df_indicadores_coletados = coletar_e_calcular_variacoes_indicadores(mes_input, ano_input)
            
            _, _, msg_aviso = _obter_indicadores(df_indicadores_coletados)
            if msg_aviso:
                st.warning(msg_aviso)
            if df_indicadores_coletados.empty:
                st.error("Não foi possível coletar os indicadores econômicos.")
                st.stop()

            # --- MEDIÇÃO DE PERFORMANCE E PROCESSAMENTO ---
            st.info("Processando os dados... Por favor, aguarde.")

            # Medir o tempo da função de processamento
            start_time = time.time()

            if modo == 'itens':
                # Esta função agora usa @st.cache_memo. 
                # Só vai calcular de verdade se os inputs (dados, indicadores, etc.) mudarem.
                resultado = processar_itens_refatorado(
                    dados, 
                    df_indicadores_coletados, 
                    inputs_fixos, 
                    referencia, 
                    inputs_itens, 
                    compras, 
                    mes_input
                )
            else: 
                # Você também deve cachear a função processar_loucas
                resultado = processar_loucas(
                    dados, codigos_ref, centros_sel, 
                    ref_file=ref_file, df_indicadores=df_indicadores_coletados
                )

            end_time = time.time()
            processing_time = end_time - start_time
            
            # Exibe o tempo de processamento de forma elegante
            st.toast(f"Cálculo concluído em {processing_time:.2f} segundos!", icon="⏱️")

            st.session_state.resultado = resultado
            
            # O resto do seu código para exibir KPIs, tabelas e botões de salvar continua aqui...
            # ...

            if not resultado.empty:
                total_valor = resultado['valor_liquido_total'].sum()
                total_quantidade = resultado['quantidade'].sum()
                preco_medio_global = total_valor / total_quantidade if total_quantidade > 0 else 0

                exibir_kpis(total_valor, total_quantidade, preco_medio_global)

                st.write("### Resultados Consolidados por Material")
                resultado_formatado = formatar_dataframe(resultado)
                resultado_sem_duplicatas = resultado_formatado.loc[:, ~resultado_formatado.columns.duplicated()]
                st.dataframe(
                    resultado_sem_duplicatas,
                    height=500,
                    use_container_width=True,
                    hide_index=True
                )

                col1, col2 = st.columns(2)

                with col1:
                    if criar_botao_padrao("Salvar Local", "📄", "local_button"):
                        try:
                            salvar_excel_local(resultado, modo, ano_input, mes_input)
                            coletar_e_salvar_indicadores(modo, ano_input, mes_input, df_indicadores_coletados, salvar_local=True)
                            st.success(f"Relatório e indicadores salvos em 'Saving_{modo}_{ano_input}.xlsx'")
                        except Exception as e:
                            st.error(f"Erro ao salvar localmente: {str(e)}")

                with col2:
                    if criar_botao_padrao("Salvar no Sheets", "☁️", "sheets_button"):
                        try:
                            if 'Data' not in resultado.columns:
                                if 'Dt Lanct' in dados.columns:
                                    resultado['Data'] = pd.to_datetime(
                                        dados['Dt Lanct'], dayfirst=True
                                    ).dt.strftime('%d/%m/%Y')
                                else:
                                    resultado['Data'] = datetime.now().strftime('%d/%m/%Y')

                            salvar_dados_sheets(planilha, modo, resultado)
                            coletar_e_salvar_indicadores(modo, ano_input, mes_input, df_indicadores_coletados, salvar_local=False, planilha_sheets=planilha)
                            st.success(f"Relatório e indicadores salvos com sucesso no Google Sheets!")
                        except Exception as e:
                            st.error(f"Erro ao salvar: {str(e)}")
            else:
                st.warning("Nenhum item encontrado com os critérios informados!")

        except Exception as e:
            st.error(f"Erro no processamento: {str(e)}")
            import traceback
            st.error(traceback.format_exc()) 
# if main_file:
#     dados = carregar_dados(main_file)

#     if not dados.empty:
#         centros = dados['Centro'].unique().astype(str)
#         centros_sel = st.multiselect(
#             "Selecione os centros:", 
#             centros, 
#             default=centros,
#             key=f"centros_{modo}"
#         )

#         try:
#             inputs_fixos, inputs_itens = carregar_inputs_manuais(ano_input)

#             ano_anterior = ano_input - 1
#             compras_folder_path = Path("C:/NEO/D003/src_teste/Compras")
#             ref_file = compras_folder_path / f"Compras_{ano_anterior}.xlsx"
#             xls = pd.ExcelFile(ref_file)
#             compras = pd.read_excel(xls)                
#             if not ref_file.exists():
#                 st.error(f"Arquivo de compras do ano anterior não encontrado: {ref_file}. Certifique-se de que o arquivo existe na pasta 'Compras'.")
#                 st.stop()

#             if modo == 'itens':
#                 codigos_ref_file_path = carregar_referencia_por_modo(modo)
#                 codigos_ref, referencia = carregar_codigos_ref(codigos_ref_file_path)

#             elif modo == 'louças':
                
#                 codigos_ref_file_path = carregar_referencia_por_modo(modo)
#                 codigos_ref, referencia = carregar_codigos_ref(codigos_ref_file_path)
   
#             df_indicadores_coletados = coletar_e_calcular_variacoes_indicadores(mes_input, ano_input)
            
#             if df_indicadores_coletados.empty:
#                 st.error("Não foi possível coletar os indicadores econômicos para o mês e ano selecionados.")
#                 st.stop()

#             # Processamento de acordo com o modo selecionado
#             if modo == 'itens':
#                 resultado = processar_itens_refatorado(dados, df_indicadores_coletados, inputs_fixos, referencia, inputs_itens, compras, mes_input)
#             else: 
#                 resultado = processar_loucas(dados, codigos_ref, centros_sel, ref_file=ref_file, df_indicadores=df_indicadores_coletados)
#             st.session_state.resultado = resultado

#             if not resultado.empty:
#                 total_valor = resultado['valor_liquido_total'].sum()
#                 total_quantidade = resultado['quantidade'].sum()
#                 preco_medio_global = total_valor / total_quantidade if total_quantidade > 0 else 0

#                 exibir_kpis(total_valor, total_quantidade, preco_medio_global)

#                 st.write("### Resultados Consolidados por Material")
#                 resultado_formatado = formatar_dataframe(resultado)
#                 resultado_sem_duplicatas = resultado_formatado.loc[:, ~resultado_formatado.columns.duplicated()]
#                 st.dataframe(
#                     resultado_sem_duplicatas,
#                     height=500,
#                     use_container_width=True,
#                     hide_index=True
#                 )

#                 col1, col2 = st.columns(2)

#                 with col1:
#                     if criar_botao_padrao("Salvar Local", "📄", "local_button"):
#                         try:
#                             salvar_excel_local(resultado, modo, ano_input, mes_input)
#                             coletar_e_salvar_indicadores(modo, ano_input, mes_input, df_indicadores_coletados, salvar_local=True)
#                             st.success(f"Relatório e indicadores salvos em 'Saving_{modo}_{ano_input}.xlsx'")
#                         except Exception as e:
#                             st.error(f"Erro ao salvar localmente: {str(e)}")

#                 with col2:
#                     if criar_botao_padrao("Salvar no Sheets", "☁️", "sheets_button"):
#                         try:
#                             if 'Data' not in resultado.columns:
#                                 if 'Dt Lanct' in dados.columns:
#                                     resultado['Data'] = pd.to_datetime(
#                                         dados['Dt Lanct'], dayfirst=True
#                                     ).dt.strftime('%d/%m/%Y')
#                                 else:
#                                     resultado['Data'] = datetime.now().strftime('%d/%m/%Y')

#                             salvar_dados_sheets(planilha, modo, resultado)
#                             coletar_e_salvar_indicadores(modo, ano_input, mes_input, df_indicadores_coletados, salvar_local=False, planilha_sheets=planilha)
#                             st.success(f"Relatório e indicadores salvos com sucesso no Google Sheets!")
#                         except Exception as e:
#                             st.error(f"Erro ao salvar: {str(e)}")
#             else:
#                 st.warning("Nenhum item encontrado com os critérios informados!")

#         except Exception as e:
#             st.error(f"Erro no processamento: {str(e)}")
#             import traceback
#             st.error(traceback.format_exc()) 