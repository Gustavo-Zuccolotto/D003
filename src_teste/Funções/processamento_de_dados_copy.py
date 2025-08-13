import pandas as pd
import numpy as np
import streamlit as st # Supondo que você continue usando o Streamlit para erros

# Função auxiliar para centralizar a limpeza de códigos
def _normalizar_codigo(series: pd.Series) -> pd.Series:
    """Normaliza uma série de códigos para um formato padrão."""
    return series.astype(str).str.strip().str.replace(r'\.0$', '', regex=True)

def _preparar_df_base(df_original: pd.DataFrame) -> pd.DataFrame:
    """Limpa e agrega o DataFrame base de itens."""
    df = df_original.copy()
    df['Material'] = df['Material'].astype(str).str.strip()
    df['Material'] = df['Material'].str.replace(r'\D+', '', regex=True).str.lstrip('0')
    df = df[df['Material'] != '']
    df = df[df['Material'].str.startswith(('10', '11'))].copy()
    
    agrupado = df.groupby(['Material', 'Descrição do item', 'Centro'], as_index=False).agg(
        valor_liquido=('Valor líquido', 'sum'),
        quantidade=('Quantidade', 'sum')
    )
    
    agrupado['preco_sem_imposto'] = np.where(agrupado['quantidade'] > 0, agrupado['valor_liquido'] / agrupado['quantidade'], 0.0)
    agrupado = agrupado.rename(columns={'Material': 'codigo', 'Descrição do item': 'descricao_item', 'Centro': 'centro'})
    
    return agrupado

def _obter_indicadores(df_indicadores: pd.DataFrame):
    """Obtém as linhas de indicadores para o mês atual e anterior."""
    mes_atual_sigla = df_indicadores['Mês'].iloc[0].lower()
    ano_atual = df_indicadores['Ano'].iloc[0]
    atual = df_indicadores[(df_indicadores['Ano'] == ano_atual) & (df_indicadores['Mês'].str.lower() == mes_atual_sigla)].iloc[0]
    
    mes_anterior_sigla = df_indicadores['Mês Ref. Anterior'].iloc[0].lower()
    ano_anterior = df_indicadores['Ano Ref. Anterior'].iloc[0]
    anterior_df = df_indicadores[(df_indicadores['Ano'] == ano_anterior) & (df_indicadores['Mês'].str.lower() == mes_anterior_sigla)]
    
    if anterior_df.empty:
        # Em vez de chamar st.warning, crie a mensagem
        mensagem = f"Indicadores do mês anterior ({mes_anterior_sigla}/{ano_anterior}) não encontrados. Usando dados do mês atual como fallback."
        # Retorne a mensagem junto com os dados de fallback
        return atual, atual, mensagem
    
    # Se tudo deu certo, a mensagem é None
    return atual, anterior_df.iloc[0], None

def _calcular_mp_vetorizado(df: pd.DataFrame, linha_indicadores: pd.Series, premio_metal: float) -> pd.Series:
    """
    Calcula o preço da Matéria-Prima (MP) de metais de forma vetorizada para todo o DataFrame.
    """
    # Extrai valores escalares dos indicadores
    dolar = linha_indicadores.get('Dólar', 0.0) or 0.0
    cobre = linha_indicadores.get('Cobre', 0.0) or 0.0
    zinco = linha_indicadores.get('Zinco', 0.0) or 0.0
    chumbo = linha_indicadores.get('Chumbo', 0.0) or 0.0
    niquel = linha_indicadores.get('Níquel', 0.0) or 0.0
    paladio = linha_indicadores.get('Paládio', 0.0) or 0.0
    
    mp_col = df['principaismp']
    
    condicoes = [
        mp_col == "Sucata Bronze",
        mp_col == "Sucata Latao",
        mp_col == "Liga Forja (CuZnPb)",
        mp_col == "Liga CLA (CuZnPb)",
        mp_col == "Liga baixo chumbo (CuZnPb)",
        mp_col.isin(["Liga fio máq. 63/37 (CuZnPb)", "Liga cartucho 70/30 (CuZnPb)",
                     "Liga fio máq. 65/35 (CuZnPb)", "Liga fio máq. 67/33 (CuZnPb)"]),
        mp_col.isin(["Corpo hidrometro", "Cobre"]),
        mp_col == "Níquel",
        mp_col == "Paládio",
        mp_col == "Zinco"
    ]
    
    resultados = [
        cobre * dolar * 0.75 / 1000,
        cobre * dolar * 0.8 / 1000,
        (((cobre * 0.59) + (zinco * 0.39) + (chumbo * 0.02)) * dolar) * 1.18 / 1000,
        (((cobre * 0.61) + (zinco * 0.36) + (chumbo * 0.03)) * dolar) * 1.18 / 1000,
        (((cobre * 0.62) + (zinco * 0.36) + (chumbo * 0.02)) * dolar) * 1.18 / 1000,
        (((cobre * 0.63) + (zinco * 0.37)) * dolar) * 1.18 / 1000,
        (cobre * dolar) / 1000,
        (niquel * dolar) / 1000,
        paladio * dolar * 5.1 / 31.1035,
        (zinco + premio_metal) * dolar / 1000
    ]
    
    return np.select(condicoes, resultados, default=0.0)

def _calcular_ref_mercado_vetorizado(df: pd.DataFrame, ind_atual: pd.Series, ind_anterior: pd.Series, inputs_fixos: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula a Referência de Mercado de forma totalmente vetorizada, substituindo o .apply().
    """
    # --- 1. Extrair Parâmetros Fixos (são escalares, aplicam-se a todos) ---
    pct_frete_aquisicao = inputs_fixos['frete_aquisicao_perc'].iloc[0]
    pct_perda_fusao = inputs_fixos['perda_fusao_perc'].iloc[0]
    premio_metal = inputs_fixos['premio_metal'].iloc[0]
    tbf_estimada = ind_atual.get('TBF Estimada', 0.0)
    
    # --- 2. Preparar colunas de trabalho, tratando valores nulos ---
    df['preco_anterior'] = df['preco_anterior'].fillna(0)
    df['mercado_perc'] = df['mercado_perc'].fillna(100.0) # Assume 100% se não especificado
    df['valor_mes'] = df['valor_mes'].fillna(0)
    df['numero_dias'] = df['numero_dias'].fillna(30) # Default de 30 dias

    # --- 3. Lógica principal dividida em duas vias (com MP e sem MP) ---
    condicao_tem_mp = df['principaismp'].notna() & (df['principaismp'] != "")

    # --- 3.1. Cálculo para itens SEM Matéria-Prima Principal ---
    # Cria um mapa de 'Indexador' para seu valor de variação. Ex: {'IPCA': 0.5, 'INCC': 0.8}
    variacao_map = {
        idx.replace('Variação ', ''): val / 100.0
        for idx, val in ind_atual.items() if isinstance(idx, str) and idx.startswith('Variação ') and pd.notna(val)
    }
    # Mapeia a variação para cada linha com base no seu indexador
    variacao_aplicada = df['indexador'].map(variacao_map).fillna(0)
    ref_merc_sem_mp = df['preco_anterior'] * (1 + variacao_aplicada)

    # --- 3.2. Cálculo para itens COM Matéria-Prima Principal ---
    # Calcula MP para os dois períodos de forma vetorizada
    mp_atual = _calcular_mp_vetorizado(df, ind_atual, premio_metal)
    mp_anterior = _calcular_mp_vetorizado(df, ind_anterior, premio_metal)
    
    # Calcula componentes intermediários de forma vetorizada
    frete = mp_anterior * pct_frete_aquisicao
    perda_fusao_valor = mp_anterior * pct_perda_fusao
    mdo = df['valor_mes']

    # Vetoriza o cálculo da taxa financeira
    tbf_decimal = tbf_estimada / 100 if pd.notna(tbf_estimada) else 0.0
    fator_tempo = df['numero_dias'] / 30.0
    taxa_composta = (1 + tbf_decimal) ** fator_tempo - 1
    taxa_financeira_valor = (mp_anterior + perda_fusao_valor + mdo) * taxa_composta
    
    # Calcula o valor final da referência de mercado para esta via
    ref_merc_com_mp = (mp_atual + frete + taxa_financeira_valor + mdo + perda_fusao_valor) * (df['mercado_perc'] / 100.0)
    
    # --- 4. Combina os dois resultados usando np.where ---
    df['ref_merc'] = np.where(condicao_tem_mp, ref_merc_com_mp, ref_merc_sem_mp)
    
    return df

@st.cache_data
def processar_itens_refatorado(
    df_original: pd.DataFrame, df_indicadores: pd.DataFrame, inputs_fixos: pd.DataFrame,
    referencia: pd.DataFrame, inputs_itens: pd.DataFrame, compras_itens: pd.DataFrame,
    mes_input: str
) -> pd.DataFrame:
    """
    Processa os dados para o cálculo do Saving de Itens de forma otimizada e modular.
    """
    try:
        # 1. Preparação e Agregação do DataFrame Principal
        df_processado = _preparar_df_base(df_original)

        # 2. Obtenção de Indicadores
        ind_atual, ind_anterior, _ = _obter_indicadores(df_indicadores)

        # 3. Preparação dos DataFrames de "Lookup"
        inputs_itens['codigo'] = _normalizar_codigo(inputs_itens['codigo'])
        compras_itens['codigo'] = _normalizar_codigo(compras_itens['Código'])
        referencia['codigo'] = _normalizar_codigo(referencia['codigo'])

        compras_itens = compras_itens.rename(columns={'Preço Médio': 'preco_anterior'})
        
        # 4. Junção (Merge) dos dados
        col_mes_dinamica = f'{mes_input}'.lower()
        inputs_selecionados = inputs_itens[['codigo', 'numero_dias', 'mercado_perc', col_mes_dinamica]].rename(columns={col_mes_dinamica: 'valor_mes'})

        df_processado = df_processado.merge(inputs_selecionados, on="codigo", how="left")
        df_processado = df_processado.merge(compras_itens[['codigo', 'preco_anterior']], on="codigo", how="left")
        df_processado = df_processado.merge(referencia[['codigo', 'indexador', 'principaismp']], on="codigo", how="left")

        # 5. CÁLCULO VETORIZADO (O CORAÇÃO DA OTIMIZAÇÃO)
        df_processado = _calcular_ref_mercado_vetorizado(df_processado, ind_atual, ind_anterior, inputs_fixos)

        # 6. Cálculos Finais de Saving
        df_processado[['ref_merc', 'quantidade', 'valor_liquido']] = df_processado[['ref_merc', 'quantidade', 'valor_liquido']].apply(pd.to_numeric, errors='coerce')
        
        condicao_saving = (df_processado['ref_merc'] > 0) & df_processado['ref_merc'].notna()
        df_processado['saving'] = np.where(condicao_saving, df_processado['valor_liquido'] - (df_processado['ref_merc'] * df_processado['quantidade']), 0)
        
        denominador_saving_perc = df_processado['valor_liquido'].replace(0, np.nan)
        df_processado['saving_perc'] = (df_processado['saving'] / denominador_saving_perc) * 100
        
        # 7. Finalização (com _adicionar_data otimizado)
        primeira_data_valida = pd.to_datetime(df_original.get('Dt Lanct'), dayfirst=True, errors='coerce').dropna().min()
        data_final = primeira_data_valida.strftime('%d/%m/%Y') if pd.notna(primeira_data_valida) else datetime.now().strftime('%d/%m/%Y')
        df_processado['data'] = data_final

        final_cols = ['data', 'codigo', 'descricao_item', 'centro', 'indexador', 'quantidade', 'valor_liquido', 
                      'preco_sem_imposto', 'preco_anterior', 'ref_merc', 'saving', 'saving_perc']
        
        for col in final_cols:
            if col not in df_processado.columns:
                df_processado[col] = np.nan
        
        return df_processado[final_cols].round(2).rename(columns={'valor_liquido': 'valor_liquido_total'})

    except Exception as e:
        st.error(f"Erro no processamento de Saving de Itens: {str(e)}")
        import traceback
        st.error(traceback.format_exc())
        return pd.DataFrame()
