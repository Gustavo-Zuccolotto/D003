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

def kpis_consolidados(df: pd.DataFrame, periodo_max: pd.Timestamp | None) -> dict:
    """Calcula KPIs consolidados para o período mais recente"""
    if df.empty or periodo_max is None:
        return {
            'valor_total_consolidado': 0,
            'valor_total_saving': 0,
            'indice_confiabilidade': 0,
            'quantidade_total': 0,
            'preco_medio_global': 0,
            'media_saving_perc': 0
        }
    
    df_mes = df[df['data'].dt.to_period('M') == periodo_max.to_period('M')]
    
    # KPIs básicos
    valor_total_consolidado = df_mes['valor_liquido_total'].sum() if 'valor_liquido_total' in df_mes.columns else 0
    valor_total_saving = df_mes['saving'].sum() if 'saving' in df_mes.columns else 0
    quantidade_total = df_mes['quantidade'].sum() if 'quantidade' in df_mes.columns else 0
    
    # Preço médio global
    preco_medio_global = df_mes['preco_sem_imposto'].mean() if 'preco_sem_imposto' in df_mes.columns else 0
    
    # Índice de confiabilidade (itens com ref_merc > 0)
    itens_com_ref = df_mes[df_mes['ref_merc'] > 0]['item_id'].nunique() if 'ref_merc' in df_mes.columns else 0
    total_itens = df_mes['item_id'].nunique()
    indice_confiabilidade = (itens_com_ref / total_itens * 100) if total_itens > 0 else 0
    
    # Média do saving percentual
    df_saving_perc = df_mes.dropna(subset=['saving_perc'])
    if 'saving_perc' in df_saving_perc.columns:
        # Converte para numérico, ignorando valores não numéricos
        saving_perc_numeric = pd.to_numeric(df_saving_perc['saving_perc'], errors='coerce')
        media_saving_perc = saving_perc_numeric.mean() if not saving_perc_numeric.empty else 0
    else:
        media_saving_perc = 0
    
    return {
        'valor_total_consolidado': valor_total_consolidado,
        'valor_total_saving': valor_total_saving,
        'indice_confiabilidade': indice_confiabilidade,
        'quantidade_total': quantidade_total,
        'preco_medio_global': preco_medio_global,
        'media_saving_perc': media_saving_perc
    }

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
    
    metricas = df_mes.groupby('centro').agg({
        'item_id': 'nunique',
        'saving': 'sum',
        'valor_liquido_total': 'sum',
        'quantidade': 'sum'
    }).reset_index()
    
    metricas.columns = ['Centro', 'Qtd Itens', 'Saving Total', 'Valor Total', 'Quantidade Total']
    return metricas.sort_values('Saving Total', ascending=False)