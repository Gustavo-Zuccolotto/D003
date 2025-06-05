
# import streamlit as st
# import gspread 
# import pandas as pd
# from datetime import datetime
# from openpyxl import load_workbook
# from openpyxl.utils.exceptions import InvalidFileException
# from pathlib import Path
# import os

# st.set_page_config(page_title="Saving Docol Consolidado", page_icon="🚽", layout="wide")

# from Funções.processamento_de_dados import processar_itens, processar_loucas
# from Funções.manipulação_de_arquivos import carregar_dados, carregar_codigos_ref
# from Funções.formatação import formatar_dataframe
# from Componentes.cabeçalho import exibir_header
# from Componentes.botões import exibir_botao_voltar, botao_salvar_sheets, criar_botao_padrao
# from Componentes.kpi import exibir_kpis
# from Estilo.customizar_estilos import carregar_estilos
# from Funções.integração_sheets import autenticar_google_sheets, salvar_dados_sheets
# from Funções.indicadores_economicos import coletar_indicadores


# def salvar_excel_local(resultado, modo, ano, mes):
#     nome_arquivo = f"Saving_{modo.replace('ç', 'c')}_{ano}.xlsx"
#     aba_nome = mes.lower()
#     caminho_arquivo = Path(nome_arquivo)

#     try:
#         if caminho_arquivo.exists():
#             # Carrega o workbook existente
#             book = load_workbook(caminho_arquivo)

#             # Remove a aba se já existir
#             if aba_nome in book.sheetnames:
#                 del book[aba_nome]

#             # Salva o arquivo temporariamente com a aba removida
#             book.save(caminho_arquivo)

#         # Escreve com pandas sem tentar modificar writer.book
#         with pd.ExcelWriter(
#             caminho_arquivo,
#             engine='openpyxl',
#             mode='a' if caminho_arquivo.exists() else 'w'
#         ) as writer:
#             resultado.to_excel(writer, sheet_name=aba_nome, index=False)

#     except PermissionError:
#         raise Exception("Permissão negada ao tentar salvar o arquivo. Verifique se o arquivo está aberto.")
#     except Exception as e:
#         raise Exception(f"Erro ao salvar localmente: {e}")


# # Autenticação e configuração inicial
# client, planilha = autenticar_google_sheets()
# carregar_estilos()
# exibir_header()
# exibir_botao_voltar()

# # Lógica principal da aplicação
# if 'modo' not in st.session_state:
#     st.session_state.modo = "padrão"
#     st.session_state.resultado = pd.DataFrame()

# # Tela de seleção inicial
# if st.session_state.modo == "padrão":
#     st.markdown("<h1 style='text-align: center; margin-bottom: 40px;'>Selecione o tipo de Saving</h1>", unsafe_allow_html=True)

#     col1, col2 = st.columns(2)
#     with col1:
#         if criar_botao_padrao("Saving de Itens", "🚰", "itens_button"):
#             st.session_state.modo = 'itens'
#             st.rerun()

#     with col2:
#         if criar_botao_padrao("Saving de Louças", "🚽", "loucas_button"):
#             st.session_state.modo = 'louças'
#             st.rerun()

#     st.markdown("""
#         <div style="display: flex; justify-content: center; margin-top: 80px;">
#             <img src="https://docol65anos.com.br/temp/logo-docol.png" style="height: 120px;">
#         </div>
#     """, unsafe_allow_html=True)

#     st.stop()

# # Configurar interface após seleção
# modo = st.session_state.modo
# titulo = "🚰 Saving de Itens" if modo == 'itens' else "🚽 Saving de Louças"

# st.markdown(f"""
#     <div class="header">
#         <h1>{titulo}</h1>
#         <img src="https://docol65anos.com.br/temp/logo-docol.png" alt="Logo Docol">
#     </div>
# """, unsafe_allow_html=True)

# with st.expander("📁 PASSO 1 - CARREGAR LISTA DE REFERêNCIA", expanded=True):
#     ref_file = st.file_uploader("Arquivo com a coluna de referência", type=["xlsx"])
#     codigos_ref = carregar_codigos_ref(ref_file) if ref_file else []

# with st.expander("📊 PASSO 2 - CARREGAR RELATÓRIO PARA ANÁLISE", expanded=True):
#     main_file = st.file_uploader("Arquivo do relatório principal", type=["xlsx"])

#     col_data1, col_data2 = st.columns(2)
#     with col_data1:
#         mes_input = st.selectbox("📆 Selecione o mês", [
#             "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
#             "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
#         ])
#     with col_data2:
#         ano_input = st.number_input("🗓️ Informe o ano", min_value=2020, max_value=2100, value=datetime.now().year)

# if main_file and codigos_ref:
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
#             if modo == 'itens':
#                 resultado = processar_itens(dados, codigos_ref, centros_sel)
#             else:
#                 resultado = processar_loucas(dados, codigos_ref, centros_sel, ref_file)

#             st.session_state.resultado = resultado

#             if not resultado.empty:
#                 total_valor = resultado['Valor Total Líquido'].sum()
#                 total_quantidade = resultado['Quantidade'].sum()
#                 preco_medio_global = total_valor / total_quantidade if total_quantidade > 0 else 0

#                 exibir_kpis(total_valor, total_quantidade, preco_medio_global)

#                 st.write("### Resultados Consolidados por Material")
#                 resultado_formatado = formatar_dataframe(resultado)
#                 st.dataframe(
#                     resultado_formatado,
#                     height=500,
#                     use_container_width=True,
#                     hide_index=True
#                 )

#                 col1, col2 = st.columns(2)
#                 with col1:
#                     if st.button("📄 Atualizar Planilha Local", use_container_width=True):
#                         try:
#                             salvar_excel_local(st.session_state.resultado, modo, ano_input, mes_input)
#                             st.success(f"Relatório salvo em 'Saving_{modo}_{ano_input}.xlsx', aba '{mes_input}'")
#                         except Exception as e:
#                             st.error(f"Erro ao salvar localmente: {str(e)}")

#                 with col2:
#                     if botao_salvar_sheets():
#                         try:
#                             if 'Data' not in resultado.columns:
#                                 if 'Dt Lanct' in dados.columns:
#                                     resultado['Data'] = pd.to_datetime(
#                                         dados['Dt Lanct'],
#                                         dayfirst=True
#                                     ).dt.strftime('%d/%m/%Y')
#                                 else:
#                                     resultado['Data'] = datetime.now().strftime('%d/%m/%Y')

#                             salvar_dados_sheets(planilha, modo, resultado)
#                             st.success(f"Dados salvos na aba '{modo}' do Google Sheets!")
#                         except Exception as e:
#                             st.error(f"Erro ao salvar: {str(e)}")
#             else:
#                 st.warning("Nenhum item encontrado com os critérios informados!")

#         except Exception as e:
#             st.error(f"Erro no processamento: {str(e)}")


import streamlit as st
import gspread 
import pandas as pd
from datetime import datetime
from openpyxl import load_workbook
from pathlib import Path
import os

# Dicionário de meses embutido
MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

st.set_page_config(page_title="Saving Docol Consolidado", page_icon="🚽", layout="wide")

from Funções.processamento_de_dados import processar_itens, processar_loucas
from Funções.manipulação_de_arquivos import carregar_dados, carregar_codigos_ref
from Funções.formatação import formatar_dataframe
from Componentes.cabeçalho import exibir_header
from Componentes.botões import exibir_botao_voltar, criar_botao_padrao
from Componentes.kpi import exibir_kpis
from Estilo.customizar_estilos import carregar_estilos
from Funções.integração_sheets import autenticar_google_sheets, salvar_dados_sheets
from Funções.indicadores_economicos import coletar_indicadores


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


client, planilha = autenticar_google_sheets()
carregar_estilos()
exibir_header()
exibir_botao_voltar()

if 'modo' not in st.session_state:
    st.session_state.modo = "padrão"
    st.session_state.resultado = pd.DataFrame()

# Tela de seleção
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


with st.expander("📁 PASSO 1 - CARREGAR LISTA DE REFERÊNCIA", expanded=True):
    ref_file = st.file_uploader("Arquivo com a coluna de referência", type=["xlsx"])
    codigos_ref = carregar_codigos_ref(ref_file) if ref_file else []

with st.expander("📊 PASSO 2 - CARREGAR RELATÓRIO PARA ANÁLISE", expanded=True):
    main_file = st.file_uploader("Arquivo do relatório principal", type=["xlsx"])

    col_data1, col_data2 = st.columns(2)
    with col_data1:
        mes_input = st.selectbox("📆 Selecione o mês", list(MESES_MAP.keys()))
    with col_data2:
        ano_input = st.number_input("🗓️ Informe o ano", min_value=2020, max_value=2100, value=datetime.now().year)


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
            if modo == 'itens':
                resultado = processar_itens(dados, codigos_ref, centros_sel)
            else:
                resultado = processar_loucas(dados, codigos_ref, centros_sel, ref_file)

            st.session_state.resultado = resultado

            if not resultado.empty:
                total_valor = resultado['Valor Total Líquido'].sum()
                total_quantidade = resultado['Quantidade'].sum()
                preco_medio_global = total_valor / total_quantidade if total_quantidade > 0 else 0

                exibir_kpis(total_valor, total_quantidade, preco_medio_global)

                st.write("### Resultados Consolidados por Material")
                resultado_formatado = formatar_dataframe(resultado)
                st.dataframe(
                    resultado_formatado,
                    height=500,
                    use_container_width=True,
                    hide_index=True
                )

                
                mes_sigla = MESES_MAP[mes_input]
                df_indicadores = coletar_indicadores(ano_input, mes_sigla)

                col1, col2 = st.columns(2)

                with col1:
                    if criar_botao_padrao("Salvar Local", "📄", "local_button"):
                        try:
                            salvar_excel_local(resultado, modo, ano_input, mes_input)
                            with pd.ExcelWriter(f"Saving_{modo.replace('ç', 'c')}_{ano_input}.xlsx", engine='openpyxl', mode='a') as writer:
                                df_indicadores.to_excel(writer, sheet_name="indicadores", index=False)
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

                            try:
                                try:
                                    aba_indicadores = planilha.worksheet("indicadores")
                                except gspread.exceptions.WorksheetNotFound:
                                    aba_indicadores = planilha.add_worksheet(title="Indicadores", rows="100", cols="20")
                                    aba_indicadores.append_row(df_indicadores.columns.tolist())
                                aba_indicadores.append_rows(df_indicadores.values.tolist())
                            except Exception as e:
                                st.warning(f"Erro ao salvar indicadores no Google Sheets: {str(e)}")

                            st.success(f"Relatório e indicadores salvos com sucesso no Google Sheets!")
                        except Exception as e:
                            st.error(f"Erro ao salvar: {str(e)}")
            else:
                st.warning("Nenhum item encontrado com os critérios informados!")

        except Exception as e:
            st.error(f"Erro no processamento: {str(e)}")

