import pandas as pd
import streamlit as st
import io
import locale
from streamlit_extras.stylable_container import stylable_container

# Inicializa a chave "modo" caso não exista
if "modo" not in st.session_state:
    st.session_state.modo = "padrão"  # Defina um valor padrão apropriado

# Configuração do locale para formatação de números
try:
    locale.setlocale(locale.LC_ALL, 'pt_BR.UTF-8')
except locale.Error:
    locale.setlocale(locale.LC_ALL, 'Portuguese_Brazil.1252')

# URLs das imagens e logo
LOGO_DOCOL = "https://docol65anos.com.br/temp/logo-docol.png"

# Configuração da página
st.set_page_config(page_title="Saving Docol Consolidado", page_icon="🛁", layout="wide")

# CSS personalizado para os botões
st.markdown(f"""
    <style>
        /* Estilos originais (que você gostou) com ajuste de fonte */
        div.stButton > button:first-child {{
            padding: 25px;
            font-size: 28px !important;  /* Aumentado */
            width: 100%;
            height: 100px;
            margin: 10px 0;
            border: 2px solid #01a9e0;
            border-radius: 15px;
            background: white;
            color: #01a9e0;
            transition: all 0.3s;
        }}
        
        div.stButton > button:first-child:hover {{
            background: #01a9e0;
            color: white !important;
            transform: scale(1.05);
            font-size: 28px !important;  /* Mantido igual para consistência */
        }}
        
        /* Botão voltar com fonte maior */
        div.stButton > button[kind="secondary"] {{
            padding: 12px 25px;
            font-size: 22px !important;  /* Aumentado */
            margin: 10px 0;
        }}
        
        /* Ajuste para os ícones/emoji */
        button div p {{
            font-size: 34px !important;  /* Tamanho dos ícones */
            margin-bottom: 8px !important;

         /* Estilo para o botão de download */
        div.stDownloadButton > button {{
            font-size: 28px !important;
            padding: 25px !important;
            border: 2px solid #01a9e0 !important;
            border-radius: 15px !important;
            background: white !important;
            color: #01a9e0 !important;
            transition: all 0.3s !important;
        }}
        
        div.stDownloadButton > button:hover {{
            background: #01a9e0 !important;
            color: white !important;
            transform: scale(1.05);
        }}
        
        /* Ajuste do emoji no botão download */
        div.stDownloadButton button div p {{
            font-size: 34px !important;
            margin-bottom: 8px !important;
        }}
    </style>
""", unsafe_allow_html=True)

# Botão de voltar ao menu
if 'modo' in st.session_state:
    if st.button("← Voltar ao Menu", key="voltar"):
        st.session_state.clear()
        st.rerun()

# Função para formatar o DataFrame
def formatar_dataframe(df):
    df_formatado = df.copy()
    
    colunas_numericas = {
        'Valor Total Líquido': '%.2f',
        'Quantidade': '%d',
        'preço nitário sem imposto': '%.2f'
    }
    
    for coluna, formato in colunas_numericas.items():
        if coluna in df_formatado.columns:
            try:
                df_formatado[coluna] = pd.to_numeric(df_formatado[coluna], errors='coerce')
                df_formatado[coluna] = df_formatado[coluna].apply(
                    lambda x: locale.format_string(formato, x, grouping=True) if pd.notnull(x) else ''
                )
            except Exception as e:
                st.error(f"Erro ao formatar coluna {coluna}: {str(e)}")
    
    return df_formatado

# Função para baixar o CSV
def download_csv(dados):
    buffer = io.StringIO()
    dados.to_csv(buffer, index=False, sep=';', decimal=',', encoding='utf-8')
    buffer.seek(0)
    
    # Novo botão estilizado com emoji
    st.download_button(
        label="📥 Baixar Relatório Processado",  # Emoji adicionado
        data=buffer.getvalue().encode('utf-8'),
        file_name="relatorio_processado.csv",
        mime="text/csv",
        use_container_width=True,  # Para ocupar toda a largura
        key="download_button"
    )

def formatar_dataframe(df):
    df_formatado = df.copy()
    
    # Definir colunas e formatos
    colunas_numericas = {
        'Preço unitário': '%.2f',
        'Valor Total': '%.2f',
        'Valor Total Líquido': '%.2f',
        'Quantidade': '%d',
        'preço unitário sem imposto': '%.2f',
        'Valor do PIS': '%.2f',
        'Valor da COFINS': '%.2f', 
        'Valor ICMS': '%.2f'
    }
    
    for coluna, formato in colunas_numericas.items():
        if coluna in df_formatado.columns:
            try:
                # Converter para numérico
                df_formatado[coluna] = pd.to_numeric(df_formatado[coluna], errors='coerce')
                
                # Aplicar formatação brasileira
                df_formatado[coluna] = df_formatado[coluna].apply(
                    lambda x: locale.format_string(formato, x, grouping=True) if pd.notnull(x) else ''
                )
            except Exception as e:
                st.error(f"Erro ao formatar coluna {coluna}: {str(e)}")
    
    return df_formatado

# Função para carregar dados do arquivo
def carregar_dados(arquivo):
    try:
        if arquivo is None:
            return pd.DataFrame()
        dados = pd.read_excel(arquivo, dtype={'Material': str}, keep_default_na=False)
        for col in ['Material', 'Centro']:
            if col not in dados.columns:
                st.error(f"Coluna obrigatória não encontrada: {col}")
                return pd.DataFrame()
        return dados
    except Exception as e:
        st.error(f"Erro ao carregar arquivo: {str(e)}")
        return pd.DataFrame()

# Função para carregar códigos de referência
def carregar_codigos_ref(arquivo):
    try:
        if arquivo is None:
            return []
        df = pd.read_excel(arquivo, dtype=str)
        df.columns = df.columns.str.strip().str.lower().str.replace('[^a-z0-9_]', '', regex=True)
        col_ref = next((col for col in df.columns if 'itensref' in col), None)
        if not col_ref:
            st.error("Coluna 'Itens Ref' não encontrada!")
            st.write("Colunas disponíveis:", df.columns.tolist())
            return []
        codigos = (
            df[col_ref]
            .astype(str)
            .str.strip()
            .str.replace(r'\D+', '', regex=True)
            .str.lstrip('0')
        )
        codigos = codigos[(codigos != '') & (codigos != 'nan')]  # Remove inválidos
        codigos_validos = codigos[codigos.str.isdigit()].astype(int).unique()
        st.success(f"✅ {len(codigos_validos)} códigos válidos carregados!")
        st.write("Amostra de códigos:", codigos_validos[:10])  # Debug
        return codigos_validos.tolist()
    except Exception as e:
        st.error(f"Erro ao processar códigos: {str(e)}")
        return []

# Função para processar dados de itens
def processar_itens(dados, codigos_ref, centros_selecionados):
    try:
        dados_filtrados = dados.copy()

        # Processar Centro
        dados_filtrados['Centro'] = dados_filtrados['Centro'].astype(str).str.strip()
        centros_selecionados = [str(c).strip() for c in centros_selecionados]

        # Processar Material
        dados_filtrados['Material'] = (
            dados_filtrados['Material']
            .astype(str)
            .str.strip()
            .str.replace(r'\D+', '', regex=True)
            .str.lstrip('0')
        )
        dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]
        dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]
        dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)

        # 1. Filtrar Código do IVA (se existir)
        if 'Código do IVA' in dados_filtrados.columns:
            st.write("Total de linhas antes do filtro IVA:", len(dados_filtrados))  # Debug
            
            # Filtrar linhas onde o código IVA NÃO começa com F
            filtro_iva = ~dados_filtrados['Código do IVA'].astype(str).str.startswith('F')
            dados_filtrados = dados_filtrados[filtro_iva]
            
            st.write("Linhas após filtro IVA:", len(dados_filtrados))  # Debug
        else:
            st.warning("Coluna 'Código do IVA' não encontrada - filtro não aplicado")

        # Verificar se ainda há dados após o filtro
        if dados_filtrados.empty:
            st.warning("Nenhum item encontrado após aplicar os filtros.")
            return pd.DataFrame()
        
        # Garantir que 'Quantidade' e 'Preço unitário' sejam numéricos
        dados_filtrados['Quantidade'] = pd.to_numeric(dados_filtrados['Quantidade'], errors='coerce')
        dados_filtrados['Preço unitário'] = pd.to_numeric(dados_filtrados['Preço unitário'], errors='coerce')

         # 2. Converter Unidade de Medida
        required_cols = ['Unidade de medida', 'Preço unitário', 'Quantidade']
        if all(col in dados_filtrados.columns for col in required_cols):
            # Máscaras para MIL/MI e CT
            mask_mil = dados_filtrados['Unidade de medida'].isin(['MIL', 'MI'])
            mask_ct = dados_filtrados['Unidade de medida'] == 'CT'
            
            # Conversão para MIL/MI (fator 1000)
            dados_filtrados.loc[mask_mil, 'Preço unitário'] /= 1000
            dados_filtrados.loc[mask_mil, 'Quantidade'] *= 1000

            # Conversão para CT (fator 100)
            dados_filtrados.loc[mask_ct, 'Preço unitário'] /= 100
            dados_filtrados.loc[mask_ct, 'Quantidade'] *= 100
            
        else:
            missing = [col for col in required_cols if col not in dados_filtrados.columns]
            if missing:
                st.warning(f"Colunas necessárias para ajuste de unidade não encontradas: {missing}")
        
        # 3. Criar Coluna Valor Total
        dados_filtrados['Valor Total'] = dados_filtrados['Quantidade'] * dados_filtrados['Preço unitário']

        # 4. Criar Coluna Valor Total Líquido (antes de agrupar)
        impostos = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
        for imp in impostos:
            if imp not in dados_filtrados.columns:
                dados_filtrados[imp] = 0.0  # Define como 0 se a coluna não existir

        dados_filtrados['Valor Total Líquido'] = dados_filtrados['Valor Total'] - dados_filtrados[impostos].sum(axis=1)

        # 5. Processar Grupos 10 e 21 (agora com valores líquidos)
        dados_filtrados['Grupo'] = dados_filtrados['Material'].astype(str).str[:2]  # Extrai os dois primeiros dígitos
        dados_filtrados['Código Restante'] = dados_filtrados['Material'].astype(str).str[2:]  # Extrai o restante do código
        dados_filtrados['Chave'] = dados_filtrados['N° da Nota'].astype(str) + '_' + dados_filtrados['Código Restante']

        # Separar grupos 10 e 21
        grupo_10 = dados_filtrados[dados_filtrados['Grupo'] == '10'].copy()
        grupo_21 = dados_filtrados[dados_filtrados['Grupo'] == '21'].copy()

        if not grupo_21.empty:
            soma_21 = grupo_21.groupby('Chave')['Valor Total Líquido'].sum().reset_index(name='Soma_21')
            grupo_10 = grupo_10.merge(soma_21, on='Chave', how='left')
            grupo_10['Valor Total Líquido'] += grupo_10['Soma_21'].fillna(0)
            grupo_10.drop(columns=['Soma_21'], inplace=True)

            # Excluir chaves dos grupos 10 e 21 originais para evitar duplicação
            mask_remaining = ~dados_filtrados['Chave'].isin(grupo_21['Chave']) & ~dados_filtrados['Chave'].isin(grupo_10['Chave'])
            remaining_data = dados_filtrados[mask_remaining]
            
            dados_filtrados = pd.concat([grupo_10, remaining_data], ignore_index=True)

        # 6. Calcular Preço Unitário Sem Imposto
        dados_filtrados['preço unitário sem imposto'] = dados_filtrados['Valor Total Líquido'] / dados_filtrados['Quantidade']
        # 7. Processar Material
        dados_filtrados['Material'] = (
            dados_filtrados['Material']
            .astype(str)
            .str.strip()
            .str.replace(r'\D+', '', regex=True)  # Remove caracteres não numéricos
            .str.lstrip('0')  # Remove zeros à esquerda
        )
        dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]  # Remove valores vazios ou 'nan'
        dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]  # Mantém apenas valores numéricos
        dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)  # Converte para inteiro

        # Aplicar Filtros
        st.write("Total de linhas antes dos filtros:", len(dados_filtrados))  # Debug
        filtro_centros = dados_filtrados['Centro'].isin(centros_selecionados)
        st.write(f"Linhas após filtro de centros ({len(centros_selecionados)}):", filtro_centros.sum())  # Debug
        filtro_material = dados_filtrados['Material'].isin(codigos_ref)
        st.write(f"Linhas após filtro de material ({len(codigos_ref)}):", filtro_material.sum())  # Debug
        dados_filtrados = dados_filtrados[filtro_centros & filtro_material]
        st.write("Total de linhas após filtros:", len(dados_filtrados))  # Debug

        # Se não houver dados após os filtros, retornar DataFrame vazio
        if dados_filtrados.empty:
            st.warning("Nenhum item encontrado após aplicar os filtros.")
            return pd.DataFrame()

        # Verificar se ainda há dados após o filtro
        if dados_filtrados.empty:
            st.warning("Nenhum item encontrado após aplicar os filtros.")
            return pd.DataFrame()

        consolidated = dados_filtrados.groupby(['Material', 'Descrição do item']).agg(
            Valor_Total=('Valor Total Líquido', 'sum'),
            Quantidade_Total=('Quantidade', 'sum')
        ).reset_index()

        # Calcular preço médio ponderado
        consolidated['preço unitário sem imposto'] = consolidated['Valor_Total'] / consolidated['Quantidade_Total']
        
        # Renomear colunas
        consolidated = consolidated.rename(columns={
            'Valor_Total': 'Valor Total Líquido',
            'Quantidade_Total': 'Quantidade'
        })

        # Ordenar por maior valor total
        consolidated = consolidated.sort_values(by='Valor Total Líquido', ascending=False)

        return consolidated.round(2)

    except Exception as e:
        st.error(f"Erro no processamento: {str(e)}")
        return pd.DataFrame()

# Função para processar dados de louças
def processar_loucas(dados, codigos_ref, centros_selecionados):
    try:
        dados_filtrados = dados.copy()

        # Processar Centro
        dados_filtrados['Centro'] = dados_filtrados['Centro'].astype(str).str.strip()
        centros_selecionados = [str(c).strip() for c in centros_selecionados]

        # Processar Material
        dados_filtrados['Material'] = (
            dados_filtrados['Material']
            .astype(str)
            .str.strip()
            .str.replace(r'\D+', '', regex=True)
            .str.lstrip('0')
        )
        dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]
        dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]
        dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)

        # 1. Filtrar Código do IVA (se existir)
        if 'Código do IVA' in dados_filtrados.columns:
            st.write("Total de linhas antes do filtro IVA:", len(dados_filtrados))  # Debug
            
            # Filtrar linhas onde o código IVA NÃO começa com F
            filtro_iva = ~dados_filtrados['Código do IVA'].astype(str).str.startswith('F')
            dados_filtrados = dados_filtrados[filtro_iva]
            
            st.write("Linhas após filtro IVA:", len(dados_filtrados))  # Debug
        else:
            st.warning("Coluna 'Código do IVA' não encontrada - filtro não aplicado")

        # Verificar se ainda há dados após o filtro
        if dados_filtrados.empty:
            st.warning("Nenhum item encontrado após aplicar os filtros.")
            return pd.DataFrame()
        
        # Garantir que 'Quantidade' e 'Preço unitário' sejam numéricos
        dados_filtrados['Quantidade'] = pd.to_numeric(dados_filtrados['Quantidade'], errors='coerce')
        dados_filtrados['Preço unitário'] = pd.to_numeric(dados_filtrados['Preço unitário'], errors='coerce')

         # 2. Converter Unidade de Medida
        required_cols = ['Unidade de medida', 'Preço unitário', 'Quantidade']
        if all(col in dados_filtrados.columns for col in required_cols):
            # Máscaras para MIL/MI e CT
            mask_mil = dados_filtrados['Unidade de medida'].isin(['MIL', 'MI'])
            mask_ct = dados_filtrados['Unidade de medida'] == 'CT'
            
            # Conversão para MIL/MI (fator 1000)
            dados_filtrados.loc[mask_mil, 'Preço unitário'] /= 1000
            dados_filtrados.loc[mask_mil, 'Quantidade'] *= 1000

            # Conversão para CT (fator 100)
            dados_filtrados.loc[mask_ct, 'Preço unitário'] /= 100
            dados_filtrados.loc[mask_ct, 'Quantidade'] *= 100
            
        else:
            missing = [col for col in required_cols if col not in dados_filtrados.columns]
            if missing:
                st.warning(f"Colunas necessárias para ajuste de unidade não encontradas: {missing}")
        
        # 3. Criar Coluna Valor Total
        dados_filtrados['Valor Total'] = dados_filtrados['Quantidade'] * dados_filtrados['Preço unitário']

        # 4. Criar Coluna Valor Total Líquido (antes de agrupar)
        impostos = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
        for imp in impostos:
            if imp not in dados_filtrados.columns:
                dados_filtrados[imp] = 0.0  # Define como 0 se a coluna não existir

        dados_filtrados['Valor Total Líquido'] = dados_filtrados['Valor Total'] - dados_filtrados[impostos].sum(axis=1)

        # 5. Processar Grupos 10 e 21 (agora com valores líquidos)
        dados_filtrados['Grupo'] = dados_filtrados['Material'].astype(str).str[:2]  # Extrai os dois primeiros dígitos
        dados_filtrados['Código Restante'] = dados_filtrados['Material'].astype(str).str[2:]  # Extrai o restante do código
        dados_filtrados['Chave'] = dados_filtrados['N° da Nota'].astype(str) + '_' + dados_filtrados['Código Restante']

        # Separar grupos 10 e 21
        grupo_10 = dados_filtrados[dados_filtrados['Grupo'] == '10'].copy()
        grupo_21 = dados_filtrados[dados_filtrados['Grupo'] == '21'].copy()

        if not grupo_21.empty:
            soma_21 = grupo_21.groupby('Chave')['Valor Total Líquido'].sum().reset_index(name='Soma_21')
            grupo_10 = grupo_10.merge(soma_21, on='Chave', how='left')
            grupo_10['Valor Total Líquido'] += grupo_10['Soma_21'].fillna(0)
            grupo_10.drop(columns=['Soma_21'], inplace=True)

            # Excluir chaves dos grupos 10 e 21 originais para evitar duplicação
            mask_remaining = dados_filtrados['Chave'].isin(grupo_21['Chave']) & ~dados_filtrados['Chave'].isin(grupo_10['Chave'])
            remaining_data = dados_filtrados[mask_remaining]
            
            dados_filtrados = pd.concat([grupo_10, remaining_data], ignore_index=True)

        # 6. Calcular Preço Unitário Sem Imposto
        dados_filtrados['preço unitário sem imposto'] = dados_filtrados['Valor Total Líquido'] / dados_filtrados['Quantidade']
        # 7. Processar Material
        dados_filtrados['Material'] = (
            dados_filtrados['Material']
            .astype(str)
            .str.strip()
            .str.replace(r'\D+', '', regex=True)  # Remove caracteres não numéricos
            .str.lstrip('0')  # Remove zeros à esquerda
        )
        dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]  # Remove valores vazios ou 'nan'
        dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]  # Mantém apenas valores numéricos
        dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)  # Converte para inteiro

        # Aplicar Filtros
        st.write("Total de linhas antes dos filtros:", len(dados_filtrados))  # Debug
        filtro_centros = dados_filtrados['Centro'].isin(centros_selecionados)
        st.write(f"Linhas após filtro de centros ({len(centros_selecionados)}):", filtro_centros.sum())  # Debug
        filtro_material = dados_filtrados['Material'].isin(codigos_ref)
        st.write(f"Linhas após filtro de material ({len(codigos_ref)}):", filtro_material.sum())  # Debug
        dados_filtrados = dados_filtrados[filtro_centros & filtro_material]
        st.write("Total de linhas após filtros:", len(dados_filtrados))  # Debug

        # Se não houver dados após os filtros, retornar DataFrame vazio
        if dados_filtrados.empty:
            st.warning("Nenhum item encontrado após aplicar os filtros.")
            return pd.DataFrame()

        # Verificar se ainda há dados após o filtro
        if dados_filtrados.empty:
            st.warning("Nenhum item encontrado após aplicar os filtros.")
            return pd.DataFrame()

        consolidated = dados_filtrados.groupby(['Material', 'Descrição do item']).agg(
            Valor_Total=('Valor Total Líquido', 'sum'),
            Quantidade_Total=('Quantidade', 'sum')
        ).reset_index()

        # Calcular preço médio ponderado
        consolidated['preço unitário sem imposto'] = consolidated['Valor_Total'] / consolidated['Quantidade_Total']
        
        # Renomear colunas
        consolidated = consolidated.rename(columns={
            'Valor_Total': 'Valor Total Líquido',
            'Quantidade_Total': 'Quantidade'
        })

        # Ordenar por maior valor total
        consolidated = consolidated.sort_values(by='Valor Total Líquido', ascending=False)

        return consolidated.round(2)

    except Exception as e:
        st.error(f"Erro no processamento: {str(e)}")
        return pd.DataFrame()

# Função para processar dados de louças
# def processar_loucas(dados, codigos_ref, centros_selecionados):
    try:
        dados_filtrados = dados.copy()

        # Depuração: Verificar colunas disponíveis
        st.write("Colunas disponíveis no arquivo:", dados_filtrados.columns.tolist())

        # Processar Centro
        dados_filtrados['Centro'] = dados_filtrados['Centro'].astype(str).str.strip()
        centros_selecionados = [str(c).strip() for c in centros_selecionados]

        # Depuração: Verificar centros selecionados e valores únicos na coluna 'Centro'
        st.write("Centros selecionados:", centros_selecionados)
        st.write("Valores únicos na coluna 'Centro':", dados_filtrados['Centro'].unique())

        # Processar Material
        dados_filtrados['Material'] = (
            dados_filtrados['Material']
            .astype(str)
            .str.strip()
            .str.replace(r'\D+', '', regex=True)
            .str.lstrip('0')
        )
        dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]
        dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]
        dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)

        # 1. Filtrar Código do IVA (se existir)
        if 'Código do IVA' in dados_filtrados.columns:
            st.write("Total de linhas antes do filtro IVA:", len(dados_filtrados))  # Debug
            
            # Filtrar linhas onde o código IVA NÃO começa com F
            filtro_iva = ~dados_filtrados['Código do IVA'].astype(str).str.startswith('F')
            dados_filtrados = dados_filtrados[filtro_iva]
            
            st.write("Linhas após filtro IVA:", len(dados_filtrados))  # Debug
        else:
            st.warning("Coluna 'Código do IVA' não encontrada - filtro não aplicado")

        # Verificar se ainda há dados após o filtro
        if dados_filtrados.empty:
            st.warning("Nenhum item encontrado após aplicar os filtros.")
            return pd.DataFrame()
        
        # Garantir que 'Quantidade' e 'Preço unitário' sejam numéricos
        dados_filtrados['Quantidade'] = pd.to_numeric(dados_filtrados['Quantidade'], errors='coerce')
        dados_filtrados['Preço unitário'] = pd.to_numeric(dados_filtrados['Preço unitário'], errors='coerce')

        
         # 2. Converter Unidade de Medida
        required_cols = ['Unidade de medida', 'Preço unitário', 'Quantidade']
        if all(col in dados_filtrados.columns for col in required_cols):
            # Máscaras para MIL/MI e CT
            mask_mil = dados_filtrados['Unidade de medida'].isin(['MIL', 'MI'])
            mask_ct = dados_filtrados['Unidade de medida'] == 'CT'
            
            # Conversão para MIL/MI (fator 1000)
            dados_filtrados.loc[mask_mil, 'Preço unitário'] /= 1000
            dados_filtrados.loc[mask_mil, 'Quantidade'] *= 1000

            # Conversão para CT (fator 100)
            dados_filtrados.loc[mask_ct, 'Preço unitário'] /= 100
            dados_filtrados.loc[mask_ct, 'Quantidade'] *= 100
            
        else:
            missing = [col for col in required_cols if col not in dados_filtrados.columns]
            if missing:
                st.warning(f"Colunas necessárias para ajuste de unidade não encontradas: {missing}")
        
        # 3. Criar Coluna Valor Total
        dados_filtrados['Valor Total'] = dados_filtrados['Quantidade'] * dados_filtrados['Preço unitário']

        # 4. Criar Coluna Valor Total Líquido (antes de agrupar)
        impostos = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
        for imp in impostos:
            if imp not in dados_filtrados.columns:
                dados_filtrados[imp] = 0.0  # Define como 0 se a coluna não existir

        dados_filtrados['Valor Total Líquido'] = dados_filtrados['Valor Total'] - dados_filtrados[impostos].sum(axis=1)

        # 5. Processar Grupos 10 e 21 (agora com valores líquidos)
        dados_filtrados['Grupo'] = dados_filtrados['Material'].astype(str).str[:2]  # Extrai os dois primeiros dígitos
        dados_filtrados['Código Restante'] = dados_filtrados['Material'].astype(str).str[2:]  # Extrai o restante do código
        dados_filtrados['Chave'] = dados_filtrados['N° da Nota'].astype(str) + '_' + dados_filtrados['Código Restante']

        # Separar grupos 10 e 21
        grupo_10 = dados_filtrados[dados_filtrados['Grupo'] == '10'].copy()
        grupo_21 = dados_filtrados[dados_filtrados['Grupo'] == '21'].copy()

        # Depuração: Verificar quantidades nos grupos
        st.write(f"🔹 Linhas no Grupo 10: {len(grupo_10)}")
        st.write(f"🔹 Linhas no Grupo 21: {len(grupo_21)}")

        st.write("📌 **Tipos das colunas 'Chave':**")
        st.write("Grupo 10:", grupo_10['Chave'].dtype)
        st.write("Grupo 21:", grupo_21['Chave'].dtype)

        # Depuração: Filtrar item específico para análise
        debug_item = '000683532_001073000'
        st.write("📌 **Antes da soma, valores do item específico:**")
        st.dataframe(grupo_10[grupo_10['Chave'] == debug_item][['Material', 'Valor Total Líquido']])
        st.dataframe(grupo_21[grupo_21['Chave'] == debug_item][['Material', 'Valor Total Líquido']])

        chaves_10 = set(grupo_10['Chave'].unique())
        chaves_21 = set(grupo_21['Chave'].unique())

        chaves_comuns = chaves_10.intersection(chaves_21)

        st.write(f"🔹 **Total de Chaves no Grupo 10:** {len(chaves_10)}")
        st.write(f"🔹 **Total de Chaves no Grupo 21:** {len(chaves_21)}")
        st.write(f"✅ **Chaves em Comum:** {len(chaves_comuns)}")

        if not grupo_21.empty:
            soma_21 = grupo_21.groupby('Chave')['Valor Total Líquido'].sum().reset_index(name='Soma_21')
            grupo_10 = grupo_10.merge(soma_21, on='Chave', how='left')
            grupo_10['Valor Total Líquido'] += grupo_10['Soma_21'].fillna(0)
            grupo_10.drop(columns=['Soma_21'], inplace=True)

            # Depuração: Após a soma
            st.write("📌 **Após a soma, valores do item específico:**")
            st.dataframe(grupo_10[grupo_10['Chave'] == debug_item][['Material', 'Valor Total Líquido']])

            # Excluir chaves dos grupos 10 e 21 originais para evitar duplicação
            mask_remaining = ~dados_filtrados['Chave'].isin(grupo_21['Chave']) & ~dados_filtrados['Chave'].isin(grupo_10['Chave'])
            remaining_data = dados_filtrados[mask_remaining]
            
            dados_filtrados = pd.concat([grupo_10, remaining_data], ignore_index=True)

        # 6. Calcular Preço Unitário Sem Imposto
        dados_filtrados['preço unitário sem imposto'] = dados_filtrados['Valor Total Líquido'] / dados_filtrados['Quantidade']
        # 7. Processar Material
        dados_filtrados['Material'] = (
            dados_filtrados['Material']
            .astype(str)
            .str.strip()
            .str.replace(r'\D+', '', regex=True)  # Remove caracteres não numéricos
            .str.lstrip('0')  # Remove zeros à esquerda
        )
        dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]  # Remove valores vazios ou 'nan'
        dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]  # Mantém apenas valores numéricos
        dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)  # Converte para inteiro

        # Depuração: Verificar materiais após processamento
        st.write("Materiais após processamento:", dados_filtrados['Material'].unique())

        # Aplicar Filtros
        st.write("Total de linhas antes dos filtros:", len(dados_filtrados))  # Debug
        filtro_centros = dados_filtrados['Centro'].isin(centros_selecionados)
        st.write(f"Linhas após filtro de centros ({len(centros_selecionados)}):", filtro_centros.sum())  # Debug
        filtro_material = dados_filtrados['Material'].isin(codigos_ref)
        st.write(f"Linhas após filtro de material ({len(codigos_ref)}):", filtro_material.sum())  # Debug
        dados_filtrados = dados_filtrados[filtro_centros & filtro_material]
        st.write("Total de linhas após filtros:", len(dados_filtrados))  # Debug

        # Se não houver dados após os filtros, retornar DataFrame vazio
        if dados_filtrados.empty:
            st.warning("Nenhum item encontrado após aplicar os filtros.")
            return pd.DataFrame()

        # Verificar se ainda há dados após o filtro
        if dados_filtrados.empty:
            st.warning("Nenhum item encontrado após aplicar os filtros.")
            return pd.DataFrame()

        consolidated = dados_filtrados.groupby(['Material', 'Descrição do item']).agg(
            Valor_Total=('Valor Total Líquido', 'sum'),
            Quantidade_Total=('Quantidade', 'sum')
        ).reset_index()

        # Calcular preço médio ponderado
        consolidated['preço unitário sem imposto'] = consolidated['Valor_Total'] / consolidated['Quantidade_Total']
        
        # Renomear colunas
        consolidated = consolidated.rename(columns={
            'Valor_Total': 'Valor Total Líquido',
            'Quantidade_Total': 'Quantidade'
        })

        # Ordenar por maior valor total
        consolidated = consolidated.sort_values(by='Valor Total Líquido', ascending=False)

        return consolidated.round(2)

    except Exception as e:
        st.error(f"Erro no processamento: {str(e)}")
        return pd.DataFrame()
    
# Tela de seleção inicial
if 'modo' not in st.session_state:
    st.markdown("<h1 style='text-align: center; margin-bottom: 40px;'>Selecione o tipo de Saving</h1>", unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🚰 Saving de Itens", key="itens_button"):
            st.session_state.modo = 'itens'
            st.rerun()
            
    with col2:
        if st.button("🚽 Saving de Louças", key="loucas_button"):
            st.session_state.modo = 'loucas'
            st.rerun()

    # Espaçamento entre os botões
    st.markdown("<div style='margin-top: 50px;'></div>", unsafe_allow_html=True)
    
    # Logo centralizada
    st.markdown(f"""
        <div style="display: flex; justify-content: center; margin-top: 80px;">
            <img src="{LOGO_DOCOL}" style="height: 120px;">
        </div>
    """, unsafe_allow_html=True)
    
    st.stop()

# Configurar interface após seleção
modo = st.session_state.modo
titulo = "🚰 Saving de Itens" if modo == 'itens' else "🚽 Saving de Louças"  # Adicione os emojis

# E atualize o header para usar a variável titulo:
st.markdown(f"""
    <style>
        /* Mantenha todos os estilos anteriores */
    </style>
    <div class="header">
        <h1>{titulo}</h1>  <!-- Título dinâmico aqui -->
        <img src="https://docol65anos.com.br/temp/logo-docol.png" alt="Logo da Empresa">
    </div>
""", unsafe_allow_html=True)


st.markdown(f"""
    <style>
        body {{
            background-color: #FFFFFF;
        }}
        .header {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 5px;
            border-bottom: 2px solid #01a9e0;
            margin-bottom: 20px;
        }}
        .header img {{
            height: 60px;
        }}
        .header h1 {{
            color: #01a9e0;
            font-family: Arial, sans-serif;
            margin: 0;
        }}
        .kpi {{
            text-align: center;
            padding: 20px;
            margin: 10px;
            border-radius: 10px;
            background-color: #f9f9f9;
            border: 1px solid #ddd;
        }}
        .kpi h3 {{
            color: #01a9e0;
            font-size: 30px;
            margin-bottom: 10px;
        }}
        .kpi p {{
            font-size: 26px;
            color: #626366;
            font-weight: bold;
        }}
        .section-title {{
            margin-top: 40px;
            font-size: 28px;
            color: #626366;
            font-weight: bold;
        }}
        .separator {{
            border: 1px solid #ddd;
            margin: 20px 0;
        }}
    </style>
""", unsafe_allow_html=True)

# Fluxo principal da aplicação
with st.expander("📁 PASSO 1 - CARREGAR LISTA DE REFERÊNCIA", expanded=True):
    ref_file = st.file_uploader("Arquivo com a coluna 'Itens Ref'", type=["xlsx"])
    codigos_ref = carregar_codigos_ref(ref_file) if ref_file else []

with st.expander("📊 PASSO 2 - CARREGAR RELATÓRIO PARA ANÁLISE", expanded=True):
    main_file = st.file_uploader("Arquivo do relatório principal", type=["xlsx"])

if main_file and codigos_ref:
    dados = carregar_dados(main_file)
    
    if modo == 'itens':
        centros = dados['Centro'].unique().astype(str)
        centros_sel = st.multiselect("Selecione os centros:", centros, default=centros)
    else:
        centros = dados['Centro'].unique().astype(str)
        centros_sel = st.multiselect("Selecione os centros:", centros, default=centros)

    if not dados.empty:
        try:
            if modo == 'itens':
                resultado = processar_itens(dados, codigos_ref, centros_sel)
            else:
                resultado = processar_loucas(dados, codigos_ref, centros_sel)

            if not resultado.empty:
                # Cálculo dos totais
                total_valor = resultado['Valor Total Líquido'].sum()
                total_quantidade = resultado['Quantidade'].sum()
                preco_medio_global = total_valor / total_quantidade if total_quantidade > 0 else 0

                # KPIs
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.markdown(f"""
                        <div class="kpi">
                            <h3>Valor Total Consolidado</h3>
                            <p>R$ {locale.format_string('%.2f', total_valor, grouping=True)}</p>
                        </div>
                    """, unsafe_allow_html=True)
                
                with col2:
                    st.markdown(f"""
                        <div class="kpi">
                            <h3>Quantidade Total</h3>
                            <p>{locale.format_string('%d', total_quantidade, grouping=True)}</p>
                        </div>
                    """, unsafe_allow_html=True)
                
                with col3:
                    st.markdown(f"""
                        <div class="kpi">
                            <h3>Preço Médio Global</h3>
                            <p>R$ {locale.format_string('%.2f', preco_medio_global, grouping=True)}</p>
                        </div>
                    """, unsafe_allow_html=True)

                # Tabela consolidada
                st.write("### Resultados Consolidados por Material")
                resultado_formatado = formatar_dataframe(resultado)
                st.dataframe(resultado_formatado, height=500, use_container_width=True)

                # Download
                download_csv(resultado)

            else:
                st.warning("Nenhum item encontrado com os critérios informados!")
                
        except Exception as e:
            st.error(f"Erro no processamento: {str(e)}")




#------------------------------------------------
# import pandas as pd
# import streamlit as st

# def processar_itens(dados, codigos_ref, centros_selecionados):
#     try:
#         dados_filtrados = dados.copy()

#         # Processar Centro
#         dados_filtrados['Centro'] = dados_filtrados['Centro'].astype(str).str.strip()
#         centros_selecionados = [str(c).strip() for c in centros_selecionados]

#         # Processar Material
#         dados_filtrados['Material'] = (
#             dados_filtrados['Material']
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)
#             .str.lstrip('0')
#         )
#         dados_filtrados = dados[~dados['Material'].isin(['', 'nan'])] 
#         dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]
#         dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)
#         st.write("Linhas após remover Material vazio:", len(dados_filtrados))

#         # 1. Filtrar Código do IVA (se existir)
#         if 'Código do IVA' in dados_filtrados.columns:
#             st.write("Total de linhas antes do filtro IVA:", len(dados_filtrados))  # Debug
            
#             # Filtrar linhas onde o código IVA NÃO começa com F
#             filtro_iva = dados_filtrados['Código do IVA'].astype(str).str.startswith('F')
#             dados_filtrados = dados_filtrados[filtro_iva]
            
#             st.write("Linhas após filtro IVA:", len(dados_filtrados))  # Debug
#         else:
#             st.warning("Coluna 'Código do IVA' não encontrada - filtro não aplicado")

#         # Verificar se ainda há dados após o filtro
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()
        
#         # Garantir que 'Quantidade' e 'Preço unitário' sejam numéricos
#         dados_filtrados['Quantidade'] = pd.to_numeric(dados_filtrados['Quantidade'], errors='coerce')
#         dados_filtrados['Preço unitário'] = pd.to_numeric(dados_filtrados['Preço unitário'], errors='coerce')

#          # 2. Converter Unidade de Medida
#         required_cols = ['Unidade de medida', 'Preço unitário', 'Quantidade']
#         if all(col in dados_filtrados.columns for col in required_cols):
#             # Máscaras para MIL/MI e CT
#             mask_mil = dados_filtrados['Unidade de medida'].isin(['MIL', 'MI'])
#             mask_ct = dados_filtrados['Unidade de medida'] == 'CT'
            
#             # Conversão para MIL/MI (fator 1000)
#             dados_filtrados.loc[mask_mil, 'Preço unitário'] /= 1000
#             dados_filtrados.loc[mask_mil, 'Quantidade'] *= 1000

#             # Conversão para CT (fator 100)
#             dados_filtrados.loc[mask_ct, 'Preço unitário'] /= 100
#             dados_filtrados.loc[mask_ct, 'Quantidade'] *= 100
            
#         else:
#             missing = [col for col in required_cols if col not in dados_filtrados.columns]
#             if missing:
#                 st.warning(f"Colunas necessárias para ajuste de unidade não encontradas: {missing}")
        
#         # 3. Criar Coluna Valor Total
#         dados_filtrados['Valor Total'] = dados_filtrados['Quantidade'] * dados_filtrados['Preço unitário']

#         # 4. Criar Coluna Valor Total Líquido (antes de agrupar)
#         impostos = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
#         for imp in impostos:
#             if imp not in dados_filtrados.columns:
#                 dados_filtrados[imp] = 0.0  # Define como 0 se a coluna não existir

#         dados_filtrados['Valor Total Líquido'] = dados_filtrados['Valor Total'] - dados_filtrados[impostos].sum(axis=1)

#         # # Atualizar a lista de códigos válidos a partir da coluna "Itens Ref"
#         # codigos_validos = dados['Itens Ref'].dropna().astype(str).str.strip().tolist()

#         # # Atualizar a criação da coluna "Valor de Mercado"
#         # dados_filtrados['Valor de Mercado'] = dados_filtrados.apply(
#         # lambda row: row['Valor Total Líquido'] if row['Material'] in codigos_validos else 0,
#         # axis=1
#         # )


#         # 5. Processar Grupos 10 e 21 (agora com valores líquidos)
#         dados_filtrados['Grupo'] = dados_filtrados['Material'].astype(str).str[:2]  # Extrai os dois primeiros dígitos
#         dados_filtrados['Código Restante'] = dados_filtrados['Material'].astype(str).str[2:]  # Extrai o restante do código
#         dados_filtrados['Chave'] = dados_filtrados['N° da Nota'].astype(str) + '_' + dados_filtrados['Código Restante']

#         # Separar grupos 10 e 21
#         grupo_10 = dados_filtrados[dados_filtrados['Grupo'] == '10'].copy()
#         grupo_21 = dados_filtrados[dados_filtrados['Grupo'] == '21'].copy()

#         if not grupo_21.empty:
#             soma_21 = grupo_21.groupby('Chave')['Valor Total Líquido'].sum().reset_index(name='Soma_21')
#             grupo_10 = grupo_10.merge(soma_21, on='Chave', how='left')
#             grupo_10['Valor Total Líquido'] += grupo_10['Soma_21'].fillna(0)
#             grupo_10.drop(columns=['Soma_21'], inplace=True)

#             # Excluir chaves dos grupos 10 e 21 originais para evitar duplicação
#             mask_remaining = ~dados_filtrados['Chave'].isin(grupo_21['Chave']) & ~dados_filtrados['Chave'].isin(grupo_10['Chave'])
#             remaining_data = dados_filtrados[mask_remaining]
            
#             dados_filtrados = pd.concat([grupo_10, remaining_data], ignore_index=True)

#         # 6. Calcular Preço Unitário Sem Imposto
#         dados_filtrados['Preço Unitário sem Imposto'] = dados_filtrados['Valor Total Líquido'] / dados_filtrados['Quantidade']
#         # 7. Processar Material
#         dados_filtrados['Material'] = (
#             dados_filtrados['Material']
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)  # Remove caracteres não numéricos
#             .str.lstrip('0')  # Remove zeros à esquerda
#         )
#         dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]  # Remove valores vazios ou 'nan'
#         dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]  # Mantém apenas valores numéricos
#         dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)  # Converte para inteiro

#         # Aplicar Filtros
#         st.write("Total de linhas antes dos filtros:", len(dados_filtrados))  # Debug
#         filtro_centros = dados_filtrados['Centro'].isin(centros_selecionados)
#         st.write(f"Linhas após filtro de centros ({len(centros_selecionados)}):", filtro_centros.sum())  # Debug
#         filtro_material = dados_filtrados['Material'].isin(codigos_ref)
#         st.write(f"Linhas após filtro de material ({len(codigos_ref)}):", filtro_material.sum())  # Debug
#         dados_filtrados = dados_filtrados[filtro_centros & filtro_material]
#         st.write("Total de linhas após filtros:", len(dados_filtrados))  # Debug

#         # Se não houver dados após os filtros, retornar DataFrame vazio
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()

#         # Verificar se ainda há dados após o filtro
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()

#         consolidated = dados_filtrados.groupby(['Material', 'Descrição do item']).agg(
#             Valor_Total=('Valor Total Líquido', 'sum'),
#             Quantidade_Total=('Quantidade', 'sum')
#         ).reset_index()

#         # Calcular preço médio ponderado
#         consolidated['Preço Unitário sem Imposto'] = consolidated['Valor_Total'] / consolidated['Quantidade_Total']
        
#         # Renomear colunas
#         consolidated = consolidated.rename(columns={
#             'Valor_Total': 'Valor Total Líquido',
#             'Quantidade_Total': 'Quantidade'
#         })

#         # Ordenar por maior valor total
#         consolidated = consolidated.sort_values(by='Valor Total Líquido', ascending=False)

#         # Extrair mês do nome do arquivo
#         if 'main_file' in st.session_state:
#             nome_arquivo = st.session_state.main_file.name
#             sufixo_mes = nome_arquivo[-7:-4].strip().lower()  # Ex: "abr"

#             mapa_meses = {
#                 "jan": "01", "fev": "02", "mar": "03", "abr": "04",
#                 "mai": "05", "jun": "06", "jul": "07", "ago": "08",
#                 "set": "09", "out": "10", "nov": "11", "dez": "12"
#             }

#             mes_num = mapa_meses.get(sufixo_mes[:3], "00")
#             ano = "2024"  # Pode ser ajustado para detectar do nome se desejar
#             data_referencia = f"{mes_num}/{ano}"

#             consolidated["Data"] = data_referencia
#         else:
#             st.warning("Arquivo principal não identificado – coluna 'Data' não foi criada.")


#         return consolidated.round(2)

#     except Exception as e:
#         st.error(f"Erro no processamento: {str(e)}")
#         return pd.DataFrame()

# # Função para processar dados de louças
# def processar_loucas(dados, codigos_ref, centros_selecionados):
#     try:
#         dados_filtrados = dados.copy()

#         # Processar Centro
#         dados_filtrados['Centro'] = dados_filtrados['Centro'].astype(str).str.strip()
#         centros_selecionados = [str(c).strip() for c in centros_selecionados]

#         # Processar Material
#         dados_filtrados['Material'] = (
#             dados_filtrados['Material']
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)
#             .str.lstrip('0')
#         )
#         dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]
#         dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]
#         dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)

#         # 1. Filtrar Código do IVA (se existir)
#         if 'Código do IVA' in dados_filtrados.columns:
#             st.write("Total de linhas antes do filtro IVA:", len(dados_filtrados))  # Debug
            
#             # Filtrar linhas onde o código IVA NÃO começa com F
#             filtro_iva = dados_filtrados['Código do IVA'].astype(str).str.startswith('F')
#             dados_filtrados = dados_filtrados[filtro_iva]
            
#             st.write("Linhas após filtro IVA:", len(dados_filtrados))  # Debug
#         else:
#             st.warning("Coluna 'Código do IVA' não encontrada - filtro não aplicado")

#         # Verificar se ainda há dados após o filtro
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()
        
#         # Garantir que 'Quantidade' e 'Preço unitário' sejam numéricos
#         dados_filtrados['Quantidade'] = pd.to_numeric(dados_filtrados['Quantidade'], errors='coerce')
#         dados_filtrados['Preço unitário'] = pd.to_numeric(dados_filtrados['Preço unitário'], errors='coerce')

#          # 2. Converter Unidade de Medida
#         required_cols = ['Unidade de medida', 'Preço unitário', 'Quantidade']
#         if all(col in dados_filtrados.columns for col in required_cols):
#             # Máscaras para MIL/MI e CT
#             mask_mil = dados_filtrados['Unidade de medida'].isin(['MIL', 'MI'])
#             mask_ct = dados_filtrados['Unidade de medida'] == 'CT'
            
#             # Conversão para MIL/MI (fator 1000)
#             dados_filtrados.loc[mask_mil, 'Preço unitário'] /= 1000
#             dados_filtrados.loc[mask_mil, 'Quantidade'] *= 1000

#             # Conversão para CT (fator 100)
#             dados_filtrados.loc[mask_ct, 'Preço unitário'] /= 100
#             dados_filtrados.loc[mask_ct, 'Quantidade'] *= 100
            
#         else:
#             missing = [col for col in required_cols if col not in dados_filtrados.columns]
#             if missing:
#                 st.warning(f"Colunas necessárias para ajuste de unidade não encontradas: {missing}")
        
#         # 3. Criar Coluna Valor Total
#         dados_filtrados['Valor Total'] = dados_filtrados['Quantidade'] * dados_filtrados['Preço unitário']

#         # 4. Criar Coluna Valor Total Líquido (antes de agrupar)
#         impostos = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
#         for imp in impostos:
#             if imp not in dados_filtrados.columns:
#                 dados_filtrados[imp] = 0.0  # Define como 0 se a coluna não existir

#         dados_filtrados['Valor Total Líquido'] = dados_filtrados['Valor Total'] - dados_filtrados[impostos].sum(axis=1)

#         # 5. Processar Grupos 10 e 21 (agora com valores líquidos)
#         dados_filtrados['Grupo'] = dados_filtrados['Material'].astype(str).str[:2]  # Extrai os dois primeiros dígitos
#         dados_filtrados['Código Restante'] = dados_filtrados['Material'].astype(str).str[2:]  # Extrai o restante do código
#         dados_filtrados['Chave'] = dados_filtrados['N° da Nota'].astype(str) + '_' + dados_filtrados['Código Restante']

#         # Separar grupos 10 e 21
#         grupo_10 = dados_filtrados[dados_filtrados['Grupo'] == '10'].copy()
#         grupo_21 = dados_filtrados[dados_filtrados['Grupo'] == '21'].copy()

#         if not grupo_21.empty:
#             soma_21 = grupo_21.groupby('Chave')['Valor Total Líquido'].sum().reset_index(name='Soma_21')
#             grupo_10 = grupo_10.merge(soma_21, on='Chave', how='left')
#             grupo_10['Valor Total Líquido'] += grupo_10['Soma_21'].fillna(0)
#             grupo_10.drop(columns=['Soma_21'], inplace=True)

#             # Excluir chaves dos grupos 10 e 21 originais para evitar duplicação
#             mask_remaining = dados_filtrados['Chave'].isin(grupo_21['Chave']) & ~dados_filtrados['Chave'].isin(grupo_10['Chave'])
#             remaining_data = dados_filtrados[mask_remaining]
            
#             dados_filtrados = pd.concat([grupo_10, remaining_data], ignore_index=True)

#         # 6. Calcular Preço Unitário Sem Imposto
#         dados_filtrados['Preço Unitário sem imposto'] = dados_filtrados['Valor Total Líquido'] / dados_filtrados['Quantidade']
#         # 7. Processar Material
#         dados_filtrados['Material'] = (
#             dados_filtrados['Material']
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)  # Remove caracteres não numéricos
#             .str.lstrip('0')  # Remove zeros à esquerda
#         )
#         dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]  # Remove valores vazios ou 'nan'
#         dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]  # Mantém apenas valores numéricos
#         dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)  # Converte para inteiro

#         # Aplicar Filtros
#         st.write("Total de linhas antes dos filtros:", len(dados_filtrados))  # Debug
#         filtro_centros = dados_filtrados['Centro'].isin(centros_selecionados)
#         st.write(f"Linhas após filtro de centros ({len(centros_selecionados)}):", filtro_centros.sum())  # Debug
#         filtro_material = dados_filtrados['Material'].isin(codigos_ref)
#         st.write(f"Linhas após filtro de material ({len(codigos_ref)}):", filtro_material.sum())  # Debug
#         dados_filtrados = dados_filtrados[filtro_centros & filtro_material]
#         st.write("Total de linhas após filtros:", len(dados_filtrados))  # Debug

#         # Se não houver dados após os filtros, retornar DataFrame vazio
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()

#         # Verificar se ainda há dados após o filtro
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()

#         consolidated = dados_filtrados.groupby(['Material', 'Descrição do item']).agg(
#             Valor_Total=('Valor Total Líquido', 'sum'),
#             Quantidade_Total=('Quantidade', 'sum')
#         ).reset_index()

#         # Calcular preço médio ponderado
#         consolidated['Preço Unitário sem imposto'] = consolidated['Valor_Total'] / consolidated['Quantidade_Total']
        
#         # Renomear colunas
#         consolidated = consolidated.rename(columns={
#             'Valor_Total': 'Valor Total Líquido',
#             'Quantidade_Total': 'Quantidade'
#         })

#         # Ordenar por maior valor total
#         consolidated = consolidated.sort_values(by='Valor Total Líquido', ascending=False)

#         return consolidated.round(2)

#     except Exception as e:
#         st.error(f"Erro no processamento: {str(e)}")
#         return pd.DataFrame()

# # Função para processar dados de louças
# # def processar_loucas(dados, codigos_ref, centros_selecionados):
#     try:
#         dados_filtrados = dados.copy()

#         # Depuração: Verificar colunas disponíveis
#         st.write("Colunas disponíveis no arquivo:", dados_filtrados.columns.tolist())

#         # Processar Centro
#         dados_filtrados['Centro'] = dados_filtrados['Centro'].astype(str).str.strip()
#         centros_selecionados = [str(c).strip() for c in centros_selecionados]

#         # Depuração: Verificar centros selecionados e valores únicos na coluna 'Centro'
#         st.write("Centros selecionados:", centros_selecionados)
#         st.write("Valores únicos na coluna 'Centro':", dados_filtrados['Centro'].unique())

#         # Processar Material
#         dados_filtrados['Material'] = (
#             dados_filtrados['Material']
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)
#             .str.lstrip('0')
#         )
#         dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]
#         dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]
#         dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)

#         # 1. Filtrar Código do IVA (se existir)
#         if 'Código do IVA' in dados_filtrados.columns:
#             st.write("Total de linhas antes do filtro IVA:", len(dados_filtrados))  # Debug
            
#             # Filtrar linhas onde o código IVA NÃO começa com F
#             filtro_iva = ~dados_filtrados['Código do IVA'].astype(str).str.startswith('F')
#             dados_filtrados = dados_filtrados[filtro_iva]
            
#             st.write("Linhas após filtro IVA:", len(dados_filtrados))  # Debug
#         else:
#             st.warning("Coluna 'Código do IVA' não encontrada - filtro não aplicado")

#         # Verificar se ainda há dados após o filtro
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()
        
#         # Garantir que 'Quantidade' e 'Preço unitário' sejam numéricos
#         dados_filtrados['Quantidade'] = pd.to_numeric(dados_filtrados['Quantidade'], errors='coerce')
#         dados_filtrados['Preço unitário'] = pd.to_numeric(dados_filtrados['Preço unitário'], errors='coerce')

        
#          # 2. Converter Unidade de Medida
#         required_cols = ['Unidade de medida', 'Preço unitário', 'Quantidade']
#         if all(col in dados_filtrados.columns for col in required_cols):
#             # Máscaras para MIL/MI e CT
#             mask_mil = dados_filtrados['Unidade de medida'].isin(['MIL', 'MI'])
#             mask_ct = dados_filtrados['Unidade de medida'] == 'CT'
            
#             # Conversão para MIL/MI (fator 1000)
#             dados_filtrados.loc[mask_mil, 'Preço unitário'] /= 1000
#             dados_filtrados.loc[mask_mil, 'Quantidade'] *= 1000

#             # Conversão para CT (fator 100)
#             dados_filtrados.loc[mask_ct, 'Preço unitário'] /= 100
#             dados_filtrados.loc[mask_ct, 'Quantidade'] *= 100
            
#         else:
#             missing = [col for col in required_cols if col not in dados_filtrados.columns]
#             if missing:
#                 st.warning(f"Colunas necessárias para ajuste de unidade não encontradas: {missing}")
        
#         # 3. Criar Coluna Valor Total
#         dados_filtrados['Valor Total'] = dados_filtrados['Quantidade'] * dados_filtrados['Preço unitário']

#         # 4. Criar Coluna Valor Total Líquido (antes de agrupar)
#         impostos = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
#         for imp in impostos:
#             if imp not in dados_filtrados.columns:
#                 dados_filtrados[imp] = 0.0  # Define como 0 se a coluna não existir

#         dados_filtrados['Valor Total Líquido'] = dados_filtrados['Valor Total'] - dados_filtrados[impostos].sum(axis=1)

#         # 5. Processar Grupos 10 e 21 (agora com valores líquidos)
#         dados_filtrados['Grupo'] = dados_filtrados['Material'].astype(str).str[:2]  # Extrai os dois primeiros dígitos
#         dados_filtrados['Código Restante'] = dados_filtrados['Material'].astype(str).str[2:]  # Extrai o restante do código
#         dados_filtrados['Chave'] = dados_filtrados['N° da Nota'].astype(str) + '_' + dados_filtrados['Código Restante']

#         # Separar grupos 10 e 21
#         grupo_10 = dados_filtrados[dados_filtrados['Grupo'] == '10'].copy()
#         grupo_21 = dados_filtrados[dados_filtrados['Grupo'] == '21'].copy()

#         # Depuração: Verificar quantidades nos grupos
#         st.write(f"🔹 Linhas no Grupo 10: {len(grupo_10)}")
#         st.write(f"🔹 Linhas no Grupo 21: {len(grupo_21)}")

#         st.write("📌 *Tipos das colunas 'Chave':*")
#         st.write("Grupo 10:", grupo_10['Chave'].dtype)
#         st.write("Grupo 21:", grupo_21['Chave'].dtype)

#         # Depuração: Filtrar item específico para análise
#         debug_item = '000683532_001073000'
#         st.write("📌 *Antes da soma, valores do item específico:*")
#         st.dataframe(grupo_10[grupo_10['Chave'] == debug_item][['Material', 'Valor Total Líquido']])
#         st.dataframe(grupo_21[grupo_21['Chave'] == debug_item][['Material', 'Valor Total Líquido']])

#         chaves_10 = set(grupo_10['Chave'].unique())
#         chaves_21 = set(grupo_21['Chave'].unique())

#         chaves_comuns = chaves_10.intersection(chaves_21)

#         st.write(f"🔹 *Total de Chaves no Grupo 10:* {len(chaves_10)}")
#         st.write(f"🔹 *Total de Chaves no Grupo 21:* {len(chaves_21)}")
#         st.write(f"✅ *Chaves em Comum:* {len(chaves_comuns)}")

#         if not grupo_21.empty:
#             soma_21 = grupo_21.groupby('Chave')['Valor Total Líquido'].sum().reset_index(name='Soma_21')
#             grupo_10 = grupo_10.merge(soma_21, on='Chave', how='left')
#             grupo_10['Valor Total Líquido'] += grupo_10['Soma_21'].fillna(0)
#             grupo_10.drop(columns=['Soma_21'], inplace=True)

#             # Depuração: Após a soma
#             st.write("📌 *Após a soma, valores do item específico:*")
#             st.dataframe(grupo_10[grupo_10['Chave'] == debug_item][['Material', 'Valor Total Líquido']])

#             # Excluir chaves dos grupos 10 e 21 originais para evitar duplicação
#             mask_remaining = ~dados_filtrados['Chave'].isin(grupo_21['Chave']) & ~dados_filtrados['Chave'].isin(grupo_10['Chave'])
#             remaining_data = dados_filtrados[mask_remaining]
            
#             dados_filtrados = pd.concat([grupo_10, remaining_data], ignore_index=True)

#         # 6. Calcular Preço Unitário Sem Imposto
#         dados_filtrados['preço unitário sem imposto'] = dados_filtrados['Valor Total Líquido'] / dados_filtrados['Quantidade']
#         # 7. Processar Material
#         dados_filtrados['Material'] = (
#             dados_filtrados['Material']
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)  # Remove caracteres não numéricos
#             .str.lstrip('0')  # Remove zeros à esquerda
#         )
#         dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]  # Remove valores vazios ou 'nan'
#         dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]  # Mantém apenas valores numéricos
#         dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)  # Converte para inteiro

#         # Depuração: Verificar materiais após processamento
#         st.write("Materiais após processamento:", dados_filtrados['Material'].unique())

#         # Aplicar Filtros
#         st.write("Total de linhas antes dos filtros:", len(dados_filtrados))  # Debug
#         filtro_centros = dados_filtrados['Centro'].isin(centros_selecionados)
#         st.write(f"Linhas após filtro de centros ({len(centros_selecionados)}):", filtro_centros.sum())  # Debug
#         filtro_material = dados_filtrados['Material'].isin(codigos_ref)
#         st.write(f"Linhas após filtro de material ({len(codigos_ref)}):", filtro_material.sum())  # Debug
#         dados_filtrados = dados_filtrados[filtro_centros & filtro_material]
#         st.write("Total de linhas após filtros:", len(dados_filtrados))  # Debug

#         # Se não houver dados após os filtros, retornar DataFrame vazio
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()

#         # Verificar se ainda há dados após o filtro
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()

#         consolidated = dados_filtrados.groupby(['Material', 'Descrição do item']).agg(
#             Valor_Total=('Valor Total Líquido', 'sum'),
#             Quantidade_Total=('Quantidade', 'sum')
#         ).reset_index()

#         # Calcular preço médio ponderado
#         consolidated['Preço Unitário - sem imposto'] = consolidated['Valor_Total'] / consolidated['Quantidade_Total']
        
#         # Renomear colunas
#         consolidated = consolidated.rename(columns={
#             'Valor_Total': 'Valor Total Líquido',
#             'Quantidade_Total': 'Quantidade'
#         })

#         # Ordenar por maior valor total
#         consolidated = consolidated.sort_values(by='Valor Total Líquido', ascending=False)

#         return consolidated.round(2)

#     except Exception as e:
#         st.error(f"Erro no processamento: {str(e)}")
#         return pd.DataFrame()            