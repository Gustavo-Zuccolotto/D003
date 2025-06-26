# import pandas as pd
# import numpy as np
# import streamlit as st
# from datetime import datetime
# import os
# from pathlib import Path

# COLUNAS_OBRIGATORIAS = ['Material', 'Centro', 'Quantidade', 'Preço unitário']
# COLUNAS_IMPOSTOS = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
# GRUPOS_ESPECIAIS = {'10': '21'}
# COLUNAS_COMPARATIVAS = {
#     'custo_medio_anterior': {
#         'coluna_busca': 'Material',
#         'coluna_retorno': 'Preço Médio',
#         'nome_aba': 'Planilha'
#     }
# }

# CAMBIO = -0.02


# def carregar_inflacao():
#     try:
#         caminho_planilha = r'C:\NEO\D003\src_teste\Inputs_Manuais_2024.xlsx'
#         df_taxa = pd.read_excel(caminho_planilha, sheet_name="% Taxa Financeira", header=None)
#         inflacao = df_taxa.iloc[1, 4]
#         if pd.isna(inflacao):
#             raise ValueError("Valor de inflação não encontrado.")
#         if inflacao > 1:
#             inflacao = inflacao / 100
#         return float(inflacao)
#     except Exception as e:
#         st.error(f"Erro ao carregar a taxa de inflação: {e}")
#         return 0.0


# INFLACAO = carregar_inflacao()
# print(f"Taxa de inflação carregada: {INFLACAO:.2%}")


# # def processar_itens(dados, codigos_ref, centros_selecionados):
# #     return _processar_dados(dados, codigos_ref, centros_selecionados, tipo='itens')

# import pandas as pd
# from pathlib import Path

# def processar_itens(df, codigos_ref, centros, df_indicadores, inputs_fixos, inputs_itens):
#     df = df[df['Centro'].astype(str).isin(centros)]
#     df = df[df['Material'].isin(codigos_ref)]

#     agrupado = df.groupby(['Material', 'Descrição do item'], as_index=False).agg({
#         'Valor Total Líquido': 'sum',
#         'Quantidade': 'sum'
#     })

#     agrupado = agrupado.rename(columns={
#         'Material': 'Código',
#         'Descrição do item': 'Descricao',
#         'Valor Total Líquido': 'Valor_Liquido'
#     })

#     agrupado['Preço Médio Real'] = agrupado['Valor_Liquido'] / agrupado['Quantidade']

#     agrupado = agrupado.merge(inputs_itens[['Código', 'Indexador', 'Principais MP', '% Mercado', 'MO', 'Número de dias']],
#                                on='Código', how='left')

#     mes_atual = df_indicadores['Mês'].iloc[0].lower()
#     ano_atual = df_indicadores['Ano'].iloc[0]

#     linha_atual = df_indicadores[(df_indicadores['Ano'] == ano_atual) & (df_indicadores['Mês'].str.lower() == mes_atual)]
#     if linha_atual.empty:
#         raise ValueError("Não foi possível encontrar os indicadores para o mês atual.")

#     linha_anterior = df_indicadores[(df_indicadores['Ano'] == df_indicadores['Ano Ref. Anterior'].iloc[0]) &
#                                     (df_indicadores['Mês'].str.lower() == df_indicadores['Mês Ref. Anterior'].iloc[0].lower())]

#     if linha_anterior.empty:
#         raise ValueError("Não foi possível encontrar os indicadores do mês anterior.")

#     linha_atual = linha_atual.iloc[0]
#     linha_anterior = linha_anterior.iloc[0]

#     agrupado['Referência de Mercado'] = agrupado.apply(
#         lambda row: calcular_ref_mercado_itens(row, linha_atual, linha_anterior, inputs_fixos), axis=1
#     )

#     agrupado['Saving'] = agrupado['Valor_Liquido'] - agrupado['Quantidade'] * agrupado['Referência de Mercado']
#     agrupado['Saving %'] = agrupado['Saving'] / agrupado['Valor_Liquido'] * 100

#     return agrupado

# def calcular_ref_mercado_itens(row, linha_atual, linha_anterior, inputs_fixos):
#     preco_anterior = row['Preço Médio Real'] if pd.notna(row['Preço Médio Real']) else 0
#     mp = row['Principais MP']
#     idx_nome = f"Variação {row['Indexador']} (%)"
#     idx = linha_atual.get(idx_nome, 0) / 100 if pd.notna(linha_atual.get(idx_nome)) else 0

#     if pd.isna(mp):
#         return preco_anterior * (1 + idx)
#     else:
#         mp_atual = calcular_mp_metais(mp, linha_atual, inputs_fixos)
#         mp_anterior = calcular_mp_metais(mp, linha_anterior, inputs_fixos)
#         frete = mp_anterior * inputs_fixos['% Frete de Aquisição'].values[0]
#         perda_fusao = mp_anterior * inputs_fixos['% Perda de Fusão'].values[0]
#         pct_mercado = row['% Mercado'] if pd.notna(row['% Mercado']) else 1
#         taxa_financeira = calcular_taxa_financeira_itens(row, mp_anterior, perda_fusao)
#         mdo = row['MO'] if pd.notna(row['MO']) else 0

#         return (mp_atual + frete + taxa_financeira + mdo + perda_fusao) * pct_mercado

# def calcular_taxa_financeira_itens(row, mp_anterior, perda_fusao):
#     dias = row['Número de dias'] if pd.notna(row['Número de dias']) else 30
#     taxa = calcular_juros_compostos_itens(dias, row)
#     mdo = row['MO'] if pd.notna(row['MO']) else 0
#     return (mp_anterior + perda_fusao + mdo) * taxa

# def calcular_juros_compostos_itens(dias, row):
#     tbf = row.get('TBF Estimada') or 0
#     tbf = tbf / 100
#     fator = dias / 30
#     return (1 + tbf) ** fator - 1

# def calcular_mp_metais(mp, linha_indicadores, inputs_fixos):
#     dolar = linha_indicadores['Dólar Médio'] or 0
#     cobre = linha_indicadores['Cobre'] or 0
#     zinco = linha_indicadores['Zinco'] or 0
#     chumbo = linha_indicadores['Chumbo'] or 0
#     niquel = linha_indicadores['Níquel'] or 0
#     paladio = linha_indicadores['Paládio'] or 0
#     premio = inputs_fixos['Prêmio'].values[0] if 'Prêmio' in inputs_fixos.columns else 0

#     if mp == "Sucata Bronze":
#         return cobre * dolar * 0.75 / 1000
#     elif mp == "Sucata Latao":
#         return cobre * dolar * 0.8 / 1000
#     elif mp == "Liga Forja (CuZnPb)":
#         return (((cobre * 0.59) + (zinco * 0.39) + (chumbo * 0.02)) * dolar) * 1.18 / 1000
#     elif mp == "Liga CLA (CuZnPb)":
#         return (((cobre * 0.61) + (zinco * 0.36) + (chumbo * 0.03)) * dolar) * 1.18 / 1000
#     elif mp == "Liga baixo chumbo (CuZnPb)":
#         return (((cobre * 0.62) + (zinco * 0.36) + (chumbo * 0.02)) * dolar) * 1.18 / 1000
#     elif mp in ["Liga fio máq. 63/37 (CuZnPb)", "Liga cartucho 70/30 (CuZnPb)",
#                 "Liga fio máq. 65/35 (CuZnPb)", "Liga fio máq. 67/33 (CuZnPb)"]:
#         return (((cobre * 0.63) + (zinco * 0.37)) * dolar) * 1.18 / 1000
#     elif mp in ["Corpo hidrometro", "Cobre"]:
#         return (cobre * dolar) / 1000
#     elif mp == "Níquel":
#         return (niquel * dolar) / 1000
#     elif mp == "Paládio":
#         return paladio * dolar * 5.1 / 31.1035
#     elif mp == "Zinco":
#         return (zinco + premio) * dolar / 1000
#     else:
#         return 0



# def processar_loucas(dados, codigos_ref, centros_selecionados, ref_file=None):
#     return _processar_dados(dados, codigos_ref, centros_selecionados, tipo='loucas', ref_file=ref_file)


# def _processar_dados(dados, codigos_ref, centros_selecionados, tipo, ref_file=None):
#     try:
#         dados_filtrados = _validar_e_preparar_dados(dados.copy(), COLUNAS_OBRIGATORIAS)
#         dados_filtrados = _aplicar_filtro_iva(dados_filtrados, manter_com_f=(tipo == 'itens'))
#         dados_filtrados = _processar_valores(dados_filtrados)
#         dados_filtrados = _processar_grupos_especiais(dados_filtrados, GRUPOS_ESPECIAIS)
#         dados_filtrados = _aplicar_filtros_finais(dados_filtrados, codigos_ref, centros_selecionados)
#         resultado = _consolidar_resultados(dados_filtrados)
#         resultado = _adicionar_data(resultado, dados)
#         if tipo == 'loucas' and ref_file is not None:
#             resultado = _adicionar_colunas_comparativas(resultado, ref_file)
#         return resultado.round(2)
#     except Exception as e:
#         st.error(f"Erro no processamento ({tipo}): {str(e)}")
#         return pd.DataFrame()


# def _adicionar_colunas_comparativas(resultado, ref_file):
#     try:
#         if ref_file is None:
#             st.warning("Arquivo de referência não fornecido para comparação histórica.")
#             return resultado

#         xls = pd.ExcelFile(ref_file)
#         aba_ref = COLUNAS_COMPARATIVAS['custo_medio_anterior']['nome_aba']

#         if aba_ref not in xls.sheet_names:
#             st.error(f"A aba '{aba_ref}' não foi encontrada no arquivo '{ref_file.name}'. Abas disponíveis: {', '.join(xls.sheet_names)}")
#             return resultado

#         dados_ref = pd.read_excel(ref_file, sheet_name=aba_ref)
#         col_busca = COLUNAS_COMPARATIVAS['custo_medio_anterior']['coluna_busca']
#         col_retorno = COLUNAS_COMPARATIVAS['custo_medio_anterior']['coluna_retorno']

#         if col_busca not in dados_ref.columns or col_retorno not in dados_ref.columns:
#             st.error(f"Colunas '{col_busca}' ou '{col_retorno}' não encontradas na aba '{aba_ref}'")
#             return resultado

#         dados_ref['Material'] = dados_ref['Material'].astype(str).str.extract(r'(\d+)')[0].str[:8]
#         dados_ref = dados_ref.dropna(subset=['Material'])

#         resultado['Material_Comparacao'] = resultado['Material'].astype(str).str.replace(r'\D+', '', regex=True).str[-8:]
#         dados_ref['Material'] = dados_ref['Material'].astype(str).str.replace(r'\D+', '', regex=True).str[-8:]

#         mapa_custos = dados_ref.set_index('Material')[col_retorno].dropna().to_dict()
#         chaves_validas = resultado['Material_Comparacao'].isin(mapa_custos.keys())
#         st.write("Qtd de correspondências encontradas:", chaves_validas.sum())

#         resultado['Custo Médio - Ano Anterior'] = resultado['Material_Comparacao'].map(mapa_custos).fillna(0)

#         mask = resultado['Quantidade'] > 0
#         resultado.loc[mask, 'Referência de Mercado'] = (
#             resultado.loc[mask, 'Custo Médio - Ano Anterior'] * (1 + INFLACAO) * (1 + CAMBIO)
#         )
#         resultado.loc[~mask, 'Referência de Mercado'] = 0

#         resultado.drop(columns=['Material_Comparacao'], inplace=True)
#         resultado['Saving'] = (resultado['Referência de Mercado'] - resultado['Custo Médio - Ano Anterior']) * resultado['Quantidade']
#         resultado['Saving%'] = np.where(
#             resultado['Valor Total Líquido'] != 0,
#             (resultado['Saving'] / resultado['Valor Total Líquido']) * 100,
#             0
#         )

#         st.success("Dados comparativos adicionados com sucesso!")
#         return resultado
#     except Exception as e:
#         st.error(f"Erro detalhado ao processar dados comparativos: {str(e)}")
#         return resultado

# def _validar_e_preparar_dados(dados, colunas_obrigatorias):
#     """Verifica colunas obrigatórias e prepara dados"""
#     for col in colunas_obrigatorias:
#         if col not in dados.columns:
#             raise ValueError(f"Coluna obrigatória ausente: {col}")
    

#     dados['Material'] = dados['Material'].astype(str).str.strip()
#     dados['Material'] = dados['Material'].str.replace(r'\D+', '', regex=True).str.lstrip('0')
#     dados = dados[dados['Material'] != '']
    
#     return dados

# def _aplicar_filtro_iva(dados, manter_com_f=True):
#     """Aplica filtro de IVA conforme configuração"""
#     if 'Código do IVA' in dados.columns:
#         filtro = dados['Código do IVA'].astype(str).str.startswith('F')
#         return dados[filtro if manter_com_f else ~filtro]
#     return dados

# def _processar_valores(dados):
#     """Processa valores monetários e quantidades"""

#     if 'Unidade de medida' in dados.columns:
#         mask_mil = dados['Unidade de medida'].isin(['MIL', 'MI'])
#         mask_ct = dados['Unidade de medida'] == 'CT'
        
#         dados.loc[mask_mil, 'Preço unitário'] /= 1000
#         dados.loc[mask_mil, 'Quantidade'] *= 1000
#         dados.loc[mask_ct, 'Preço unitário'] /= 100
#         dados.loc[mask_ct, 'Quantidade'] *= 100
    
#     #Cálculo de totais
#     dados['Valor Total'] = dados['Quantidade'] * dados['Preço unitário']
    
#     #Cálculo de impostos (com fallback para 0)
#     for imposto in COLUNAS_IMPOSTOS:
#         if imposto not in dados.columns:
#             dados[imposto] = 0.0
    
#     dados['Valor Total Líquido'] = dados['Valor Total'] - dados[COLUNAS_IMPOSTOS].sum(axis=1)
    
#     return dados

# def _processar_grupos_especiais(dados, grupos_especiais):
#     """Processa grupos especiais (10+21) conforme mapeamento"""
#     dados['Grupo'] = dados['Material'].astype(str).str[:2]
#     dados['Código Restante'] = dados['Material'].astype(str).str[2:]
#     dados['Chave'] = dados['N° da Nota'].astype(str) + '_' + dados['Código Restante']
    
#     for grupo_principal, grupo_secundario in grupos_especiais.items():
#         grupo_principal = str(grupo_principal)
#         grupo_secundario = str(grupo_secundario)
        
#         if grupo_principal in dados['Grupo'].values and grupo_secundario in dados['Grupo'].values:
#             grupo_p = dados[dados['Grupo'] == grupo_principal].copy()
#             grupo_s = dados[dados['Grupo'] == grupo_secundario].copy()
            
#             soma_s = grupo_s.groupby('Chave')['Valor Total Líquido'].sum().reset_index(name=f'Soma_{grupo_secundario}')
#             grupo_p = grupo_p.merge(soma_s, on='Chave', how='left')
#             grupo_p['Valor Total Líquido'] += grupo_p[f'Soma_{grupo_secundario}'].fillna(0)
            
#             dados = pd.concat([
#                 grupo_p.drop(columns=[f'Soma_{grupo_secundario}']),
#                 dados[~dados['Chave'].isin(grupo_s['Chave']) & 
#                 ~dados['Chave'].isin(grupo_p['Chave'])]
#             ], ignore_index=True)
    
#     return dados

# def _aplicar_filtros_finais(dados, codigos_ref, centros_selecionados):
#     """Aplica filtros finais por código e centro"""
#     filtro_centros = dados['Centro'].astype(str).isin([str(c) for c in centros_selecionados])
#     filtro_material = dados['Material'].astype(str).isin([str(c) for c in codigos_ref])
#     return dados[filtro_centros & filtro_material]

# def _consolidar_resultados(dados):
#     """Consolida resultados por material"""
#     consolidado = dados.groupby(['Material', 'Descrição do item']).agg(
#         Valor_Total=('Valor Total Líquido', 'sum'),
#         Quantidade_Total=('Quantidade', 'sum')
#     ).reset_index()
    
#     consolidado['Preço Unitário sem Imposto'] = (
#         consolidado['Valor_Total'] / consolidado['Quantidade_Total']
#     )
    
#     return consolidado.rename(columns={
#         'Valor_Total': 'Valor Total Líquido',
#         'Quantidade_Total': 'Quantidade'
#     }).sort_values('Valor Total Líquido', ascending=False)

# def _adicionar_data(resultado, dados_originais):
#     """Adiciona coluna de data com fallback inteligente"""
#     if 'Dt Lanct' in dados_originais.columns:
#         try:
#             resultado['Data'] = pd.to_datetime(
#                 dados_originais['Dt Lanct'],
#                 dayfirst=True,
#                 errors='coerce'
#             ).dt.strftime('%d/%m/%Y')
#         except:
#             resultado['Data'] = datetime.now().strftime('%d/%m/%Y')
#     else:
#         resultado['Data'] = datetime.now().strftime('%d/%m/%Y')
    
#     return resultado

import pandas as pd
import numpy as np
import streamlit as st
from datetime import datetime
from pathlib import Path

# --- Constantes do Projeto ---
COLUNAS_OBRIGATORIAS = ['Material', 'Centro', 'Quantidade', 'Preço unitário']
COLUNAS_IMPOSTOS = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
GRUPOS_ESPECIAIS = {'10': '21'} # Mapeamento Grupo Principal: Grupo Secundário para soma de Valor Líquido
CAMBIO = -0.02 # Valor fixo para o cálculo de câmbio
# Configurações para colunas comparativas (Louças) - 'Planilha' deve ser o nome da aba no Excel de referência
COLUNAS_COMPARATIVAS = {
    'custo_medio_anterior': {
        'coluna_busca': 'Material',
        'coluna_retorno': 'Preço Médio',
        'nome_aba': 'Planilha' 
    }
}

# --- Funções Auxiliares de Pré-processamento ---

def _validar_e_preparar_dados(df: pd.DataFrame, colunas_obrigatorias: list) -> pd.DataFrame:
    """
    Verifica a presença de colunas obrigatórias e realiza o pré-processamento inicial
    da coluna 'Material'.
    
    Args:
        df (pd.DataFrame): DataFrame original com os dados.
        colunas_obrigatorias (list): Lista de nomes de colunas que devem existir no DataFrame.
        
    Returns:
        pd.DataFrame: DataFrame com as colunas validadas e 'Material' pré-processado.
        
    Raises:
        ValueError: Se alguma coluna obrigatória estiver ausente.
    """
    for col in colunas_obrigatorias:
        if col not in df.columns:
            raise ValueError(f"Coluna obrigatória ausente: {col}")
    
    df_copy = df.copy() # Trabalha em uma cópia para evitar SettingWithCopyWarning
    df_copy['Material'] = df_copy['Material'].astype(str).str.strip()
    df_copy['Material'] = df_copy['Material'].str.replace(r'\D+', '', regex=True).str.lstrip('0')
    df_copy = df_copy[df_copy['Material'] != ''] # Remove linhas com material vazio após limpeza
    
    return df_copy

def _aplicar_filtro_iva(df: pd.DataFrame, manter_com_f: bool = True) -> pd.DataFrame:
    """
    Aplica filtro baseado no 'Código do IVA'.
    
    Args:
        df (pd.DataFrame): DataFrame com os dados.
        manter_com_f (bool): Se True, mantém linhas onde 'Código do IVA' começa com 'F'.
                             Se False, remove essas linhas.
                               
    Returns:
        pd.DataFrame: DataFrame filtrado.
    """
    if 'Código do IVA' in df.columns:
        filtro = df['Código do IVA'].astype(str).str.startswith('F')
        return df[filtro if manter_com_f else ~filtro]
    return df # Retorna o DataFrame original se a coluna não existir

def _processar_valores(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula o 'Valor Total' e o 'Valor Total Líquido' aplicando ajustes de unidade
    e subtraindo impostos.
    
    Args:
        df (pd.DataFrame): DataFrame com os dados de transação.
        
    Returns:
        pd.DataFrame: DataFrame com as colunas de valor calculadas.
    """
    df_copy = df.copy()
    
    # Converte para numérico, tratando erros e preenchendo NaNs com 0
    df_copy['Preço unitário'] = pd.to_numeric(df_copy['Preço unitário'], errors='coerce').fillna(0)
    df_copy['Quantidade'] = pd.to_numeric(df_copy['Quantidade'], errors='coerce').fillna(0)

    if 'Unidade de medida' in df_copy.columns:
        mask_mil = df_copy['Unidade de medida'].isin(['MIL', 'MI'])
        mask_ct = df_copy['Unidade de medida'] == 'CT'
        
        df_copy.loc[mask_mil, 'Preço unitário'] /= 1000
        df_copy.loc[mask_mil, 'Quantidade'] *= 1000
        df_copy.loc[mask_ct, 'Preço unitário'] /= 100
        df_copy.loc[mask_ct, 'Quantidade'] *= 100
    
    df_copy['Valor Total'] = df_copy['Quantidade'] * df_copy['Preço unitário']
    
    # Garante que as colunas de imposto existam e sejam numéricas
    for imposto_col in COLUNAS_IMPOSTOS:
        if imposto_col not in df_copy.columns:
            df_copy[imposto_col] = 0.0
        else:
            df_copy[imposto_col] = pd.to_numeric(df_copy[imposto_col], errors='coerce').fillna(0)
    
    df_copy['Valor Total Líquido'] = df_copy['Valor Total'] - df_copy[COLUNAS_IMPOSTOS].sum(axis=1)
    
    return df_copy

def _processar_grupos_especiais(df: pd.DataFrame, grupos_especiais_map: dict) -> pd.DataFrame:
    """
    Processa grupos especiais (ex: 10+21) somando o 'Valor Total Líquido' dos grupos secundários
    aos seus respectivos grupos principais com base em uma 'chave' de nota/material.
    
    Args:
        df (pd.DataFrame): DataFrame com os dados de transação.
        grupos_especiais_map (dict): Dicionário mapeando grupo principal para grupo secundário.
        
    Returns:
        pd.DataFrame: DataFrame com 'Valor Total Líquido' ajustado para grupos especiais.
    """
    df_copy = df.copy()
    
    if 'N° da Nota' not in df_copy.columns:
        st.warning("Coluna 'N° da Nota' ausente. O processamento de grupos especiais pode ser impreciso.")
        df_copy['Chave'] = df_copy['Material'] # Fallback para 'Chave' se 'N° da Nota' não estiver presente
    else:
        # Cria uma chave única por nota e material para identificar itens relacionados
        df_copy['Chave'] = df_copy['N° da Nota'].astype(str) + '_' + df_copy['Material'].astype(str).str[2:]

    df_copy['Grupo'] = df_copy['Material'].astype(str).str[:2]
    
    # DataFrame para armazenar as linhas já processadas ou que não precisam de soma
    processed_df_parts = []
    
    # Conjunto para rastrear chaves já manipuladas para evitar duplicação
    handled_claves = set()

    for grupo_principal, grupo_secundario in grupos_especiais_map.items():
        grupo_principal_str = str(grupo_principal)
        grupo_secundario_str = str(grupo_secundario)
        
        # Filtra as linhas que pertencem ao grupo principal ou secundário e ainda não foram manipuladas
        relevant_rows = df_copy[
            (df_copy['Grupo'] == grupo_principal_str) | 
            (df_copy['Grupo'] == grupo_secundario_str)
        ].copy()

        for chave in relevant_rows['Chave'].unique():
            if chave in handled_claves:
                continue # Já manipulamos essa chave em uma iteração anterior

            subset_chave = relevant_rows[relevant_rows['Chave'] == chave].copy()
            
            # Verifica se ambos os grupos estão presentes nesta chave específica
            is_principal_in_subset = grupo_principal_str in subset_chave['Grupo'].values
            is_secundario_in_subset = grupo_secundario_str in subset_chave['Grupo'].values

            if is_principal_in_subset and is_secundario_in_subset:
                # Soma o valor líquido do grupo secundário
                soma_secundaria = subset_chave[subset_chave['Grupo'] == grupo_secundario_str]['Valor Total Líquido'].sum()
                
                # Adiciona essa soma ao valor líquido das linhas do grupo principal
                grupo_p_rows = subset_chave[subset_chave['Grupo'] == grupo_principal_str].copy()
                if not grupo_p_rows.empty:
                    grupo_p_rows['Valor Total Líquido'] += soma_secundaria
                    processed_df_parts.append(grupo_p_rows)
                
                handled_claves.add(chave) # Marca essa chave como manipulada
            elif is_principal_in_subset: # Apenas o grupo principal está presente, adiciona como está
                processed_df_parts.append(subset_chave[subset_chave['Grupo'] == grupo_principal_str].copy())
                handled_claves.add(chave)
            elif is_secundario_in_subset: # Apenas o grupo secundário está presente, adiciona como está
                processed_df_parts.append(subset_chave[subset_chave['Grupo'] == grupo_secundario_str].copy())
                handled_claves.add(chave)
    
    # Concatena as partes processadas
    if processed_df_parts:
        processed_special_groups = pd.concat(processed_df_parts, ignore_index=True)
    else:
        processed_special_groups = pd.DataFrame(columns=df_copy.columns) # Retorna vazio se nada foi processado

    # Adiciona as linhas que não foram parte de nenhum grupo especial manipulado
    # Filtra o df_copy original para incluir apenas as chaves que NÃO foram manipuladas
    remaining_df = df_copy[~df_copy['Chave'].isin(handled_claves)].copy()
    
    # Concatena os grupos especiais processados com as linhas restantes
    final_df = pd.concat([processed_special_groups, remaining_df], ignore_index=True)

    # Limpa as colunas auxiliares
    final_df.drop(columns=['Grupo', 'Código Restante', 'Chave'], errors='ignore', inplace=True)
    
    return final_df


def _aplicar_filtros_finais(df: pd.DataFrame, codigos_ref: list, centros_selecionados: list) -> pd.DataFrame:
    """
    Aplica filtros finais por códigos de referência e centros selecionados.
    
    Args:
        df (pd.DataFrame): DataFrame após o pré-processamento.
        codigos_ref (list): Lista de códigos de material de referência.
        centros_selecionados (list): Lista de centros selecionados.
        
    Returns:
        pd.DataFrame: DataFrame filtrado por material e centro.
    """
    filtro_centros = df['Centro'].astype(str).isin([str(c) for c in centros_selecionados])
    filtro_material = df['Material'].astype(str).isin([str(c) for c in codigos_ref])
    return df[filtro_centros & filtro_material]

def _consolidar_resultados(df: pd.DataFrame) -> pd.DataFrame:
    """
    Consolida os resultados por Material e Descrição do item, calculando totais
    e preço unitário sem imposto.
    
    Args:
        df (pd.DataFrame): DataFrame com os dados processados e filtrados.
        
    Returns:
        pd.DataFrame: DataFrame consolidado.
    """
    consolidado = df.groupby(['Material', 'Descrição do item']).agg(
        Valor_Total=('Valor Total Líquido', 'sum'),
        Quantidade_Total=('Quantidade', 'sum')
    ).reset_index()
    
    # Evita divisão por zero
    consolidado['Preço unitário sem imposto'] = np.where(
        consolidado['Quantidade_Total'] != 0,
        consolidado['Valor_Total'] / consolidado['Quantidade_Total'],
        0
    )
    
    return consolidado.rename(columns={
        'Valor_Total': 'Valor Total Líquido',
        'Quantidade_Total': 'Quantidade'
    }).sort_values('Valor Total Líquido', ascending=False)

def _adicionar_data(df: pd.DataFrame, df_original: pd.DataFrame) -> pd.DataFrame:
    """
    Adiciona a coluna 'Data' ao DataFrame de resultados, priorizando 'Dt Lanct'
    do DataFrame original ou usando a data atual.
    
    Args:
        df (pd.DataFrame): DataFrame de resultados consolidado.
        df_original (pd.DataFrame): DataFrame original (dados brutos) para buscar 'Dt Lanct'.
        
    Returns:
        pd.DataFrame: DataFrame com a coluna 'Data'.
    """
    df_copy = df.copy()
    if 'Dt Lanct' in df_original.columns:
        try:
            # Pega a primeira data de lançamento do DF original, caso existam várias para o mesmo material
            # ou simplesmente a data mais comum, ou a primeira data encontrada.
            # Se for para usar a data de lançamento POR MATERIAL, precisaria de um merge ou agg antes.
            # Por simplicidade, vou pegar a primeira data válida encontrada no original ou usar a atual.
            primeira_data_lanct = pd.to_datetime(df_original['Dt Lanct'], dayfirst=True, errors='coerce').dropna().min()
            if pd.notna(primeira_data_lanct):
                df_copy['Data'] = primeira_data_lanct.strftime('%d/%m/%Y')
            else:
                df_copy['Data'] = datetime.now().strftime('%d/%m/%Y')
        except Exception:
            df_copy['Data'] = datetime.now().strftime('%d/%m/%Y')
    else:
        df_copy['Data'] = datetime.now().strftime('%d/%m/%Y')
    
    return df_copy


# --- Funções de Cálculo da Referência de Mercado ---

def calcular_mp_metais(mp: str, linha_indicadores: pd.Series, premio_metal_input: float) -> float:
    """
    Calcula o preço da Matéria-Prima (MP) de metais com base nos indicadores econômicos.
    
    Args:
        mp (str): Nome da Matéria-Prima (ex: "Sucata Bronze", "Zinco").
        linha_indicadores (pd.Series): Série com os indicadores econômicos para o período.
        premio_metal_input (float): Valor do prêmio para metais, vindo dos Inputs Fixos.
        
    Returns:
        float: Preço calculado da Matéria-Prima.
    """
    # Garante que os valores sejam numéricos e trata NaNs como 0
    dolar = linha_indicadores.get('Dólar Médio', 0.0) or 0.0
    cobre = linha_indicadores.get('Cobre', 0.0) or 0.0
    zinco = linha_indicadores.get('Zinco', 0.0) or 0.0
    chumbo = linha_indicadores.get('Chumbo', 0.0) or 0.0
    niquel = linha_indicadores.get('Níquel', 0.0) or 0.0
    paladio = linha_indicadores.get('Paládio', 0.0) or 0.0
    
    premio = premio_metal_input

    if mp == "Sucata Bronze":
        return cobre * dolar * 0.75 / 1000
    elif mp == "Sucata Latao":
        return cobre * dolar * 0.8 / 1000
    elif mp == "Liga Forja (CuZnPb)":
        return (((cobre * 0.59) + (zinco * 0.39) + (chumbo * 0.02)) * dolar) * 1.18 / 1000
    elif mp == "Liga CLA (CuZnPb)":
        return (((cobre * 0.61) + (zinco * 0.36) + (chumbo * 0.03)) * dolar) * 1.18 / 1000
    elif mp == "Liga baixo chumbo (CuZnPb)":
        return (((cobre * 0.62) + (zinco * 0.36) + (chumbo * 0.02)) * dolar) * 1.18 / 1000
    elif mp in ["Liga fio máq. 63/37 (CuZnPb)", "Liga cartucho 70/30 (CuZnPb)",
                "Liga fio máq. 65/35 (CuZnPb)", "Liga fio máq. 67/33 (CuZnPb)"]:
        return (((cobre * 0.63) + (zinco * 0.37)) * dolar) * 1.18 / 1000
    elif mp in ["Corpo hidrometro", "Cobre"]:
        return (cobre * dolar) / 1000
    elif mp == "Níquel":
        return (niquel * dolar) / 1000
    elif mp == "Paládio":
        return paladio * dolar * 5.1 / 31.1035
    elif mp == "Zinco":
        return (zinco + premio) * dolar / 1000
    else:
        return 0.0

def calcular_juros_compostos_itens(dias: float, tbf_estimada: float) -> float:
    """
    Calcula a taxa de juros composta baseada na TBF e no número de dias.
    
    Args:
        dias (float): Número de dias para o cálculo.
        tbf_estimada (float): Taxa Básica Financeira estimada (em %).
        
    Returns:
        float: Taxa de juros composta.
    """
    tbf_decimal = tbf_estimada / 100 if pd.notna(tbf_estimada) else 0.0
    fator = dias / 30 # Assume 30 dias no mês para o cálculo do fator
    return (1 + tbf_decimal) ** fator - 1

def calcular_taxa_financeira_itens(row: pd.Series, mp_anterior: float, perda_fusao: float, mdo_valor: float, tbf_estimada: float) -> float:
    """
    Calcula o componente de taxa financeira para o cálculo da referência de mercado de itens.
    
    Args:
        row (pd.Series): Linha de dados do DataFrame 'agrupado' de itens.
        mp_anterior (float): Preço da Matéria-Prima no período anterior.
        perda_fusao (float): Valor da perda de fusão.
        mdo_valor (float): Valor da Mão de Obra direta.
        tbf_estimada (float): Taxa Básica Financeira estimada (em %).
        
    Returns:
        float: Valor da taxa financeira.
    """
    dias = row['Número de dias'] if pd.notna(row['Número de dias']) else 30
    taxa_composta = calcular_juros_compostos_itens(dias, tbf_estimada)
    return (mp_anterior + perda_fusao + mdo_valor) * taxa_composta

def calcular_ref_mercado_itens(row: pd.Series, linha_indicadores_atual: pd.Series, linha_indicadores_anterior: pd.Series, inputs_fixos: pd.DataFrame) -> float:
    """
    Calcula a referência de mercado para um item específico.
    
    Args:
        row (pd.Series): Linha de dados do DataFrame de itens agrupados.
        linha_indicadores_atual (pd.Series): Indicadores econômicos do mês atual.
        linha_indicadores_anterior (pd.Series): Indicadores econômicos do mês anterior.
        inputs_fixos (pd.DataFrame): DataFrame com inputs fixos (ex: % Frete, % Perda, Prêmio).
        
    Returns:
        float: Valor da referência de mercado.
    """
    preco_medio_real = row['Preço Médio Real'] if pd.notna(row['Preço Médio Real']) else 0.0
    mp = row['Principais MP']
    indexador_nome = row['Indexador']
    
    # Extrai valores dos inputs fixos de forma segura
    try:
        pct_frete_aquisicao = inputs_fixos.loc[inputs_fixos['Nome do Parâmetro'] == '% Frete de Aquisição', 'Valor'].iloc[0] / 100
        pct_perda_fusao = inputs_fixos.loc[inputs_fixos['Nome do Parâmetro'] == '% Perda de Fusão', 'Valor'].iloc[0] / 100
        premio_fixo = inputs_fixos.loc[inputs_fixos['Nome do Parâmetro'] == 'Prêmio', 'Valor'].iloc[0] # Prêmio direto, se aplicável
        premio_metal_input = inputs_fixos.loc[inputs_fixos['Nome do Parâmetro'] == 'Prêmio Metal', 'Valor'].iloc[0] # Prêmio para cálculo de metal
    except IndexError:
        st.warning("Parâmetros de 'Inputs Fixos' não encontrados. Verifique os nomes das linhas.")
        pct_frete_aquisicao = 0.0
        pct_perda_fusao = 0.0
        premio_fixo = 0.0
        premio_metal_input = 0.0

    # Se o indexador for 'Prêmio', aplica-o diretamente ao preço anterior ajustado pelo câmbio
    if indexador_nome == 'Prêmio':
        # Aqui, estamos assumindo que "Prêmio" como indexador significa aplicar o premio_fixo diretamente.
        # Se ele deve ser uma variação percentual do prêmio, o tratamento precisa ser diferente.
        # Mantendo a lógica anterior que parecia somar um valor fixo.
        return preco_medio_real + premio_fixo 
    
    # Obtém a variação do indexador (ex: Variação Dólar (%), Variação Euro (%))
    idx_col_name = f"Variação {indexador_nome} (%)"
    idx_value = linha_indicadores_atual.get(idx_col_name) # Já é a variação percentual
    idx = idx_value / 100 if pd.notna(idx_value) else 0.0

    # Se não houver Matéria-Prima principal, aplica o indexador ao preço anterior
    if pd.isna(mp) or mp == "":
        return preco_medio_real * (1 + idx) # Aplica a variação do indexador ao preço médio real anterior
    else:
        mp_atual = calcular_mp_metais(mp, linha_indicadores_atual, premio_metal_input)
        mp_anterior = calcular_mp_metais(mp, linha_indicadores_anterior, premio_metal_input)
        
        frete = mp_anterior * pct_frete_aquisicao
        perda_fusao_valor = mp_anterior * pct_perda_fusao
        pct_mercado = row['% Mercado'] if pd.notna(row['% Mercado']) else 1.0 # Default para 1.0 (100%)
        mdo = row['MO'] if pd.notna(row['MO']) else 0.0

        tbf_estimada = linha_indicadores_atual.get('TBF Estimada', 0.0) # TBF Estimada do mês atual
        taxa_financeira_valor = calcular_taxa_financeira_itens(row, mp_anterior, perda_fusao_valor, mdo, tbf_estimada)

        return (mp_atual + frete + taxa_financeira_valor + mdo + perda_fusao_valor) * pct_mercado


def _adicionar_colunas_comparativas_loucas(resultado_df: pd.DataFrame, ref_file_path: Path, inflacao_taxa: float) -> pd.DataFrame:
    """
    Adiciona colunas comparativas ('Custo Médio - Ano Anterior', 'Referência de Mercado',
    'Saving', 'Saving%') para o processamento de louças.
    
    Args:
        resultado_df (pd.DataFrame): DataFrame consolidado das louças.
        ref_file_path (Path): Caminho para o arquivo Excel de referência histórica.
        inflacao_taxa (float): Taxa de inflação (em decimal) do Inputs Manuais.
        
    Returns:
        pd.DataFrame: DataFrame com as colunas comparativas adicionadas.
        
    Raises:
        FileNotFoundError: Se o arquivo de referência não for encontrado.
        ValueError: Se colunas ou abas necessárias não forem encontradas no arquivo de referência.
    """
    if not ref_file_path or not ref_file_path.exists():
        st.warning(f"Arquivo de referência não fornecido ou não encontrado para comparação histórica de louças: {ref_file_path}")
        # Retorna o DataFrame original com colunas de saving como NaN/0
        resultado_df['Custo Médio - Ano Anterior'] = 0.0
        resultado_df['Referência de Mercado'] = 0.0
        resultado_df['Saving'] = 0.0
        resultado_df['Saving%'] = 0.0
        return resultado_df

    try:
        xls = pd.ExcelFile(ref_file_path)
        aba_ref = COLUNAS_COMPARATIVAS['custo_medio_anterior']['nome_aba'] # 'Planilha'

        if aba_ref not in xls.sheet_names:
            if xls.sheet_names:
                aba_ref = xls.sheet_names[0]
                st.warning(f"A aba '{COLUNAS_COMPARATIVAS['custo_medio_anterior']['nome_aba']}' não foi encontrada no arquivo '{ref_file_path.name}'. Usando a primeira aba disponível: '{aba_ref}'.")
            else:
                st.error(f"Nenhuma aba encontrada no arquivo '{ref_file_path.name}'.")
                return resultado_df


        dados_ref = pd.read_excel(ref_file_path, sheet_name=aba_ref)
        col_busca = COLUNAS_COMPARATIVAS['custo_medio_anterior']['coluna_busca'] # 'Material'
        col_retorno = COLUNAS_COMPARATIVAS['custo_medio_anterior']['coluna_retorno'] # 'Preço Médio'

        if col_busca not in dados_ref.columns or col_retorno not in dados_ref.columns:
            raise ValueError(f"Colunas '{col_busca}' ou '{col_retorno}' não encontradas na aba '{aba_ref}' do arquivo de referência.")

        # Limpeza e padronização da coluna 'Material' para mesclagem
        dados_ref['Material'] = dados_ref['Material'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[:8]
        resultado_df['Material_Comparacao'] = resultado_df['Material'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-8:]

        # Garante que não há NaNs em 'Material' após a limpeza, o que impediria o merge/map
        dados_ref = dados_ref.dropna(subset=['Material'])
        resultado_df = resultado_df.dropna(subset=['Material_Comparacao'])

        # Mapeia os custos médios do ano anterior para os materiais atuais
        mapa_custos = dados_ref.set_index('Material')[col_retorno].dropna().to_dict()
        resultado_df['Custo Médio - Ano Anterior'] = resultado_df['Material_Comparacao'].map(mapa_custos).fillna(0.0)

        # Cálculo da Referência de Mercado para Louças (Custo Médio Anterior + Inflação + Câmbio)
        mask = resultado_df['Quantidade'] > 0
        resultado_df.loc[mask, 'Referência de Mercado'] = (
            resultado_df.loc[mask, 'Custo Médio - Ano Anterior'] * (1 + inflacao_taxa) * (1 + CAMBIO)
        )
        resultado_df.loc[~mask, 'Referência de Mercado'] = 0.0

        # Cálculo do Saving e Saving %
        # O saving para louças é a diferença entre a Referência de Mercado e o Preço Unitário atual
        resultado_df['Saving'] = (resultado_df['Referência de Mercado'] - resultado_df['Preço unitário sem imposto']) * resultado_df['Quantidade']
        resultado_df['Saving%'] = np.where(
            resultado_df['Valor Total Líquido'] != 0,
            (resultado_df['Saving'] / resultado_df['Valor Total Líquido']) * 100,
            0.0
        )

        resultado_df.drop(columns=['Material_Comparacao'], inplace=True, errors='ignore')
        st.success(f"Dados comparativos para louças adicionados com sucesso do arquivo: {ref_file_path.name}!")
        return resultado_df

    except Exception as e:
        st.error(f"Erro detalhado ao processar dados comparativos para louças: {str(e)}")
        # Import traceback for debugging in dev, remove in prod
        import traceback
        st.error(traceback.format_exc()) 
        # Retorna o DataFrame original com colunas de saving como NaN/0 em caso de erro
        resultado_df['Custo Médio - Ano Anterior'] = 0.0
        resultado_df['Referência de Mercado'] = 0.0
        resultado_df['Saving'] = 0.0
        resultado_df['Saving%'] = 0.0
        return resultado_df


# --- Funções Principais de Processamento ---

def _processar_dados_base(dados_df: pd.DataFrame, codigos_ref: list, centros_selecionados: list, tipo_saving: str) -> pd.DataFrame:
    """
    Executa as etapas de pré-processamento comuns a ambos os tipos de saving.
    
    Args:
        dados_df (pd.DataFrame): DataFrame original com os dados brutos.
        codigos_ref (list): Lista de códigos de referência.
        centros_selecionados (list): Lista de centros selecionados pelo usuário.
        tipo_saving (str): 'itens' ou 'louças', para determinar o filtro de IVA.
        
    Returns:
        pd.DataFrame: DataFrame pré-processado e filtrado.
    """
    df_processed = _validar_e_preparar_dados(dados_df, COLUNAS_OBRIGATORIAS)
    df_processed = _aplicar_filtro_iva(df_processed, manter_com_f=(tipo_saving == 'itens'))
    df_processed = _processar_valores(df_processed)
    df_processed = _processar_grupos_especiais(df_processed, GRUPOS_ESPECIAIS)
    df_processed = _aplicar_filtros_finais(df_processed, codigos_ref, centros_selecionados)
    return df_processed


def processar_itens(df_original: pd.DataFrame, codigos_ref: list, centros_selecionados: list, 
                    df_indicadores: pd.DataFrame, inputs_fixos: pd.DataFrame, inputs_itens: pd.DataFrame) -> pd.DataFrame:
    """
    Processa os dados para o cálculo do Saving de Itens.
    
    Args:
        df_original (pd.DataFrame): DataFrame original com os dados brutos de itens.
        codigos_ref (list): Lista de códigos de material de referência.
        centros_selecionados (list): Lista de centros selecionados.
        df_indicadores (pd.DataFrame): DataFrame com indicadores econômicos e variações.
        inputs_fixos (pd.DataFrame): DataFrame com inputs fixos.
        inputs_itens (pd.DataFrame): DataFrame com inputs específicos de itens.
        
    Returns:
        pd.DataFrame: DataFrame com os resultados do Saving de Itens.
    """
    try:
        # Etapas de pré-processamento comuns
        df_base = _processar_dados_base(df_original, codigos_ref, centros_selecionados, 'itens')

        # Agrupamento e cálculo do Preço Médio Real
        agrupado = df_base.groupby(['Material', 'Descrição do item'], as_index=False).agg(
            Valor_Liquido=('Valor Total Líquido', 'sum'),
            Quantidade=('Quantidade', 'sum')
        )
        agrupado['Preço Médio Real'] = np.where(agrupado['Quantidade'] > 0, agrupado['Valor_Liquido'] / agrupado['Quantidade'], 0.0)

        # Merge com inputs específicos de itens
        agrupado['Código'] = agrupado['Material'].astype(str) # Renomeia para 'Código' para merge com inputs_itens
        inputs_itens['Código'] = inputs_itens['Código'].astype(str)
        agrupado = agrupado.merge(inputs_itens[['Código', 'Indexador', 'Principais MP', '% Mercado', 'MO', 'Número de dias']],
                                   on='Código', how='left')

        # Obtém as linhas de indicadores atual e anterior para cálculo da referência
        mes_atual_sigla = df_indicadores['Mês'].iloc[0].lower()
        ano_atual_indicador = df_indicadores['Ano'].iloc[0]
        linha_indicadores_atual = df_indicadores[
            (df_indicadores['Ano'] == ano_atual_indicador) & 
            (df_indicadores['Mês'].str.lower() == mes_atual_sigla)
        ].iloc[0] # Assume que sempre haverá uma linha para o mês atual

        mes_anterior_sigla = df_indicadores['Mês Ref. Anterior'].iloc[0].lower()
        ano_anterior_indicador = df_indicadores['Ano Ref. Anterior'].iloc[0]
        linha_indicadores_anterior_df = df_indicadores[
            (df_indicadores['Ano'] == ano_anterior_indicador) & 
            (df_indicadores['Mês'].str.lower() == mes_anterior_sigla)
        ]
        if linha_indicadores_anterior_df.empty:
            st.warning(f"Indicadores do mês anterior ({mes_anterior_sigla}/{ano_anterior_indicador}) não encontrados para Itens. Usando dados do mês atual para cálculos de variação de MP.")
            linha_indicadores_anterior = linha_indicadores_atual # Fallback
        else:
            linha_indicadores_anterior = linha_indicadores_anterior_df.iloc[0]

        # Calcula a Referência de Mercado para cada item
        agrupado['Referência de Mercado'] = agrupado.apply(
            lambda row: calcular_ref_mercado_itens(row, linha_indicadores_atual, linha_indicadores_anterior, inputs_fixos), axis=1
        )

        # Cálculos finais de Saving
        agrupado['Saving'] = agrupado['Valor_Liquido'] - agrupado['Quantidade'] * agrupado['Referência de Mercado']
        agrupado['Saving %'] = np.where(agrupado['Valor_Liquido'] != 0, agrupado['Saving'] / agrupado['Valor_Liquido'] * 100, 0.0)

        # Prepara o DataFrame final com as colunas esperadas
        resultado_final = agrupado.rename(columns={
            'Código': 'Material',
            'Descricao': 'Descrição do item',
            'Valor_Liquido': 'Valor Total Líquido',
            'Preço Médio Real': 'Preço unitário sem imposto'
        })
        
        resultado_final = _adicionar_data(resultado_final, df_original) # Adiciona a data
        
        final_cols = ['Material', 'Descrição do item', 'Quantidade', 'Valor Total Líquido', 
                      'Preço unitário sem imposto', 'Referência de Mercado', 'Saving', 'Saving %', 'Data']
        
        return resultado_final[final_cols].round(2)

    except Exception as e:
        st.error(f"Erro no processamento de Saving de Itens: {str(e)}")
        import traceback
        st.error(traceback.format_exc())
        return pd.DataFrame()


def processar_loucas(df_original: pd.DataFrame, codigos_ref: list, centros_selecionados: list, ref_file: Path) -> pd.DataFrame:
    """
    Processa os dados para o cálculo do Saving de Louças.
    
    Args:
        df_original (pd.DataFrame): DataFrame original com os dados brutos de louças.
        codigos_ref (list): Lista de códigos de material de referência.
        centros_selecionados (list): Lista de centros selecionados.
        ref_file (Path): Caminho para o arquivo Excel de referência histórica.
        
    Returns:
        pd.DataFrame: DataFrame com os resultados do Saving de Louças.
    """
    try:
        # Etapas de pré-processamento comuns
        df_base = _processar_dados_base(df_original, codigos_ref, centros_selecionados, 'louças')
        
        # Consolidação
        resultado_consolidado = _consolidar_resultados(df_base)
        
        # Adiciona a coluna Data
        resultado_consolidado = _adicionar_data(resultado_consolidado, df_original)
        
        # Busca a inflação do session_state (carregada via carregar_inputs_manuais em app_teste.py)
        inflacao_taxa = st.session_state.get('INFLACAO', 0.0) 

        # Adiciona colunas comparativas específicas para louças
        resultado_final = _adicionar_colunas_comparativas_loucas(resultado_consolidado, ref_file, inflacao_taxa)
        
        final_cols = ['Material', 'Descrição do item', 'Quantidade', 'Valor Total Líquido', 
                      'Preço unitário sem imposto', 'Custo Médio - Ano Anterior', 'Referência de Mercado', 
                      'Saving', 'Saving%', 'Data']

        return resultado_final[final_cols].round(2)

    except Exception as e:
        st.error(f"Erro no processamento de Saving de Louças: {str(e)}")
        import traceback
        st.error(traceback.format_exc())
        return pd.DataFrame()