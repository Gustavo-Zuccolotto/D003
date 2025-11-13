import pandas as pd
import numpy as np

def serie_saving_mensal(df: pd.DataFrame) -> pd.Series:
    if df.empty:
        return pd.Series(dtype='float64')
    df_valid = df.dropna(subset=['data']).copy()
    df_valid['periodo'] = df_valid['data'].dt.to_period('M').dt.to_timestamp()
    return df_valid.groupby('periodo')['saving'].sum(min_count=1).sort_index()

def kpi_num_produtos(df: pd.DataFrame, periodo_max: pd.Timestamp | None) -> tuple[int, int]:
    if df.empty:
        return 0, 0
    
    # --- CORREÇÃO ---
    # Troca 'item_id' por 'codigo'
    df_valid = df.dropna(subset=['codigo']).copy()
    total_acumulado = df_valid['codigo'].nunique()
    # --- FIM DA CORREÇÃO ---
    
    if periodo_max is None:
        return 0, total_acumulado
    df_mes = df_valid[df_valid['data'].dt.to_period('M') == periodo_max.to_period('M')]
    
    # --- CORREÇÃO ---
    # Troca 'item_id' por 'codigo'
    total_mes = df_mes['codigo'].nunique()
    # --- FIM DA CORREÇÃO ---
    
    return total_mes, total_acumulado

def top10_maiores_saving(df: pd.DataFrame, periodo_max: pd.Timestamp | None) -> pd.DataFrame:
    if df.empty or periodo_max is None:
        return pd.DataFrame(columns=['codigo', 'descricao_item', 'saving'])
    df_mes = df[df['data'].dt.to_period('M') == periodo_max.to_period('M')]
    df_mes = df_mes.dropna(subset=['saving'])

    # --- CORREÇÃO ---
    # Troca 'item_id' por ['codigo', 'descricao_item']
    # Garante que está somando 'saving' e não 'saving_perc_numeric'
    rank = (df_mes.groupby(['codigo', 'descricao_item'])['saving'] 
                .sum(min_count=1)
                .sort_values(ascending=False)
                .head(10)
                .reset_index())
    # --- FIM DA CORREÇÃO ---
    return rank

def top10_menores_saving(df: pd.DataFrame, periodo_max: pd.Timestamp | None) -> pd.DataFrame:
    if df.empty or periodo_max is None:
        return pd.DataFrame(columns=['codigo', 'descricao_item', 'saving'])
    df_mes = df[df['data'].dt.to_period('M') == periodo_max.to_period('M')]
    df_mes = df_mes.dropna(subset=['saving'])
    
    # --- CORREÇÃO ---
    # Troca 'item_id' por ['codigo', 'descricao_item']
    rank = (df_mes.groupby(['codigo', 'descricao_item'])['saving']
                .sum(min_count=1)
                .sort_values(ascending=True)
                .head(10)
                .reset_index())
    # --- FIM DA CORREÇÃO ---
    return rank

# Adicione esta função em Funções/metricas_historico.py
def serie_saving_mensal_ano_anterior(df: pd.DataFrame, periodo_max: pd.Timestamp) -> pd.Series:
    """Calcula a série de saving mensal para o ano anterior ao período máximo."""
    if df.empty or periodo_max is None:
        return pd.Series(dtype='float64')

    ano_anterior = periodo_max.year - 1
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
    kpis_finais = {}

    # Conversões e limpezas
    df_hist['saving'] = pd.to_numeric(df_hist['saving'], errors='coerce').fillna(0)
    df_hist['data'] = pd.to_datetime(df_hist['data'], errors='coerce')

    # === Função auxiliar para variação ===
    def calcular_variacao(saving_atual, saving_anterior):
        """
        Calcula a variação percentual entre atual e anterior.
        Considera sinais negativos e evita divisões por zero.
        """
        if saving_anterior == 0:
            if saving_atual == 0:
                return 0.0
            return np.sign(saving_atual) * 100.0
        else:
            variacao = ((saving_atual - saving_anterior) / abs(saving_anterior)) * 100
            return round(variacao, 2)

    # === Períodos de referência ===
    inicio_ano_atual = periodo_max.replace(month=1, day=1)
    df_ano_atual_ytd = df_hist[(df_hist['data'] >= inicio_ano_atual) & (df_hist['data'] <= periodo_max)]
    kpis_finais['saving_ytd_atual'] = df_ano_atual_ytd['saving'].sum()

    inicio_ano_anterior = inicio_ano_atual - pd.DateOffset(years=1)
    fim_periodo_anterior = periodo_max - pd.DateOffset(years=1)
    df_ano_anterior_ytd = df_hist[(df_hist['data'] >= inicio_ano_anterior) & (df_hist['data'] <= fim_periodo_anterior)]
    kpis_finais['saving_ytd_anterior'] = df_ano_anterior_ytd['saving'].sum()

    # === Cálculo de variação com a função nova ===
    saving_atual = kpis_finais['saving_ytd_atual']
    saving_anterior = kpis_finais['saving_ytd_anterior']
    kpis_finais['variacao_saving_ytd'] = calcular_variacao(saving_atual, saving_anterior)

    # === KPIs mensais ===
    df_mes_inteiro = df_hist[df_hist['data'].dt.to_period('M') == periodo_max.to_period('M')].copy()
    kpis_mensais = calcular_kpis_do_mes(df_mes_inteiro)
    kpis_finais.update(kpis_mensais)

    # === Logs para debug ===
    print("Período atual:", inicio_ano_atual, "→", periodo_max)
    print("Período anterior:", inicio_ano_anterior, "→", fim_periodo_anterior)
    print("Saving atual:", saving_atual)
    print("Saving anterior:", saving_anterior)
    print("Variação (%):", kpis_finais['variacao_saving_ytd'])

    return kpis_finais

def calcular_kpis_do_mes(df_mes: pd.DataFrame) -> dict:
    """
    Recebe um DataFrame JÁ FILTRADO para um mês e calcula os KPIs mensais.
    Esta é a função central para garantir consistência nos cálculos.
    """
    kpis = {}
    
    df_mes['saving'] = pd.to_numeric(df_mes['saving'], errors='coerce').fillna(0)
    df_mes['saving_perc'] = pd.to_numeric(df_mes['saving_perc'], errors='coerce').fillna(0)
    df_mes['ref_merc'] = pd.to_numeric(df_mes['ref_merc'], errors='coerce').fillna(0)

    kpis['valor_total_saving'] = df_mes['saving'].sum()
    kpis['valor_total_consolidado'] = df_mes['valor_liquido_total'].sum()
    kpis['quantidade_total'] = df_mes['quantidade'].sum()

    df_com_saving = df_mes[df_mes['saving'] != 0]
    kpis['media_saving_perc'] = df_com_saving['saving_perc'].mean() if not df_com_saving.empty else 0

    if kpis['quantidade_total'] > 0:
        kpis['preco_medio_global'] = kpis['valor_total_consolidado'] / kpis['quantidade_total']
    else:
        kpis['preco_medio_global'] = 0

    total_itens = df_mes.shape[0]
    itens_com_referencia = (df_mes['ref_merc'] != 0).sum()

    kpis['itens_total'] = total_itens
    kpis['itens_com_saving'] = itens_com_referencia 
    kpis['itens_sem_saving'] = total_itens - itens_com_referencia

    if total_itens > 0:
        kpis['indice_confiabilidade'] = (itens_com_referencia / total_itens) * 100
    else:
        kpis['indice_confiabilidade'] = 0
        
    return kpis

def top10_maiores_saving_perc(df: pd.DataFrame, periodo_max: pd.Timestamp | None) -> pd.DataFrame:
    """Top 10 itens com maior saving_perc"""
    if df.empty or periodo_max is None:
        return pd.DataFrame(columns=['codigo', 'descricao_item', 'saving_perc'])
    df_mes = df[df['data'].dt.to_period('M') == periodo_max.to_period('M')]
    df_mes = df_mes.dropna(subset=['saving_perc'])
    
    df_mes['saving_perc_numeric'] = pd.to_numeric(df_mes['saving_perc'], errors='coerce')
    df_mes = df_mes.dropna(subset=['saving_perc_numeric'])
    
    # --- CORREÇÃO ---
    # Troca 'item_id' por ['codigo', 'descricao_item']
    rank = (df_mes.groupby(['codigo', 'descricao_item'])['saving_perc_numeric']
                .mean()
                .sort_values(ascending=False)
                .head(10)
                .reset_index())
    # --- FIM DA CORREÇÃO ---
    
    rank = rank.rename(columns={'saving_perc_numeric': 'saving_perc'})
    return rank

def top10_menores_saving_perc(df: pd.DataFrame, periodo_max: pd.Timestamp | None) -> pd.DataFrame:
    """Top 10 itens com menor saving_perc"""
    if df.empty or periodo_max is None:
        return pd.DataFrame(columns=['codigo', 'descricao_item', 'saving_perc'])
    df_mes = df[df['data'].dt.to_period('M') == periodo_max.to_period('M')]
    df_mes = df_mes.dropna(subset=['saving_perc'])
    
    df_mes['saving_perc_numeric'] = pd.to_numeric(df_mes['saving_perc'], errors='coerce')
    df_mes = df_mes.dropna(subset=['saving_perc_numeric'])
    
    # --- CORREÇÃO ---
    # Troca 'item_id' por ['codigo', 'descricao_item']
    rank = (df_mes.groupby(['codigo', 'descricao_item'])['saving_perc_numeric']
                .mean()
                .sort_values(ascending=True)
                .head(10)
                .reset_index())
    # --- FIM DA CORREÇÃO ---
    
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

    # --- CORREÇÃO ---
    # Troca 'item_id' por 'codigo' para contar itens únicos
    metricas = df_mes.groupby('centro').agg({
        'codigo': 'nunique',
        'saving': 'sum',
        'valor_liquido_total': 'sum',
        'quantidade': 'sum'
    }).reset_index()
    # --- FIM DA CORREÇÃO ---
    
    metricas.columns = ['Centro', 'Número de Itens', 'Saving Total', 'Valor Consolidado', 'Quantidade Consolidada']
    
    metricas['Número de Itens'] = metricas['Número de Itens'].astype(int)
    metricas['Centro'] = pd.to_numeric(metricas['Centro'], errors='coerce')
    metricas.sort_values('Centro', ascending=True, inplace=True)
    
    return metricas