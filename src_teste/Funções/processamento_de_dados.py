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
        'coluna_busca': 'Código',
        'coluna_retorno': 'Preço Médio',
        'nome_aba': 'Dados' 
    }
}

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
    dias = row['numero_dias'] if pd.notna(row['numero_dias']) else 30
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
    preco_medio_real = row['preco_medio'] if pd.notna(row['preco_medio']) else 0
    mp = row['principaismp']
    indexador_nome = row['indexador']
    codigos = row['codigo']
    # Extrai valores dos inputs fixos de forma segura
    try:
        pct_frete_aquisicao = inputs_fixos['frete_aquisicao_perc'].values[0]
        pct_perda_fusao = inputs_fixos['perda_fusao_perc'].values[0]
        premio_metal_input = inputs_fixos['premio_metal'].values[0] # Prêmio para cálculo de metal
        mo = inputs_fixos['mo'].values[0]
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
        pct_mercado = row['mercado_perc'] if pd.notna(row['mercado_perc']) else 1.0 # Default para 1.0 (100%)

        mdo = row['valor_mes'] if pd.notna(row['valor_mes']) else 0.0

        tbf_estimada = linha_indicadores_atual.get('TBF Estimada', 0.0)
        taxa_financeira_valor = calcular_taxa_financeira_itens(row, mp_anterior, perda_fusao_valor, mdo, tbf_estimada)
        ref_merc = (mp_atual + frete + taxa_financeira_valor + mdo + perda_fusao_valor) * pct_mercado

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
        resultado_df['preco_anterior'] = 0.0
        resultado_df['ref_merc'] = 0.0
        resultado_df['saving'] = 0.0
        resultado_df['saving_perc'] = 0.0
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
            ipc_china_variacao = df_indicadores.iloc[0].get('IPC China', 0.0) / 100
            dolar_variacao = df_indicadores.iloc[0].get('Variação Dólar', 0.0) / 100

            # Tratar caso de NaN ou None para as variações após a divisão por 100
            if pd.isna(ipc_china_variacao):
                ipc_china_variacao = 0.0
                st.warning("IPC China não disponível. Usando 0% para o cálculo.")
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
            resultado_df['preco_anterior'] = 0.0
            resultado_df['ref_merc'] = 0.0
            resultado_df['saving'] = 0.0
            resultado_df['saving_perc'] = 0.0
            return resultado_df

        dados_ref = pd.read_excel(ref_file_path, sheet_name=aba_a_usar)
        col_busca = COLUNAS_COMPARATIVAS['custo_medio_anterior']['coluna_busca'] # 'Código'
        col_retorno = COLUNAS_COMPARATIVAS['custo_medio_anterior']['coluna_retorno'] #'Preço Médio'

        if col_busca not in dados_ref.columns or col_retorno not in dados_ref.columns:
            raise ValueError(f"Colunas '{col_busca}' ou '{col_retorno}' não encontradas na aba '{aba_a_usar}' do arquivo de referência.")
        
        # Limpeza e padronização da coluna 'Material' para mesclagem
        dados_ref['Código'] = dados_ref['Código'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-11:]
        resultado_df['codigo_comparacao'] = resultado_df['codigo'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-11:]

        # Garante que não há NaNs em 'Material' após a limpeza, o que impediria o merge/map
        dados_ref = dados_ref.dropna(subset=['Código'])
        resultado_df = resultado_df.dropna(subset=['codigo_comparacao'])
        
        print(resultado_df.columns)
        
        # Mapeia os custos médios do ano anterior para os materiais atuais
        mapa_custos = dados_ref.set_index('Código')[col_retorno].dropna().to_dict()
        
        resultado_df['preco_anterior'] = resultado_df['codigo_comparacao'].map(mapa_custos).fillna(0.0)
        print(resultado_df.columns)

        # Cálculo da Referência de Mercado para Louças (Custo Médio Anterior + Variação IPC China + Variação Dólar)
        mask = resultado_df['quantidade'] > 0
        resultado_df.loc[mask, 'ref_merc'] = (
            resultado_df.loc[mask, 'preco_anterior'] * (1 + ipc_china_variacao) * (1 + dolar_variacao)
        )
        resultado_df.loc[~mask, 'ref_merc'] = 0.0

        # Cálculo do Saving e Saving %
        resultado_df['saving'] = (resultado_df['ref_merc'] - resultado_df['preco_sem_imposto']) * resultado_df['quantidade']
        resultado_df['saving_perc'] = np.where(
            resultado_df['valor_liquido'] != 0,
            (resultado_df['saving'] / resultado_df['valor_liquido']) * 100,
            0.0
        )

        resultado_df.drop(columns=['codigo_comparacao'], inplace=True, errors='ignore')
        st.success(f"Dados comparativos para louças adicionados com sucesso do arquivo: {ref_file_path.name}!")
        return resultado_df

    except Exception as e:
        st.error(f"Erro detalhado ao processar dados comparativos para louças: {str(e)}")
        
        import traceback
        st.error(traceback.format_exc()) 
        # Retorna o DataFrame original com colunas de saving como NaN/0 em caso de erro
        resultado_df['preco_anterior'] = 0.0
        resultado_df['ref_merc'] = 0.0
        resultado_df['saving'] = 0.0
        resultado_df['saving_perc'] = 0.0
        return resultado_df

# --- Funções Principais de Processamento ---

def processar_itens(df_original: pd.DataFrame, codigos_ref: list, centros_selecionados: list, 
                    df_indicadores: pd.DataFrame, inputs_fixos: pd.DataFrame, referencia: pd.DataFrame, inputs_itens: pd.DataFrame, mes_input, compras_itens: pd.DataFrame) -> pd.DataFrame:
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
        df_base = df_original.copy()
        df_base['Material'] = df_base['Material'].astype(str).str.strip()
        df_base['Material'] = df_base['Material'].str.replace(r'\D+', '', regex=True).str.lstrip('0')
        df_base = df_base[df_base['Material'] != ''] # Remove linhas com material vazio após limpeza
        condicao = df_base['Material'].str.startswith(('10', '11'))
        df_base = df_base[condicao].copy()
        # Agrupamento e cálculo do Preço Médio Real
        agrupado = df_base.groupby(['Material', 'Descrição do item','Centro'], as_index=False).agg(
            valor_liquido=('Valor líquido', 'sum'),
            quantidade=('Quantidade', 'sum'))
        agrupado['preco_sem_imposto'] = np.where(agrupado['quantidade'] > 0, agrupado['valor_liquido'] / agrupado['quantidade'], 0.0)
        # Merge com inputs específicos de itens
        agrupado = agrupado.rename(columns={'Material': 'codigo', 'Descrição do item':'descricao_item'}).astype(str)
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
        compras_itens = compras_itens.rename(columns={'Preço Médio': 'preco_medio', 'Código': 'codigo'})
        compras_itens['codigo'] = compras_itens['codigo'].astype(str)
        compras_itens['codigo'] = compras_itens['codigo'].str.strip().str.lower()
        compras_itens['codigo'] = compras_itens['codigo'].str.replace(r'\.0$', '', regex=True)

        inputs_itens['codigo'] = inputs_itens['codigo'].astype(str)
        inputs_itens['codigo'] = inputs_itens['codigo'].str.strip()
        inputs_itens['codigo'] = inputs_itens['codigo'].str.replace(r'\.0$', '', regex=True)

        agrupado.columns = agrupado.columns.str.strip().str.lower().str.replace('[^a-z0-9_]', '', regex=True)
        compras_itens.columns = compras_itens.columns.str.strip().str.lower().str.replace('[^a-z0-9_]', '', regex=True)
        inputs_itens.columns = inputs_itens.columns.str.strip().str.lower().str.replace('[^a-z0-9_]', '', regex=True)

        coluna_dinamica_mes = f'{mes_input}'.lower() 
        colunas_para_selecionar = ['codigo', 'numero_dias', 'mercado_perc', coluna_dinamica_mes]

        agrupado = agrupado.merge(inputs_itens[colunas_para_selecionar],on="codigo",how="left")
        agrupado = agrupado.rename(columns={coluna_dinamica_mes: 'valor_mes'})

        agrupado = agrupado.merge(compras_itens[['codigo', 'preco_medio']], on="codigo", how="left")

        agrupado = agrupado.merge(referencia[['codigo', 'indexador','principaismp']], on="codigo", how="left")
        
        agrupado['ref_merc'] = agrupado.apply(
            lambda row: calcular_ref_mercado_itens(row, linha_indicadores_atual, linha_indicadores_anterior, inputs_fixos), axis=1
        )
        agrupado['ref_merc']= pd.to_numeric(agrupado['ref_merc'], errors= 'coerce')
        agrupado['quantidade'] = pd.to_numeric(agrupado['quantidade'], errors='coerce')
        agrupado['valor_liquido'] = pd.to_numeric(agrupado['valor_liquido'], errors='coerce')
        # Cálculos finais de Saving
        condicao = (agrupado['ref_merc']>0) & agrupado['ref_merc'].notna()
        agrupado['saving'] = np.where(condicao, agrupado['valor_liquido']-(agrupado['ref_merc']*agrupado['quantidade']),0)
        agrupado['saving_perc'] = np.where(agrupado['valor_liquido'] != 0, (agrupado['saving'] / agrupado['valor_liquido']) * 100, 0)
                                      
        # Prepara o DataFrame final com as colunas esperadas
        agrupado = _adicionar_data(agrupado, df_original) # Adiciona a data
        
        resultado_final = agrupado.rename(columns={
            'Data': 'data',
            'valor_liquido': 'valor_liquido_total',
            'preco_medio': 'preco_anterior'
        })
        print(resultado_final.columns)

        final_cols = ['data', 'codigo', 'descricao_item', 'centro', 'indexador', 'quantidade', 'valor_liquido_total', 
                      'preco_sem_imposto', 'preco_anterior', 'ref_merc', 'saving', 'saving_perc']
        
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
        # df_base = _processar_dados_base(df_original, codigos_ref, centros_selecionados, 'louças')
        df_base = df_original.copy()
        df_base['Material'] = df_base['Material'].astype(str).str.strip()
        df_base['Material'] = df_base['Material'].str.replace(r'\D+', '', regex=True).str.lstrip('0')
        df_base = df_base[df_base['Material'] != ''] # Remove linhas com material vazio após limpeza
        condicao = df_base['Material'].str.startswith('12')
        df_base = df_base[condicao].copy()
        
        # Consolidação
        agrupado = df_base.groupby(['Material', 'Descrição do item','Centro'], as_index=False).agg(
            valor_liquido=('Valor líquido', 'sum'),
            quantidade=('Quantidade', 'sum'))
        agrupado['preco_sem_imposto'] = np.where(agrupado['quantidade'] > 0, agrupado['valor_liquido'] / agrupado['quantidade'], 0.0)
        agrupado = agrupado.rename(columns={'Material': 'codigo', 'Descrição do item':'descricao_item'}).astype(str)
        agrupado['quantidade'] = pd.to_numeric(agrupado['quantidade'], errors='coerce')
        agrupado['valor_liquido'] = pd.to_numeric(agrupado['valor_liquido'], errors='coerce')
        agrupado['preco_sem_imposto'] = pd.to_numeric(agrupado['preco_sem_imposto'], errors='coerce')
        # Adiciona colunas comparativas específicas para louças
        agrupado = _adicionar_colunas_comparativas_loucas(agrupado, ref_file, df_indicadores)

        # Adiciona a coluna Data
        agrupado = _adicionar_data(agrupado, df_original)
        resultado_final = agrupado.rename(columns={
            'Data': 'data',
            'Centro': 'centro',
            'valor_liquido': 'valor_liquido_total'
        })

        final_cols = ['data', 'codigo', 'descricao_item', 'centro', 'quantidade', 'valor_liquido_total', 
                      'preco_sem_imposto', 'preco_anterior', 'ref_merc', 'saving', 'saving_perc']

        return resultado_final[final_cols].round(2)

    except Exception as e:
        st.error(f"Erro no processamento de Saving de Louças: {str(e)}")
        import traceback
        st.error(traceback.format_exc())
        return pd.DataFrame()