import pandas as pd

def serie_saving_mensal(df: pd.DataFrame) -> pd.Series:
    if df.empty:
        return pd.Series(dtype='float64')
    df_valid = df.dropna(subset=['data']).copy()
    df_valid['periodo'] = df_valid['data'].dt.to_period('M').dt.to_timestamp()
    return df_valid.groupby('periodo')['saving'].sum(min_count=1).sort_index()

def kpi_num_produtos(df: pd.DataFrame, periodo_max: pd.Timestamp | None) -> tuple[int, int]:
    if df.empty:
        return 0, 0
    df_valid = df.dropna(subset=['item_id']).copy()
    total_acumulado = df_valid['item_id'].nunique()
    if periodo_max is None:
        return 0, total_acumulado
    df_mes = df_valid[df_valid['data'].dt.to_period('M') == periodo_max.to_period('M')]
    total_mes = df_mes['item_id'].nunique()
    return total_mes, total_acumulado

def top10_maiores_saving(df: pd.DataFrame, periodo_max: pd.Timestamp | None) -> pd.DataFrame:
    if df.empty or periodo_max is None:
        return pd.DataFrame(columns=['item_id', 'saving'])
    df_mes = df[df['data'].dt.to_period('M') == periodo_max.to_period('M')]
    df_mes = df_mes.dropna(subset=['saving'])
    rank = (df_mes.groupby('item_id')['saving']
                 .sum(min_count=1)
                 .sort_values(ascending=False)
                 .head(10)
                 .reset_index())
    return rank

def top10_menores_saving(df: pd.DataFrame, periodo_max: pd.Timestamp | None) -> pd.DataFrame:
    if df.empty or periodo_max is None:
        return pd.DataFrame(columns=['item_id', 'saving'])
    df_mes = df[df['data'].dt.to_period('M') == periodo_max.to_period('M')]
    df_mes = df_mes.dropna(subset=['saving'])
    rank = (df_mes.groupby('item_id')['saving']
                 .sum(min_count=1)
                 .sort_values(ascending=True)
                 .head(10)
                 .reset_index())
    return rank

# Adicione esta função em Funções/metricas_historico.py

def serie_saving_mensal_ano_anterior(df: pd.DataFrame, periodo_max: pd.Timestamp) -> pd.Series:
    """Calcula a série de saving mensal para o ano anterior ao período máximo."""
    if df.empty or periodo_max is None:
        return pd.Series(dtype='float64')

    # Calcula o ano anterior com base no período máximo
    ano_anterior = periodo_max.year - 1
    
    # Filtra o DataFrame para conter apenas os dados do ano anterior
    df_ano_anterior = df[df['data'].dt.year == ano_anterior].copy()
    
    if df_ano_anterior.empty:
        return pd.Series(dtype='float64')
        
    df_ano_anterior['periodo'] = df_ano_anterior['data'].dt.to_period('M').dt.to_timestamp()
    
    return df_ano_anterior.groupby('periodo')['saving'].sum(min_count=1).sort_index()


# Em Funções/metricas_historico.py

def kpis_consolidados(df_hist: pd.DataFrame, periodo_max: pd.Timestamp) -> dict:
    """
    Calcula KPIs YTD e chama a função central para os KPIs do mês.
    Usado principalmente pelo Dashboard Histórico e PDF.
    """
    # Dicionário final de KPIs
    kpis_finais = {}

    # --- LÓGICA YTD (permanece a mesma) ---
    df_hist['saving'] = pd.to_numeric(df_hist['saving'], errors='coerce').fillna(0)
    
    inicio_ano_atual = periodo_max.replace(month=1, day=1)
    df_ano_atual_ytd = df_hist[(df_hist['data'] >= inicio_ano_atual) & (df_hist['data'] <= periodo_max)]
    kpis_finais['saving_ytd_atual'] = df_ano_atual_ytd['saving'].sum()

    inicio_ano_anterior = inicio_ano_atual - pd.DateOffset(years=1)
    fim_periodo_anterior = periodo_max - pd.DateOffset(years=1)
    df_ano_anterior_ytd = df_hist[(df_hist['data'] >= inicio_ano_anterior) & (df_hist['data'] <= fim_periodo_anterior)]
    kpis_finais['saving_ytd_anterior'] = df_ano_anterior_ytd['saving'].sum()

    saving_atual = kpis_finais['saving_ytd_atual']
    saving_anterior = kpis_finais['saving_ytd_anterior']

    if saving_anterior != 0:
        variacao = ((saving_atual - saving_anterior) / saving_anterior) * 100
    elif saving_atual > 0: variacao = 100.0
    else: variacao = 0.0
    kpis_finais['variacao_saving_ytd'] = variacao
    
    # --- CÁLCULOS PARA O MÊS ATUAL ---
    # Filtra os dados do mês inteiro
    df_mes_inteiro = df_hist[df_hist['data'].dt.to_period('M') == periodo_max.to_period('M')].copy()
    
    # Chama a função central para calcular os KPIs do mês
    kpis_mensais = calcular_kpis_do_mes(df_mes_inteiro)
    
    # Adiciona os KPIs mensais ao dicionário final
    kpis_finais.update(kpis_mensais)
    
    return kpis_finais

# Adicione esta NOVA função em Funções/metricas_historico.py

def calcular_kpis_do_mes(df_mes: pd.DataFrame) -> dict:
    """
    Recebe um DataFrame JÁ FILTRADO para um mês e calcula os KPIs mensais.
    Esta é a função central para garantir consistência nos cálculos.
    """
    kpis = {}
    
    # Garante que as colunas para cálculo sejam numéricas
    df_mes['saving'] = pd.to_numeric(df_mes['saving'], errors='coerce').fillna(0)
    df_mes['saving_perc'] = pd.to_numeric(df_mes['saving_perc'], errors='coerce').fillna(0)
    df_mes['ref_merc'] = pd.to_numeric(df_mes['ref_merc'], errors='coerce').fillna(0)

    # Cálculos dos KPIs
    kpis['valor_total_saving'] = df_mes['saving'].sum()
    kpis['valor_total_consolidado'] = df_mes['valor_liquido_total'].sum()
    kpis['quantidade_total'] = df_mes['quantidade'].sum()

    # Média de saving_perc apenas dos itens que tiveram saving
    df_com_saving = df_mes[df_mes['saving'] != 0]
    kpis['media_saving_perc'] = df_com_saving['saving_perc'].mean() if not df_com_saving.empty else 0

    if kpis['quantidade_total'] > 0:
        kpis['preco_medio_global'] = kpis['valor_total_consolidado'] / kpis['quantidade_total']
    else:
        kpis['preco_medio_global'] = 0

    # LÓGICA UNIFICADA E CORRETA DO ÍNDICE DE CONFIABILIDADE
    total_itens = df_mes.shape[0]
    itens_com_referencia = (df_mes['ref_merc'] != 0).sum()

    kpis['itens_total'] = total_itens
    kpis['itens_com_saving'] = itens_com_referencia # "Itens com saving" = Itens com base de cálculo
    kpis['itens_sem_saving'] = total_itens - itens_com_referencia

    if total_itens > 0:
        kpis['indice_confiabilidade'] = (itens_com_referencia / total_itens) * 100
    else:
        kpis['indice_confiabilidade'] = 0
        
    return kpis

def top10_maiores_saving_perc(df: pd.DataFrame, periodo_max: pd.Timestamp | None) -> pd.DataFrame:
    """Top 10 itens com maior saving_perc"""
    if df.empty or periodo_max is None:
        return pd.DataFrame(columns=['item_id', 'saving_perc'])
    df_mes = df[df['data'].dt.to_period('M') == periodo_max.to_period('M')]
    df_mes = df_mes.dropna(subset=['saving_perc'])
    
    # Converte saving_perc para numérico, ignorando valores não numéricos
    df_mes['saving_perc_numeric'] = pd.to_numeric(df_mes['saving_perc'], errors='coerce')
    df_mes = df_mes.dropna(subset=['saving_perc_numeric'])
    
    rank = (df_mes.groupby('item_id')['saving_perc_numeric']
                 .mean()
                 .sort_values(ascending=False)
                 .head(10)
                 .reset_index())
    rank = rank.rename(columns={'saving_perc_numeric': 'saving_perc'})
    return rank

def top10_menores_saving_perc(df: pd.DataFrame, periodo_max: pd.Timestamp | None) -> pd.DataFrame:
    """Top 10 itens com menor saving_perc"""
    if df.empty or periodo_max is None:
        return pd.DataFrame(columns=['item_id', 'saving_perc'])
    df_mes = df[df['data'].dt.to_period('M') == periodo_max.to_period('M')]
    df_mes = df_mes.dropna(subset=['saving_perc'])
    
    # Converte saving_perc para numérico, ignorando valores não numéricos
    df_mes['saving_perc_numeric'] = pd.to_numeric(df_mes['saving_perc'], errors='coerce')
    df_mes = df_mes.dropna(subset=['saving_perc_numeric'])
    
    rank = (df_mes.groupby('item_id')['saving_perc_numeric']
                 .mean()
                 .sort_values(ascending=True)
                 .head(10)
                 .reset_index())
    rank = rank.rename(columns={'saving_perc_numeric': 'saving_perc'})
    return rank

def metricas_centros(df: pd.DataFrame, periodo_max: pd.Timestamp | None) -> pd.DataFrame:
    """Métricas por centro para o período mais recente"""
    if df.empty or periodo_max is None:
        return pd.DataFrame()
    df_mes = df[df['data'].dt.to_period('M') == periodo_max.to_period('M')]
    
    if 'centro' not in df_mes.columns:
        return pd.DataFrame()
    
    df_mes['saving'] = pd.to_numeric(df_mes['saving'], errors='coerce').fillna(0)
    df_mes['valor_liquido_total'] = pd.to_numeric(df_mes['valor_liquido_total'], errors='coerce').fillna(0)
    df_mes['quantidade'] = pd.to_numeric(df_mes['quantidade'], errors='coerce').fillna(0)

    metricas = df_mes.groupby('centro').agg({
        'item_id': 'nunique',
        'saving': 'sum',
        'valor_liquido_total': 'sum',
        'quantidade': 'sum'
    }).reset_index()
    
    metricas.columns = ['Centro', 'Número de Itens', 'Saving Total', 'Valor Consolidado', 'Quantidade Consolidada']
    
    # 2. Convert 'Centro' to numeric to ensure correct sorting
    metricas['Número de Itens'] = metricas['Número de Itens'].astype(int)
    metricas['Centro'] = pd.to_numeric(metricas['Centro'], errors='coerce')
    
    # 3. Now, sort the DataFrame by the 'Centro' column
    # The 'inplace=True' argument modifies the DataFrame directly
    metricas.sort_values('Centro', ascending=True, inplace=True)
    
    return metricas