# import pandas as pd
# import streamlit as st
# from datetime import datetime

# # Constantes para configuração
# COLUNAS_OBRIGATORIAS = ['Material', 'Centro', 'Quantidade', 'Preço unitário']
# COLUNAS_IMPOSTOS = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
# GRUPOS_ESPECIAIS = {'10': '21'}  # Mapeamento de grupos para consolidação

# def processar_itens(dados, codigos_ref, centros_selecionados):
#     return _processar_dados(dados, codigos_ref, centros_selecionados, tipo='itens')

# def processar_loucas(dados, codigos_ref, centros_selecionados):
#     return _processar_dados(dados, codigos_ref, centros_selecionados, tipo='loucas')

# def _processar_dados(dados, codigos_ref, centros_selecionados, tipo):
#     try:
#         # 1. Validação inicial
#         dados_filtrados = _validar_e_preparar_dados(dados.copy(), COLUNAS_OBRIGATORIAS)
        
#         # 2. Filtros específicos por tipo
#         if tipo == 'itens':
#             dados_filtrados = _aplicar_filtro_iva(dados_filtrados, manter_com_f=True)
#         else:
#             dados_filtrados = _aplicar_filtro_iva(dados_filtrados, manter_com_f=False)
        
#         # 3. Processamento de valores
#         dados_filtrados = _processar_valores(dados_filtrados)
        
#         # 4. Processamento de grupos especiais
#         dados_filtrados = _processar_grupos_especiais(dados_filtrados, GRUPOS_ESPECIAIS)
        
#         # 5. Filtros finais
#         dados_filtrados = _aplicar_filtros_finais(dados_filtrados, codigos_ref, centros_selecionados)
        
#         # 6. Consolidação e formatação
#         resultado = _consolidar_resultados(dados_filtrados)
#         resultado = _adicionar_data(resultado, dados)
        
#         return resultado.round(2)
        
#     except Exception as e:
#         st.error(f"Erro no processamento ({tipo}): {str(e)}")
#         return pd.DataFrame()

# # Funções auxiliares (mantendo todas as funcionalidades originais)
# def _validar_e_preparar_dados(dados, colunas_obrigatorias):
#     """Verifica colunas obrigatórias e prepara dados"""
#     for col in colunas_obrigatorias:
#         if col not in dados.columns:
#             raise ValueError(f"Coluna obrigatória ausente: {col}")
    
#     # Processamento padrão do Material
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
#     # Conversão de unidades
#     if 'Unidade de medida' in dados.columns:
#         mask_mil = dados['Unidade de medida'].isin(['MIL', 'MI'])
#         mask_ct = dados['Unidade de medida'] == 'CT'
        
#         dados.loc[mask_mil, 'Preço unitário'] /= 1000
#         dados.loc[mask_mil, 'Quantidade'] *= 1000
#         dados.loc[mask_ct, 'Preço unitário'] /= 100
#         dados.loc[mask_ct, 'Quantidade'] *= 100
    
#     # Cálculo de totais
#     dados['Valor Total'] = dados['Quantidade'] * dados['Preço unitário']
    
#     # Cálculo de impostos (com fallback para 0)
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

#--------------------------------------------------------------

# import pandas as pd
# import streamlit as st
# from datetime import datetime

# Constantes para configuração
# COLUNAS_OBRIGATORIAS = ['Material', 'Centro', 'Quantidade', 'Preço unitário']
# COLUNAS_IMPOSTOS = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
# GRUPOS_ESPECIAIS = {'10': '21'}  # Mapeamento de grupos para consolidação
# COLUNAS_COMPARATIVAS = {
#     'custo_medio_anterior': {
#         'planilha_ref': 'Compras 2023',
#         'coluna_busca': 'Material',
#         'coluna_retorno': 'E'  # Coluna E da planilha de referência
#     }
# }
# INFLACAO = 0.04  
# CAMBIO = -0.02   

# def processar_itens(dados, codigos_ref, centros_selecionados, ref_file=None):
#     return _processar_dados(dados, codigos_ref, centros_selecionados, 'itens', ref_file)

# def processar_loucas(dados, codigos_ref, centros_selecionados, ref_file=None):
#     return _processar_dados(dados, codigos_ref, centros_selecionados, 'louças', ref_file)

# def _processar_dados(dados, codigos_ref, centros_selecionados, tipo, ref_file=None):
#     try:
#         1. Validação inicial
#         dados_filtrados = _validar_e_preparar_dados(dados.copy(), COLUNAS_OBRIGATORIAS)
        
#         2. Filtros específicos por tipo
#         if tipo == 'itens':
#             dados_filtrados = _aplicar_filtro_iva(dados_filtrados, manter_com_f=True)
#         else:
#             dados_filtrados = _aplicar_filtro_iva(dados_filtrados, manter_com_f=False)
        
#         3. Processamento de valores
#         dados_filtrados = _processar_valores(dados_filtrados)
        
#         4. Processamento de grupos especiais
#         dados_filtrados = _processar_grupos_especiais(dados_filtrados, GRUPOS_ESPECIAIS)
        
#         5. Filtros finais
#         dados_filtrados = _aplicar_filtros_finais(dados_filtrados, codigos_ref, centros_selecionados)
        
#         6. Consolidação e formatação
#         resultado = _consolidar_resultados(dados_filtrados)
#         resultado = _adicionar_data(resultado, dados)
        
#         7. Adicionar colunas comparativas apenas para louças
#         if tipo == 'louças':
#             resultado = _adicionar_colunas_comparativas(resultado, ref_file)

        
#         return resultado.round(2)
        
#     except Exception as e:
#         st.error(f"Erro no processamento ({tipo}): {str(e)}")
#         return pd.DataFrame()

# def _adicionar_colunas_comparativas(resultado, ref_file):
#     """Adiciona colunas comparativas com dados históricos"""
#     if ref_file is None:
#         return resultado
    
#     try:
#         Carregar dados de referência
#         dados_ref = pd.read_excel(ref_file, sheet_name=COLUNAS_COMPARATIVAS['custo_medio_anterior']['planilha_ref'])
        
#         Mapear colunas
#         col_busca = COLUNAS_COMPARATIVAS['custo_medio_anterior']['coluna_busca']
#         col_retorno = COLUNAS_COMPARATIVAS['custo_medio_anterior']['coluna_retorno']
        
#         Converter para string para garantir matching
#         dados_ref[col_busca] = dados_ref[col_busca].astype(str).str.strip()
#         resultado['Material'] = resultado['Material'].astype(str).str.strip()
        
#         Criar dicionário de mapeamento
#         mapa_custos = dados_ref.set_index(col_busca)[col_retorno].to_dict()
        
#         Adicionar coluna de custo médio anterior
#         resultado['Custo Médio - Ano Anterior'] = resultado['Material'].map(mapa_custos)
        
#         Calcular referência de mercado
#         resultado['Referencia de Mercado'] = resultado.apply(
#             lambda row: 0 if row['Quantidade'] == 0 
#             else row['Custo Médio - Ano Anterior'] * (1 + INFLACAO) * (1 + CAMBIO),
#             axis=1
#         )
        
#         return resultado
#     except Exception as e:
#         st.error(f"Erro ao processar dados comparativos: {str(e)}")
#         return resultado

# def _validar_e_preparar_dados(dados, colunas_obrigatorias):
#     """Verifica colunas obrigatórias e prepara dados"""
#     for col in colunas_obrigatorias:
#         if col not in dados.columns:
#             raise ValueError(f"Coluna obrigatória ausente: {col}")
    
#     Processamento padrão do Material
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
#     Conversão de unidades
#     if 'Unidade de medida' in dados.columns:
#         mask_mil = dados['Unidade de medida'].isin(['MIL', 'MI'])
#         mask_ct = dados['Unidade de medida'] == 'CT'
        
#         dados.loc[mask_mil, 'Preço unitário'] /= 1000
#         dados.loc[mask_mil, 'Quantidade'] *= 1000
#         dados.loc[mask_ct, 'Preço unitário'] /= 100
#         dados.loc[mask_ct, 'Quantidade'] *= 100
    
#     Cálculo de totais
#     dados['Valor Total'] = dados['Quantidade'] * dados['Preço unitário']
    
#     Cálculo de impostos (com fallback para 0)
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

# ----------------------------------------

import pandas as pd
import streamlit as st
from datetime import datetime

#Constantes para configuração
COLUNAS_OBRIGATORIAS = ['Material', 'Centro', 'Quantidade', 'Preço unitário']
COLUNAS_IMPOSTOS = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
GRUPOS_ESPECIAIS = {'10': '21'}  # Mapeamento de grupos para consolidação
COLUNAS_COMPARATIVAS = {
    'custo_medio_anterior': {
        'planilha_ref': 'Compras 2023',
        'coluna_busca': 'Material',
        'coluna_retorno': 'Preço Médio' 
    }
}
INFLACAO = 0.04 
CAMBIO = -0.02   

def processar_itens(dados, codigos_ref, centros_selecionados):
    """Processa dados para itens (sem colunas comparativas)"""
    return _processar_dados(dados, codigos_ref, centros_selecionados, tipo='itens')

def processar_loucas(dados, codigos_ref, centros_selecionados, ref_file=None):
    """Processa dados para louças (inclui colunas comparativas se ref_file fornecido)"""
    return _processar_dados(dados, codigos_ref, centros_selecionados, tipo='loucas', ref_file=ref_file)

def _processar_dados(dados, codigos_ref, centros_selecionados, tipo, ref_file=None):
    try:
        #1. Validação inicial
        dados_filtrados = _validar_e_preparar_dados(dados.copy(), COLUNAS_OBRIGATORIAS)
        
        #2. Filtros específicos por tipo
        if tipo == 'itens':
            dados_filtrados = _aplicar_filtro_iva(dados_filtrados, manter_com_f=True)
        else:
            dados_filtrados = _aplicar_filtro_iva(dados_filtrados, manter_com_f=False)
        
        #3. Processamento de valores
        dados_filtrados = _processar_valores(dados_filtrados)
        
        #4. Processamento de grupos especiais
        dados_filtrados = _processar_grupos_especiais(dados_filtrados, GRUPOS_ESPECIAIS)
        
        #5. Filtros finais
        dados_filtrados = _aplicar_filtros_finais(dados_filtrados, codigos_ref, centros_selecionados)
        
        #6. Consolidação e formatação
        resultado = _consolidar_resultados(dados_filtrados)
        resultado = _adicionar_data(resultado, dados)
        
        #7. Adicionar colunas comparativas apenas para louças se ref_file fornecido
        if tipo == 'loucas' and ref_file is not None:
            resultado = _adicionar_colunas_comparativas(resultado, ref_file)
        
        return resultado.round(2)
        
    except Exception as e:
        st.error(f"Erro no processamento ({tipo}): {str(e)}")
        return pd.DataFrame()


def _adicionar_colunas_comparativas(resultado, ref_file):
    """Adiciona colunas comparativas com dados históricos"""
    try:
        # Verificar se o arquivo de referência foi fornecido
        if ref_file is None:
            st.warning("Arquivo de referência não fornecido para comparação histórica.")
            return resultado

        # Carregar o arquivo Excel e verificar abas disponíveis
        xls = pd.ExcelFile(ref_file)
        planilhas_disponiveis = xls.sheet_names
        
        # Verificar se a aba 'Compras 2023' existe
        aba_ref = COLUNAS_COMPARATIVAS['custo_medio_anterior']['planilha_ref']
        if aba_ref not in planilhas_disponiveis:
            st.error(f"A aba '{aba_ref}' não foi encontrada no arquivo de referência. Abas disponíveis: {', '.join(planilhas_disponiveis)}")
            return resultado

        # Carregar dados de referência
        dados_ref = pd.read_excel(ref_file, sheet_name=aba_ref)
        
        # Verificar se as colunas necessárias existem
        col_busca = COLUNAS_COMPARATIVAS['custo_medio_anterior']['coluna_busca']
        col_retorno = COLUNAS_COMPARATIVAS['custo_medio_anterior']['coluna_retorno']
        
        if col_busca not in dados_ref.columns:
            st.error(f"Coluna de busca '{col_busca}' não encontrada na aba '{aba_ref}'")
            return resultado
            
        if col_retorno not in dados_ref.columns:
            st.error(f"Coluna de retorno '{col_retorno}' não encontrada na aba '{aba_ref}'")
            return resultado

        # Processar os dados de referência
        dados_ref['Material'] = dados_ref['Material'].astype(str).str.extract(r'(\d+)')[0].str[:8]
        dados_ref = dados_ref.dropna(subset=['Material'])
        
        # Processar os códigos no resultado para compatibilidade (últimos 8 dígitos)
        resultado['Material_Comparacao'] = resultado['Material'].astype(str).str.replace(r'\D+', '', regex=True).str[-8j:]
        
        # Criar dicionário de mapeamento
        mapa_custos = dados_ref.dropna(subset=[col_retorno]).set_index('Material')[col_retorno].to_dict()

        resultado['Material_Comparacao'] = resultado['Material'].astype(str).str.replace(r'\\D+', '', regex=True).str[-8:]
        dados_ref['Material'] = dados_ref['Material'].astype(str).str.replace(r'\\D+', '', regex=True).str[-8:]

        mapa_custos = dados_ref.set_index('Material')[col_retorno].dropna().to_dict()

        # Checar se alguma chave do resultado aparece no dicionário
        chaves_validas = resultado['Material_Comparacao'].isin(mapa_custos.keys())
        st.write("Qtd de correspondências encontradas:", chaves_validas.sum())

        
        # Adicionar colunas ao resultado
        resultado['Custo Médio - Ano Anterior'] = resultado['Material_Comparacao'].map(mapa_custos).fillna(0)
        
        # Calcular referência de mercado apenas para itens com quantidade > 0
        mask = resultado['Quantidade'] > 0
        resultado.loc[mask, 'Referência de Mercado'] = (
            resultado.loc[mask, 'Custo Médio - Ano Anterior'] * 
            (1 + INFLACAO) * 
            (1 + CAMBIO)
        )
        resultado.loc[~mask, 'Referência de Mercado'] = 0
        
        # Remover coluna temporária
        resultado.drop(columns=['Material_Comparacao'], inplace=True)
        
        st.success("Dados comparativos adicionados com sucesso!")
        return resultado

    except Exception as e:
        st.error(f"Erro detalhado ao processar dados comparativos: {str(e)}")
        return resultado

def _validar_e_preparar_dados(dados, colunas_obrigatorias):
    """Verifica colunas obrigatórias e prepara dados"""
    for col in colunas_obrigatorias:
        if col not in dados.columns:
            raise ValueError(f"Coluna obrigatória ausente: {col}")
    
    #Processamento padrão do Material
    dados['Material'] = dados['Material'].astype(str).str.strip()
    dados['Material'] = dados['Material'].str.replace(r'\D+', '', regex=True).str.lstrip('0')
    dados = dados[dados['Material'] != '']
    
    return dados

def _aplicar_filtro_iva(dados, manter_com_f=True):
    """Aplica filtro de IVA conforme configuração"""
    if 'Código do IVA' in dados.columns:
        filtro = dados['Código do IVA'].astype(str).str.startswith('F')
        return dados[filtro if manter_com_f else ~filtro]
    return dados

def _processar_valores(dados):
    """Processa valores monetários e quantidades"""
    #Conversão de unidades
    if 'Unidade de medida' in dados.columns:
        mask_mil = dados['Unidade de medida'].isin(['MIL', 'MI'])
        mask_ct = dados['Unidade de medida'] == 'CT'
        
        dados.loc[mask_mil, 'Preço unitário'] /= 1000
        dados.loc[mask_mil, 'Quantidade'] *= 1000
        dados.loc[mask_ct, 'Preço unitário'] /= 100
        dados.loc[mask_ct, 'Quantidade'] *= 100
    
    #Cálculo de totais
    dados['Valor Total'] = dados['Quantidade'] * dados['Preço unitário']
    
    #Cálculo de impostos (com fallback para 0)
    for imposto in COLUNAS_IMPOSTOS:
        if imposto not in dados.columns:
            dados[imposto] = 0.0
    
    dados['Valor Total Líquido'] = dados['Valor Total'] - dados[COLUNAS_IMPOSTOS].sum(axis=1)
    
    return dados

def _processar_grupos_especiais(dados, grupos_especiais):
    """Processa grupos especiais (10+21) conforme mapeamento"""
    dados['Grupo'] = dados['Material'].astype(str).str[:2]
    dados['Código Restante'] = dados['Material'].astype(str).str[2:]
    dados['Chave'] = dados['N° da Nota'].astype(str) + '_' + dados['Código Restante']
    
    for grupo_principal, grupo_secundario in grupos_especiais.items():
        grupo_principal = str(grupo_principal)
        grupo_secundario = str(grupo_secundario)
        
        if grupo_principal in dados['Grupo'].values and grupo_secundario in dados['Grupo'].values:
            grupo_p = dados[dados['Grupo'] == grupo_principal].copy()
            grupo_s = dados[dados['Grupo'] == grupo_secundario].copy()
            
            soma_s = grupo_s.groupby('Chave')['Valor Total Líquido'].sum().reset_index(name=f'Soma_{grupo_secundario}')
            grupo_p = grupo_p.merge(soma_s, on='Chave', how='left')
            grupo_p['Valor Total Líquido'] += grupo_p[f'Soma_{grupo_secundario}'].fillna(0)
            
            dados = pd.concat([
                grupo_p.drop(columns=[f'Soma_{grupo_secundario}']),
                dados[~dados['Chave'].isin(grupo_s['Chave']) & 
                ~dados['Chave'].isin(grupo_p['Chave'])]
            ], ignore_index=True)
    
    return dados

def _aplicar_filtros_finais(dados, codigos_ref, centros_selecionados):
    """Aplica filtros finais por código e centro"""
    filtro_centros = dados['Centro'].astype(str).isin([str(c) for c in centros_selecionados])
    filtro_material = dados['Material'].astype(str).isin([str(c) for c in codigos_ref])
    return dados[filtro_centros & filtro_material]

def _consolidar_resultados(dados):
    """Consolida resultados por material"""
    consolidado = dados.groupby(['Material', 'Descrição do item']).agg(
        Valor_Total=('Valor Total Líquido', 'sum'),
        Quantidade_Total=('Quantidade', 'sum')
    ).reset_index()
    
    consolidado['Preço Unitário sem Imposto'] = (
        consolidado['Valor_Total'] / consolidado['Quantidade_Total']
    )
    
    return consolidado.rename(columns={
        'Valor_Total': 'Valor Total Líquido',
        'Quantidade_Total': 'Quantidade'
    }).sort_values('Valor Total Líquido', ascending=False)

def _adicionar_data(resultado, dados_originais):
    """Adiciona coluna de data com fallback inteligente"""
    if 'Dt Lanct' in dados_originais.columns:
        try:
            resultado['Data'] = pd.to_datetime(
                dados_originais['Dt Lanct'],
                dayfirst=True,
                errors='coerce'
            ).dt.strftime('%d/%m/%Y')
        except:
            resultado['Data'] = datetime.now().strftime('%d/%m/%Y')
    else:
        resultado['Data'] = datetime.now().strftime('%d/%m/%Y')
    
    return resultado

