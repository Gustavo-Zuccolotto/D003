print(">>> Módulo 'processamento_de_dados' foi carregado.")
import pandas as pd
import numpy as np
import streamlit as st
from datetime import datetime

MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

def normalizar_codigo(series: pd.Series) -> pd.Series:
    """Normaliza uma série de códigos para um formato padrão."""

    return series.astype(str).str.strip().str.replace(r'\.0$', '', regex=True)

def preparar_df_base(df_original: pd.DataFrame, prefixos_material: tuple) -> pd.DataFrame:
    """Limpa e agrega o DataFrame base, filtrando por prefixos de material."""
    df = df_original.copy()
    df['Material'] = df['Material'].astype(str).str.strip().str.replace(r'\D+', '', regex=True).str.lstrip('0')
    df = df[df['Material'] != '']
    condicao = df['Material'].str.startswith(prefixos_material) # Prefixos de Itens: 10 e 11; Prefixos de Louças: 12
    df = df[condicao].copy()
    agrupado = df.groupby(['Material', 'Descrição do item', 'Centro'], as_index=False).agg(
        valor_liquido=('Valor líquido', 'sum'), # Valor já com as reduções necessárias
        quantidade=('Quantidade', 'sum') # Faz um agrupamento pelo Material, Descrição e Centro, na qual todas as informações devem ser exatamente iguais
    )
    agrupado['preco_sem_imposto'] = np.where(agrupado['quantidade'] > 0, agrupado['valor_liquido'] / agrupado['quantidade'], 0.0) # Valor líquido dividido pela quantidade
    agrupado = agrupado.rename(columns={'Material': 'codigo', 'Descrição do item': 'descricao_item', 'Centro': 'centro'}) # Padronização dos nomes

    return agrupado

def obter_indicadores(df_indicadores: pd.DataFrame):
    """Obtém as linhas de indicadores, retornando uma mensagem de aviso em caso de fallback."""
    atual = df_indicadores.iloc[0]
    mes_anterior_sigla = atual.get('Mês Ref. Anterior', '').lower()
    ano_anterior = atual.get('Ano Ref. Anterior', 0)
    anterior_df = df_indicadores[
        (df_indicadores['Ano'] == ano_anterior) & 
        (df_indicadores['Mês'].str.lower() == mes_anterior_sigla)
    ]
    if anterior_df.empty:
        mensagem = f"Indicadores do mês anterior ({mes_anterior_sigla}/{ano_anterior}) não encontrados. Usando dados do mês atual como fallback."
        return atual, atual, mensagem
    
    return atual, anterior_df.iloc[0], None

def adicionar_data(df: pd.DataFrame, df_original: pd.DataFrame) -> pd.DataFrame:
    """Adiciona uma coluna de data unificada ao DataFrame."""
    primeira_data_valida = pd.to_datetime(df_original.get('Dt Lanct'), dayfirst=True, errors='coerce').dropna().min()
    data_final = primeira_data_valida if pd.notna(primeira_data_valida) else datetime.now()
    df['Data'] = data_final.strftime('%Y-%m-%d') # Puxa a data do mês pelo próprio Relatório mensal

    return df

def calcular_mp_vetorizado(df: pd.DataFrame, linha_indicadores: pd.Series, premio_metal: float) -> pd.Series:
    #Busca os indicadores na planilha auxiliar e assume como variáveis para fazer os cálculos de acordo com a matéria-prima do item
    dolar = linha_indicadores.get('Dólar', 0.0) or 0.0
    cobre = linha_indicadores.get('Cobre', 0.0) or 0.0
    zinco = linha_indicadores.get('Zinco', 0.0) or 0.0
    chumbo = linha_indicadores.get('Chumbo', 0.0) or 0.0
    niquel = linha_indicadores.get('Níquel', 0.0) or 0.0
    paladio = linha_indicadores.get('Paládio', 0.0) or 0.0

    mp_col = df['principaismp'] # Define em qual coluna vai fazer essa busca pela matéria-prima

    condicoes = [mp_col == "Sucata Bronze", 
                 mp_col == "Sucata Latao", 
                 mp_col == "Liga Forja (CuZnPb)", 
                 mp_col == "Liga CLA (CuZnPb)", 
                 mp_col == "Liga baixo chumbo (CuZnPb)", 
                 mp_col.isin(["Liga fio máq. 63/37 (CuZnPb)", "Liga cartucho 70/30 (CuZnPb)", "Liga fio máq. 65/35 (CuZnPb)", "Liga fio máq. 67/33 (CuZnPb)"]), 
                 mp_col.isin(["Corpo hidrometro", "Cobre"]), 
                 mp_col == "Níquel", 
                 mp_col == "Paládio", 
                 mp_col == "Zinco"]
    
    resultados = [cobre * dolar * 0.75 / 1000, 
                  cobre * dolar * 0.8 / 1000, 
                  (((cobre * 0.59) + (zinco * 0.39) + (chumbo * 0.02)) * dolar) * 1.18 / 1000, 
                  (((cobre * 0.61) + (zinco * 0.36) + (chumbo * 0.03)) * dolar) * 1.18 / 1000, 
                  (((cobre * 0.62) + (zinco * 0.36) + (chumbo * 0.02)) * dolar) * 1.18 / 1000, 
                  (((cobre * 0.63) + (zinco * 0.37)) * dolar) * 1.18 / 1000, 
                  (cobre * dolar) / 1000, 
                  (niquel * dolar) / 1000,
                  (paladio * dolar * 5.1) / 31.1035,
                  (zinco + premio_metal) * dolar / 1000]
    
    return np.select(condicoes, resultados, default=0.0) # Faz a busca pela função select, na qual a 1º posição de condicoes vai ser relacionada a 1º posição de resultados

def calcular_ref_mercado_vetorizado(df: pd.DataFrame, ind_atual: pd.Series, ind_anterior: pd.Series, inputs_fixos: pd.DataFrame) -> pd.DataFrame:
    # Busca os parâmetros fixos na planilha de "Inputs_Manuais", na aba "Fixos"
    pct_frete_aquisicao = inputs_fixos['frete_aquisicao_perc'].iloc[0]
    pct_perda_fusao = inputs_fixos['perda_fusao_perc'].iloc[0]
    premio_metal = inputs_fixos['premio_metal'].iloc[0]

    tbf_estimada = ind_atual.get('TBF Estimada', 0.0)

    # Puxa as informações advindas dos merges feitos com outras planilhas
    df['preco_anterior'] = df['preco_anterior'].fillna(0)
    df['mercado_perc'] = df['mercado_perc'].fillna(100.0)
    df['valor_mes'] = df['valor_mes'].fillna(0)
    df['numero_dias'] = df['numero_dias'].fillna(30)
    # Aplica a condição da existência de Principais MP para fazer a diferenciação no cálculo de ref_merc
    condicao_tem_mp = df['principaismp'].notna() & (df['principaismp'] != "")

    variacao_map = {idx.replace('Variação ', ''): val for idx, val in ind_atual.items() if isinstance(idx, str) and idx.startswith('Variação ') and pd.notna(val)} 
    variacao_aplicada = df['indexador'].map(variacao_map).fillna(0)
    # Cálculo de ref_merc em casos de que não há Principais MP
    ref_merc_sem_mp = df['preco_anterior'] * (1 + variacao_aplicada)
    # Cálculo de todos os parâmetros necessários para construção da ref_merc
    mp_atual = calcular_mp_vetorizado(df, ind_atual, premio_metal) 
    mp_anterior = calcular_mp_vetorizado(df, ind_anterior, premio_metal) 
    frete = mp_anterior * pct_frete_aquisicao 
    perda_fusao_valor = mp_anterior * pct_perda_fusao
    mdo = df['valor_mes']
    tbf_decimal = tbf_estimada / 100 if pd.notna(tbf_estimada) else 0.0
    fator_tempo = df['numero_dias'] / 30.0
    taxa_composta = (1 + tbf_decimal) ** fator_tempo - 1
    taxa_financeira_valor = (mp_anterior + perda_fusao_valor + mdo) * taxa_composta
    # Cálculo de ref_merc em casos de que há Principais MP
    ref_merc_com_mp = (mp_atual + frete + taxa_financeira_valor + mdo + perda_fusao_valor) * (df['mercado_perc'])
    # Define qual método de cálculo vai ser utilizado e retorna a coluna calculada
    df['ref_merc'] = np.where(condicao_tem_mp, ref_merc_com_mp, ref_merc_sem_mp)

    return df

# @st.cache_data
def processar_itens_refatorado(df_original, df_indicadores, inputs_fixos, referencia, inputs_itens, compras_itens, mes_input, ano_input):
    # Define quais são os prefixos a serem buscados na planilha do Relatório Mensal
    df_processado = preparar_df_base(df_original, prefixos_material=('10', '11'))
    # Guarda baseline para checagem de explosão de linhas após merges
    df_processado_baseline = df_processado.copy()
    # Busca os indicadores necessários, mês do relatório e o anterior
    ind_atual, ind_anterior, _ = obter_indicadores(df_indicadores)
    # Normaliza a coluna código para conseguir fazer o merge e ter o match de informações
    inputs_itens['codigo'] = normalizar_codigo(inputs_itens['codigo'])
    compras_itens['codigo'] = normalizar_codigo(compras_itens['Código'])
    referencia = referencia.rename(columns={'material': 'codigo', 'unamed8': 'principaismp'})
    print(f"COLUNAS DO DATAFRAME 'referencia': {referencia.columns.tolist()}")
    referencia['codigo'] = normalizar_codigo(referencia['codigo'])
    # Padronização de nomenclatura
    compras_itens = compras_itens.rename(columns={'Preço Médio': 'preco_anterior'})
    # Busca o mês de input do usuário e faz a busca dentro de Inputs_Manuais para fazer a busca de MO daquele mês
    col_mes_dinamica = f'{MESES_MAP[mes_input]}' 
    
    # Verifica se a coluna existe no DataFrame
    if col_mes_dinamica not in inputs_itens.columns:
        st.error(f"Coluna '{col_mes_dinamica}' não encontrada no arquivo de Inputs Manuais. Colunas disponíveis: {list(inputs_itens.columns)}")
        return pd.DataFrame()
    
    inputs_selecionados = (
        inputs_itens[['codigo', 'numero_dias', 'mercado_perc', col_mes_dinamica]]
            .rename(columns={col_mes_dinamica: 'valor_mes'})
            .drop_duplicates(subset=['codigo'], keep='first')
    )
    # Deduplica tabelas de lookup para evitar merges muitos-para-muitos
    compras_dedup = compras_itens[['codigo', 'preco_anterior']].drop_duplicates(subset=['codigo'], keep='first')
    referencia_dedup = referencia[['codigo', 'indexador', 'principaismp']].drop_duplicates(subset=['codigo'], keep='first')
    # Faz um merge entre as colunas necessárias de Inputs_Manuais (aba Itens) com o df_processado
    dupes_inputs = inputs_itens['codigo'].duplicated(keep=False).sum()
    dupes_compras = compras_itens['codigo'].duplicated(keep=False).sum()
    dupes_ref = referencia['codigo'].duplicated(keep=False).sum()
    print(f"[DEBUG] Duplicates by codigo -> inputs_itens: {dupes_inputs}, compras_itens: {dupes_compras}, referencia: {dupes_ref}")
    
    df_processado = (
        df_processado
            .merge(inputs_selecionados, on="codigo", how="left")
            .merge(compras_dedup, on="codigo", how="left")
            .merge(referencia_dedup, on="codigo", how="left")
    )
    # Checagem de explosão de linhas pós-merge
    if len(df_processado) > len(df_processado_baseline) * 1.05:
        print(f"[WARN] Linhas pularam de {len(df_processado_baseline)} para {len(df_processado)} após merges. Verifique duplicados nos joins.")
    # Faz a requisição para o cálculo de ref_merc
    df_processado = calcular_ref_mercado_vetorizado(df_processado, ind_atual, ind_anterior, inputs_fixos)
    # Garante que ref_merc, quantidade e valor_liquido sejam numéricos para efetuar os cálculos de saving
    df_processado[['ref_merc', 'quantidade', 'valor_liquido']] = df_processado[['ref_merc', 'quantidade', 'valor_liquido']].apply(pd.to_numeric, errors='coerce')
    # Cria a condição de cálculo de saving, para excluir os casos em que não há valores de comparação
    condicao_saving = (df_processado['ref_merc'] > 0) & df_processado['ref_merc'].notna()
    # Faz o cálculo de saving na qual faz a subtração da multiplicação do preço calculado de ref_merc pela quantidade comprada daquele mês pelo valor líquido total 
    df_processado['saving'] = np.where(condicao_saving, (df_processado['ref_merc'] * df_processado['quantidade']) - df_processado['valor_liquido'], 0)
    # Evita cálculos com divisão 
    denominador_saving_perc = df_processado['valor_liquido'].replace(0, np.nan)
    df_processado['saving_perc'] = (df_processado['saving'] / denominador_saving_perc) * 100
    df_processado['saving'] = df_processado['saving'].round(2)
    df_processado['saving_perc'] = df_processado['saving_perc'].round(2)

     # >>> INÍCIO DA ALTERAÇÃO <<<
    # Condição para verificar a ausência de preço anterior
    condicao_sem_calculo = (df_processado['preco_anterior'] <= 0) | (df_processado['ref_merc'] <= 0)

# Aplica np.nan onde o saving não pôde ser calculado
    df_processado.loc[condicao_sem_calculo, 'saving'] = np.nan
    df_processado.loc[condicao_sem_calculo, 'saving_perc'] = np.nan
# --- FIM DA ALTERAÇÃO ---

    df_processado = adicionar_data(df_processado, df_original)
    # >>> FIM DA ALTERAÇÃO <<<


    df_processado = adicionar_data(df_processado, df_original)

    df_processado = df_processado.rename(columns={'Data': 'data', 'valor_liquido': 'valor_liquido_total'})

    final_cols = ['data', 'codigo', 'descricao_item', 'centro', 'indexador', 'quantidade', 'valor_liquido_total', 
                  'preco_sem_imposto', 'preco_anterior', 'ref_merc', 'saving', 'saving_perc']
    
    for col in final_cols:
        if col not in df_processado.columns: df_processado[col] = np.nan

       # Arredonda apenas colunas numéricas para evitar erros
    cols_to_round = df_processado[final_cols].select_dtypes(include=np.number).columns.tolist()
    df_processado[cols_to_round] = df_processado[cols_to_round].round(2)

    return df_processado[final_cols]


# --- LÓGICA DE PROCESSAMENTO PARA LOUÇAS ---

def calcular_saving_loucas_vetorizado(df: pd.DataFrame, df_indicadores: pd.DataFrame) -> pd.DataFrame:
    ipc_china_variacao = df_indicadores.iloc[0].get('IPC China', 0.0) 
    dolar_variacao = df_indicadores.iloc[0].get('Variação Dólar', 0.0) 

    ipc_china_variacao = 0.0 if pd.isna(ipc_china_variacao) else ipc_china_variacao
    dolar_variacao = 0.0 if pd.isna(dolar_variacao) else dolar_variacao

    df['preco_anterior'] = pd.to_numeric(df['preco_anterior'], errors='coerce').fillna(0)
    df['preco_sem_imposto'] = pd.to_numeric(df['preco_sem_imposto'], errors='coerce').fillna(0)
    df['quantidade'] = pd.to_numeric(df['quantidade'], errors='coerce').fillna(0)
    df['valor_liquido_total'] = pd.to_numeric(df['valor_liquido_total'], errors='coerce').fillna(0)

    df['ref_merc'] = df['preco_anterior'] * (1 + ipc_china_variacao) * (1 + dolar_variacao)
    df['saving'] = (df['ref_merc'] - df['preco_sem_imposto']) * df['quantidade']
    df['saving_perc'] = np.where(df['valor_liquido_total'] != 0, (df['saving'] / df['valor_liquido_total']) * 100, 0.0)

    df.loc[df['quantidade'] <= 0, ['ref_merc', 'saving', 'saving_perc']] = 0.0

    df['saving'] = df['saving'].round(2)
    df['saving_perc'] = df['saving_perc'].round(2)
    

    # >>> INÍCIO DA ALTERAÇÃO <<<
    # Condição para verificar a ausência de preço anterior
    condicao_sem_preco_anterior = df['preco_anterior'] <= 0

    # Converte colunas para 'object' para aceitar o caractere '-'
    condicao_sem_preco_anterior = df['preco_anterior'] <= 0

# Aplica np.nan onde o saving não pôde ser calculado, mas a quantidade é positiva
    df.loc[(condicao_sem_preco_anterior) & (df['quantidade'] > 0), 'saving'] = np.nan
    df.loc[(condicao_sem_preco_anterior) & (df['quantidade'] > 0), 'saving_perc'] = np.nan
# --- FIM DA ALTERAÇÃO ---

    return df

# @st.cache_data
def processar_loucas_refatorado(df_original: pd.DataFrame, dados_ref_loucas: pd.DataFrame, df_indicadores: pd.DataFrame) -> pd.DataFrame:
    df_processado = preparar_df_base(df_original, prefixos_material=('12'))

    df_processado['codigo_comparacao'] = df_processado['codigo'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-11:]
    dados_ref_loucas['codigo_comparacao'] = dados_ref_loucas['Código'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-11:]

    df_processado = pd.merge(df_processado, dados_ref_loucas[['codigo_comparacao', 'preco_anterior']], on='codigo_comparacao', how='left')

    df_processado['preco_anterior'] = df_processado['preco_anterior'].fillna(0)

    df_processado = df_processado.rename(columns={'valor_liquido': 'valor_liquido_total'})

    df_processado = calcular_saving_loucas_vetorizado(df_processado, df_indicadores)

    df_processado = adicionar_data(df_processado, df_original)

    df_processado = df_processado.rename(columns={'Data': 'data', 'Centro': 'centro'})

    final_cols = ['data', 'codigo', 'descricao_item', 'centro', 'quantidade', 'valor_liquido_total',
                  'preco_sem_imposto', 'preco_anterior', 'ref_merc', 'saving', 'saving_perc']

    for col in final_cols:
        if col not in df_processado.columns: df_processado[col] = 0

        # Arredonda apenas colunas numéricas para evitar erros
    cols_to_round = df_processado[final_cols].select_dtypes(include=np.number).columns.tolist()
    df_processado[cols_to_round] = df_processado[cols_to_round].round(2)

    return df_processado[final_cols]