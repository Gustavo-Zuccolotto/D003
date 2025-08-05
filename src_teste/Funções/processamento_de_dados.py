import pandas as pd
import numpy as np
import streamlit as st
from datetime import datetime
from pathlib import Path

# --- Constantes do Projeto ---
COLUNAS_OBRIGATORIAS = ['Material', 'Centro', 'Quantidade', 'Preço unitário']
COLUNAS_IMPOSTOS = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
GRUPOS_ESPECIAIS = {'10': '21'} 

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
    
    df_copy = df.copy() #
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
        df_copy['Chave'] = df_copy['Material'] 
    else:
        # Cria uma chave única por nota e material para identificar itens relacionados
        df_copy['Chave'] = df_copy['N° da Nota'].astype(str) + '_' + df_copy['Material'].astype(str).str[2:]

    df_copy['Grupo'] = df_copy['Material'].astype(str).str[:2]
    
    processed_df_parts = []

    handled_claves = set()

    for grupo_principal, grupo_secundario in grupos_especiais_map.items():
        grupo_principal_str = str(grupo_principal)
        grupo_secundario_str = str(grupo_secundario)

        relevant_rows = df_copy[
            (df_copy['Grupo'] == grupo_principal_str) | 
            (df_copy['Grupo'] == grupo_secundario_str)
        ].copy()

        for chave in relevant_rows['Chave'].unique():
            if chave in handled_claves:
                continue 

            subset_chave = relevant_rows[relevant_rows['Chave'] == chave].copy()

            is_principal_in_subset = grupo_principal_str in subset_chave['Grupo'].values
            is_secundario_in_subset = grupo_secundario_str in subset_chave['Grupo'].values

            if is_principal_in_subset and is_secundario_in_subset:

                soma_secundaria = subset_chave[subset_chave['Grupo'] == grupo_secundario_str]['Valor Total Líquido'].sum()
                

                grupo_p_rows = subset_chave[subset_chave['Grupo'] == grupo_principal_str].copy()
                if not grupo_p_rows.empty:
                    grupo_p_rows['Valor Total Líquido'] += soma_secundaria
                    processed_df_parts.append(grupo_p_rows)
                
                handled_claves.add(chave) 
            elif is_principal_in_subset: 
                processed_df_parts.append(subset_chave[subset_chave['Grupo'] == grupo_principal_str].copy())
                handled_claves.add(chave)
            elif is_secundario_in_subset: 
                processed_df_parts.append(subset_chave[subset_chave['Grupo'] == grupo_secundario_str].copy())
                handled_claves.add(chave)
    
    # Concatena as partes processadas
    if processed_df_parts:
        processed_special_groups = pd.concat(processed_df_parts, ignore_index=True)
    else:
        processed_special_groups = pd.DataFrame(columns=df_copy.columns) # Retorna vazio se nada foi processado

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
    dolar = linha_indicadores.get('Dólar', 0.0) or 0.0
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
    preco_medio_real = row['Preço Compras'] if pd.notna(row['Preço Compras']) else 0
    mp = row['principaismp']
    indexador_nome = row['indexador']
    codigos = row['Código']
    # Extrai valores dos inputs fixos de forma segura
    try:
        pct_frete_aquisicao = inputs_fixos['% Frete de Aquisição'].values[0]
        pct_perda_fusao = inputs_fixos['% Perda de Fusão'].values[0]
        premio_metal_input = inputs_fixos['Prêmio Metal'].values[0] # Prêmio para cálculo de metal
        mo = inputs_fixos['MO'].values[0]
    except IndexError:
        st.warning("Parâmetros de 'Inputs Fixos' não encontrados. Verifique os nomes das linhas.")
        pct_frete_aquisicao = 0.0
        pct_perda_fusao = 0.0
        premio_metal_input = 0.0

    idx_col_name = f"Variação {indexador_nome}"
    idx_value = linha_indicadores_atual.get(idx_col_name) # Já é a variação percentual
    idx = idx_value / 100 if pd.notna(idx_value) else 0.0

    if pd.isna(mp) or mp == "":
        return preco_medio_real * (1 + idx)
    else:
        mp_atual = calcular_mp_metais(mp, linha_indicadores_atual, premio_metal_input)
        mp_anterior = calcular_mp_metais(mp, linha_indicadores_anterior, premio_metal_input)
        
        frete = mp_anterior * pct_frete_aquisicao
        perda_fusao_valor = mp_anterior * pct_perda_fusao
        pct_mercado = row['% Mercado'] if pd.notna(row['% Mercado']) else 1.0 # Default para 1.0 (100%)

        mdo = row['valor_mes'] if pd.notna(row['valor_mes']) else 0.0

        tbf_estimada = linha_indicadores_atual.get('TBF Estimada', 0.0)
        taxa_financeira_valor = calcular_taxa_financeira_itens(row, mp_anterior, perda_fusao_valor, mdo, tbf_estimada)
        ref_merc = (mp_atual + frete + taxa_financeira_valor + mdo + perda_fusao_valor) * pct_mercado

        if str(codigos).strip().startswith('10001010000'): # Use uma comparação mais flexível
            print(f"Valor da variável 'codigos': '{codigos}' | Tipo: {type(codigos)}") # <-- VERIFIQUE O TIPO
            print(f"O valor de preço anterior é {preco_medio_real}")
            print(f"O valor do indexador é {idx_value}")
            print(f"O valor de mp ATUAL é {mp_atual}")
            print(f"O valor de mp ANTERIOR é {mp_anterior}")
            print(f"A porcentagem do do frete é {pct_frete_aquisicao}")
            print(f"O valor do frete é {frete}")
            print(f"O valor da pct_fusao é {pct_perda_fusao}")
            print(f"O valor da perda de fusão é {perda_fusao_valor}")
            print(f"O valor do pct_mercado é {pct_mercado}")
            print(f"O valor do mdo é {mdo}")
            print(f"O valor da taxa financeira é {taxa_financeira_valor}")
            print(f"O valor de ref_merc é {ref_merc}")
        return ref_merc


# Em processamento_de_dados.py

def _adicionar_colunas_comparativas_loucas(resultado_df: pd.DataFrame, ref_file_path: Path, df_indicadores: pd.DataFrame) -> pd.DataFrame:
    """
    Adiciona colunas comparativas ('Custo Médio - Ano Anterior', 'Referência de Mercado',
    'Saving', 'Saving%') para o processamento de louças.
    
    Args:
        resultado_df (pd.DataFrame): DataFrame consolidado das louças.
        ref_file_path (Path): Caminho para o arquivo Excel de referência histórica.
        df_indicadores (pd.DataFrame): DataFrame com indicadores econômicos e variações (incluindo IPC China e Variação Dólar).
        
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
        # === INÍCIO DO BLOCO DE OBTENÇÃO DE INDICADORES ===
        # Garante que as variáveis de variação estejam definidas antes de serem usadas.
        if df_indicadores.empty:
            st.warning("DataFrame de indicadores econômicos vazio. Variações de IPC China e Dólar serão 0.")
            ipc_china_variacao = 0.0
            dolar_variacao = 0.0
        else:
            # df_indicadores.iloc[0] refere-se à primeira linha, que deve conter as variações
            # get() é seguro para colunas que podem faltar, retornando um valor padrão
            ipc_china_variacao = df_indicadores.iloc[0].get('Variação IPC China (%)', 0.0) / 100
            dolar_variacao = df_indicadores.iloc[0].get('Variação Dólar', 0.0) / 100

            # Tratar caso de NaN ou None para as variações após a divisão por 100
            if pd.isna(ipc_china_variacao):
                ipc_china_variacao = 0.0
                st.warning("Variação IPC China não disponível. Usando 0% para o cálculo.")
            if pd.isna(dolar_variacao):
                dolar_variacao = 0.0
                st.warning("Variação Dólar não disponível. Usando 0% para o cálculo.")
        # === FIM DO BLOCO DE OBTENÇÃO DE INDICADORES ===

        xls = pd.ExcelFile(ref_file_path)
        aba_ref_esperada = COLUNAS_COMPARATIVAS['custo_medio_anterior']['nome_aba']

        aba_a_usar = None # Inicializa aba_a_usar
        if aba_ref_esperada in xls.sheet_names:
            aba_a_usar = aba_ref_esperada
        elif xls.sheet_names: # Se a aba esperada não existe, tenta a primeira disponível
            aba_a_usar = xls.sheet_names[0]
            st.warning(f"A aba '{aba_ref_esperada}' não foi encontrada no arquivo '{ref_file_path.name}'. Usando a primeira aba disponível: '{aba_a_usar}'.")
        else: # Se não há nenhuma aba
            st.error(f"Nenhuma aba encontrada no arquivo '{ref_file_path.name}'.")
            # Retorna o DataFrame original com colunas de saving como NaN/0
            resultado_df['Custo Médio - Ano Anterior'] = 0.0
            resultado_df['Referência de Mercado'] = 0.0
            resultado_df['Saving'] = 0.0
            resultado_df['Saving%'] = 0.0
            return resultado_df

        dados_ref = pd.read_excel(ref_file_path, sheet_name=aba_a_usar)
        col_busca = COLUNAS_COMPARATIVAS['custo_medio_anterior']['coluna_busca'] # 'Material'
        col_retorno = COLUNAS_COMPARATIVAS['custo_medio_anterior']['coluna_retorno'] 

        if col_busca not in dados_ref.columns or col_retorno not in dados_ref.columns:
            raise ValueError(f"Colunas '{col_busca}' ou '{col_retorno}' não encontradas na aba '{aba_a_usar}' do arquivo de referência.")

        # Limpeza e padronização da coluna 'Material' para mesclagem
        dados_ref['Material'] = dados_ref['Material'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-11:]
        resultado_df['Material_Comparacao'] = resultado_df['Material'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-11:]

        # Garante que não há NaNs em 'Material' após a limpeza, o que impediria o merge/map
        dados_ref = dados_ref.dropna(subset=['Material'])
        resultado_df = resultado_df.dropna(subset=['Material_Comparacao'])

        # Mapeia os custos médios do ano anterior para os materiais atuais
        mapa_custos = dados_ref.set_index('Material')[col_retorno].dropna().to_dict()
        resultado_df['Custo Médio - Ano Anterior'] = resultado_df['Material_Comparacao'].map(mapa_custos).fillna(0.0)

        # Cálculo da Referência de Mercado para Louças (Custo Médio Anterior + Variação IPC China + Variação Dólar)
        mask = resultado_df['Quantidade'] > 0
        resultado_df.loc[mask, 'Referência de Mercado'] = (
            resultado_df.loc[mask, 'Custo Médio - Ano Anterior'] * (1 + ipc_china_variacao) * (1 + dolar_variacao)
        )
        resultado_df.loc[~mask, 'Referência de Mercado'] = 0.0

        # Cálculo do Saving e Saving %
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
                    df_indicadores: pd.DataFrame, inputs_fixos: pd.DataFrame, teste: pd.DataFrame, inputs_itens: pd.DataFrame, mes_input, compras_itens: pd.DataFrame) -> pd.DataFrame:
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
        # df_base = _processar_dados_base(df_original, codigos_ref, centros_selecionados, 'itens')
        df_base = df_original
        df_base['Material'] = df_base['Material'].astype(str).str.strip()
        df_base['Material'] = df_base['Material'].str.replace(r'\D+', '', regex=True).str.lstrip('0')
        df_base = df_base[df_base['Material'] != ''] # Remove linhas com material vazio após limpeza
        contagem = df_base['Material'].value_counts()
        print(contagem)
        # Agrupamento e cálculo do Preço Médio Real
        agrupado = df_base.groupby(['Material', 'Descrição do item','Centro'], as_index=False).agg(
            Valor_Liquido=('Valor líquido', 'sum'),
            Quantidade=('Quantidade', 'sum')
        )
        print(agrupado.head())
        # agrupado = agrupado.rename(columns={"Material": "Código"})
        agrupado['Preço Médio Atual'] = np.where(agrupado['Quantidade'] > 0, agrupado['Valor_Liquido'] / agrupado['Quantidade'], 0.0)
        
        # Merge com inputs específicos de itens
        agrupado = agrupado.rename(columns={'Material': 'Código'}).astype(str) # Renomeia para 'Código' para merge com inputs_itens
        # Obtém as linhas de indicadores atual e anterior para cálculo da referência
        mes_atual_sigla = df_indicadores['Mês'].iloc[0].lower()
        ano_atual_indicador = df_indicadores['Ano'].iloc[0]
        linha_indicadores_atual = df_indicadores[
            (df_indicadores['Ano'] == ano_atual_indicador) & 
            (df_indicadores['Mês'].str.lower() == mes_atual_sigla)
        ].iloc[0] # Assume que sempre haverá uma linha para o mês atual
        # print(linha_indicadores_atual)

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
        compras_itens['Código'] = compras_itens['Código'].astype(str)
        compras_itens['Código'] = compras_itens['Código'].str.strip().str.lower()
        compras_itens['Código'] = compras_itens['Código'].str.replace(r'\.0$', '', regex=True)

        inputs_itens['Código'] = inputs_itens['Código'].astype(str)
        inputs_itens['Código'] = inputs_itens['Código'].str.strip().str.lower()
        inputs_itens['Código'] = inputs_itens['Código'].str.replace(r'\.0$', '', regex=True)

        agrupado['Código'] = agrupado['Código'].str.strip().str.lower()
        agrupado['Código'] = agrupado['Código'].str.replace(r'\.0$', '', regex=True)

        teste = teste.rename(columns={"itensref": "Código"})

        print(agrupado.columns.tolist())

        coluna_dinamica_mes = f'{mes_input}' 
        colunas_para_selecionar = ['Código', 'Número de dias', '% Mercado', coluna_dinamica_mes]

        agrupado = agrupado.merge(inputs_itens[colunas_para_selecionar],on="Código",how="left")
        agrupado = agrupado.rename(columns={coluna_dinamica_mes: 'valor_mes'})

        print(agrupado.columns.tolist())

        agrupado = agrupado.merge(compras_itens[['Código', 'Preço Compras']], on="Código", how="left")
        agrupado = agrupado.merge(teste[['Código', 'indexador','principaismp']], on="Código", how="left")
        
        agrupado['Referência de Mercado'] = agrupado.apply(
            lambda row: calcular_ref_mercado_itens(row, linha_indicadores_atual, linha_indicadores_anterior, inputs_fixos), axis=1
        )
        agrupado['Quantidade'] = pd.to_numeric(agrupado['Quantidade'], errors='coerce')
        agrupado['Valor_Liquido'] = pd.to_numeric(agrupado['Valor_Liquido'], errors='coerce')
        # Cálculos finais de Saving
        if agrupado['Referência de Mercado'] != "":
            agrupado['Saving'] = agrupado['Valor_Liquido'] - (agrupado['Quantidade'] * agrupado['Referência de Mercado']) 
            agrupado['Saving %'] = np.where(agrupado['Valor_Liquido'] != 0, agrupado['Saving'] / agrupado['Valor_Liquido'] * 100, 0.0)
        else:
            agrupado['Saving'] == 0
            agrupado['Saving %'] == 0
        # Prepara o DataFrame final com as colunas esperadas
        resultado_final = agrupado.rename(columns={
            'Código': 'Material',
            'Descricao': 'Descrição do item',
            'Valor_Liquido': 'Valor Total Líquido',
            'Preço Médio Atual': 'Preço unitário sem imposto',
            'Preço Compras': 'Preço anterior',
            'indexador': 'Indexador'
        })
        
        resultado_final = _adicionar_data(resultado_final, df_original) # Adiciona a data
        
        final_cols = ['Data', 'Material', 'Descrição do item', 'Centro', 'Indexador', 'Quantidade', 'Valor Total Líquido', 
                      'Preço unitário sem imposto', 'Preço anterior', 'Referência de Mercado', 'Saving', 'Saving %']
        
        return resultado_final[final_cols].round(2)

    except Exception as e:
        st.error(f"Erro no processamento de Saving de Itens: {str(e)}")
        import traceback
        st.error(traceback.format_exc())
        return pd.DataFrame()


def processar_loucas(df_original: pd.DataFrame, codigos_ref: list, centros_selecionados: list, ref_file: Path, df_indicadores: pd.DataFrame) -> pd.DataFrame:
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
        resultado_final = _adicionar_colunas_comparativas_loucas(resultado_consolidado, ref_file, df_indicadores)
        
        final_cols = ['Material', 'Descrição do item', 'Quantidade', 'Valor Total Líquido', 
                      'Preço unitário sem imposto', 'Custo Médio - Ano Anterior', 'Referência de Mercado', 
                      'Saving', 'Saving%', 'Data']

        return resultado_final[final_cols].round(2)

    except Exception as e:
        st.error(f"Erro no processamento de Saving de Louças: {str(e)}")
        import traceback
        st.error(traceback.format_exc())
        return pd.DataFrame()