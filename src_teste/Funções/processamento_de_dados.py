print(">>> Módulo 'processamento_de_dados' foi carregado.")
import pandas as pd
import numpy as np
import streamlit as st
from datetime import datetime

MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

# --- INÍCIO DAS NOVAS FUNÇÕES ADICIONADAS ---

def excluir_sucata_e_beneficiamento(df_original: pd.DataFrame) -> pd.DataFrame:
    """
    Remove itens de Sucata e Beneficiamento do DataFrame principal,
    com base na lógica do utils.py.
    """
    print("[DEBUG] Iniciando excluir_sucata_e_beneficiamento...")
    if df_original.empty:
        return df_original
        
    df_filtrado = df_original.copy()

    # --- CORREÇÃO SUCATA (Início) ---
    # Normaliza o Material ANTES de qualquer filtro
    df_filtrado['Material'] = df_filtrado['Material'].astype(str).str.strip().str.replace(r'\D+', '', regex=True).str.lstrip('0')
    # --- CORREÇÃO SUCATA (Fim) ---

    # Verifica se a coluna CFOP existe antes de tentar converter
    if 'CFOP' in df_filtrado.columns:
        df_filtrado['CFOP'] = df_filtrado['CFOP'].astype(str)
    else:
        st.error("Erro fatal: Coluna 'CFOP' não encontrada no arquivo 'Completo'.")
        st.stop()
        
    # --- Lógica de Exclusão de Sucata (baseada no utils.py) ---
    # Agora o .isin vai funcionar, pois a coluna 'Material' está normalizada
    material_sucata_prefixos = ('10028330000', '10032677000', '10002709000', '10001099000', '10001103000')
    mask_sucata = df_filtrado['Material'].isin(material_sucata_prefixos)
    
    # --- Lógica de Exclusão de Beneficiamento (baseada no utils.py) ---
    if 'Cliente/Fornec' in df_filtrado.columns:
        cliente_fornec_numeric = pd.to_numeric(df_filtrado['Cliente/Fornec'], errors='coerce')
        fornecedores_benef = [1048374, 1028618]
        mask_benef = (cliente_fornec_numeric.isin(fornecedores_benef)) & (df_filtrado['CFOP'] == '2124AA')
    else:
        st.error("Erro fatal: Coluna 'Cliente/Fornec' não encontrada no arquivo 'Completo'.")
        st.stop()
    
    # --- Aplica a exclusão ---
    mask_excluir = mask_sucata | mask_benef
    df_final = df_filtrado[~mask_excluir].copy()
    
    print(f"[DEBUG] Linhas removidas por filtro: Sucata={mask_sucata.sum()}, Beneficiamento={mask_benef.sum()}")
    print("[DEBUG] Concluído: excluir_sucata_e_beneficiamento.")
    return df_final

def normalizar_quantidades(df_filtrado: pd.DataFrame, mapa_conversao: dict) -> pd.DataFrame: # <-- Parâmetro agora é um dict
    """
    Converte a coluna 'Quantidade' para uma 'Quantidade_Convertida'
    usando unidades simples e o dicionário de conversão.
    """
    print("[DEBUG] Iniciando normalizar_quantidades (LÓGICA DE DICIONÁRIO)")
    if df_filtrado.empty:
        return df_filtrado
        
    COL_UNIDADE = 'Unidade de medida' 
    COL_QUANTIDADE = 'Quantidade' 
    
    CONVERSOES_SIMPLES = {
        'MIL': 1000, 'CT': 100, 'TON': 1000, 'M': 1, 'UN': 1, 'MI': 1000,
        'KG': 1, 'PC': 1, 'M2': 1, 'M3': 1, 'L': 1, 'G': 1, 'TO': 1000, 'PAR': 1, 'BB': 1
    }
    
    df = df_filtrado.copy() 
    
    if COL_UNIDADE not in df.columns:
        st.error(f"Erro fatal: A coluna '{COL_UNIDADE}' não foi encontrada no arquivo 'Completo'.")
        st.stop()
        
    if COL_QUANTIDADE not in df.columns:
        st.error(f"Erro fatal: A coluna '{COL_QUANTIDADE}' não foi encontrada no arquivo 'Completo'.")
        st.stop()
        
    df[COL_QUANTIDADE] = pd.to_numeric(df[COL_QUANTIDADE], errors='coerce').fillna(0)
    
    # --- O BLOCO INTEIRO DE CRIAÇÃO DE MAPA FOI REMOVIDO DAQUI ---
    
    erros_encontrados = set()

    def get_fator(row):
        unidade = str(row[COL_UNIDADE]).strip().upper()
        material = str(row['Material']).strip()
        tupla_item = (material, unidade) # Chave para o dicionário
        
        # 1. Tenta conversão simples
        if unidade in CONVERSOES_SIMPLES:
            return CONVERSOES_SIMPLES[unidade]
            
        # 2. Tenta conversão complexa (AGORA USANDO O DICIONÁRIO)
        fator = mapa_conversao.get(tupla_item) # <-- MUDANÇA PRINCIPAL
        
        if fator is not None and pd.notna(fator):
            return fator # <-- Retorna um NÚMERO LIMPO! (ex: 301)
        
        # 3. Erro
        erros_encontrados.add(tupla_item)
        raise ValueError(f"ERRO: O item {material} com a unidade '{unidade}' precisa ser cadastrado na Planilha de Conversão.")

    try:
        print("[DEBUG] ...aplicando get_fator (pode demorar)...")
        df['fator'] = df.apply(get_fator, axis=1)
        print("[DEBUG] ...get_fator concluído.")
    except ValueError as e:
        if erros_encontrados:
             st.error("Caminho 3 (ERRO - Não encontrado em lugar nenhum):")
             st.dataframe(pd.DataFrame(list(erros_encontrados), columns=['Material', 'Unidade']))
        st.error(str(e)) 
        st.stop()
        
    # Esta multiplicação agora usa NÚMEROS LIMPOS (ex: 12 * 301)
    df['Quantidade_Convertida'] = df[COL_QUANTIDADE] * df['fator']
    
    print("[DEBUG] Concluído: normalizar_quantidades.")
    return df

    


def normalizar_codigo(series: pd.Series) -> pd.Series:
    """Normaliza uma série de códigos para um formato padrão."""
    # A normalização principal (lstrip '0') já foi feita, aqui é só para joins
    return series.astype(str).str.strip().str.replace(r'\.0$', '', regex=True)

def preparar_df_base(df_filtrado_e_normalizado: pd.DataFrame) -> pd.DataFrame:
    """
    Limpa e agrega o DataFrame base (JÁ FILTRADO E NORMALIZADO).
    (Versão 5 - Lógica de Frete Separada usando MERGE)
    """
    print("[DEBUG] Iniciando preparar_df_base (V5 - Lógica de Merge)...")
    df = df_filtrado_e_normalizado.copy()

    # --- 1. Normalização (como antes) ---
    df['Material'] = (
        df['Material']
        .astype(str)
        .str.strip()
        .str.replace(r'\D+', '', regex=True)
        .str.lstrip('0')
    )
    mask_valido = df['Material'].notna() & (df['Material'] != '')
    df = df[mask_valido].copy() 
    
    if df.empty:
        print("[DEBUG] AVISO: Nenhum material válido após filtro em preparar_df_base.")
        return pd.DataFrame()
        
    if 'CFOP' not in df.columns:
        st.error("Erro fatal: A coluna 'CFOP' não foi encontrada para a lógica de frete.")
        st.stop()

    # Garante que os tipos estão corretos (usando a lógica de dicionário limpa)
    df['Valor líquido'] = pd.to_numeric(df['Valor líquido'], errors='coerce').fillna(0)
    df['Quantidade_Convertida'] = pd.to_numeric(df['Quantidade_Convertida'], errors='coerce').fillna(0)

    # --- 2. Separar Itens de Frete ---
    frete_cfops = {'2352', '1352','2352AA', '1352AA'}
    df['is_frete'] = df['CFOP'].astype(str).str.strip().isin(frete_cfops)

    # --- 3. Agrupar Itens e Fretes SEPARADAMENTE ---
    
    # Agrupa apenas as linhas de ITEM (is_frete == False)
    df_itens = df[~df['is_frete']].groupby(['Material', 'Descrição do item', 'Centro'], as_index=False).agg(
        valor_item_total=('Valor líquido', 'sum'),
        qtd_item_total=('Quantidade_Convertida', 'sum')
    )
    
    # Agrupa apenas as linhas de FRETE (is_frete == True)
    df_fretes = df[df['is_frete']].groupby(['Material', 'Descrição do item', 'Centro'], as_index=False).agg(
        valor_frete_total=('Valor líquido', 'sum'),
        qtd_frete_total=('Quantidade_Convertida', 'sum')
    if 'CFOP' not in df.columns:
        st.error("Erro fatal em preparar_df_base: Coluna 'CFOP' não encontrada.")
        st.stop()
    FRETE_CFOPS = {'1352AA', '2352AA'}
    df['CFOP'] = df['CFOP'].astype(str).str.strip()

    materiais_apenas_frete = pd.Index([]) 

    print("[DEBUG] ...aplicando filtro de 'frete exclusivo'...")

    if not materiais_apenas_frete.empty:
        print(f"[DEBUG] ...removendo {len(materiais_apenas_frete)} materiais que são 'frete exclusivo'.")
        df = df[~df['Material'].isin(materiais_apenas_frete)]
    
    if df.empty:
        print("[DEBUG] AVISO: Nenhum material restou após o filtro de 'frete exclusivo'.")
        return pd.DataFrame()

    # 2. Zerar a quantidade de linhas de frete (para grupos mistos)
    print("[DEBUG] ...zerando quantidade de linhas de frete (para grupos mistos)...")
    mask_frete = df['CFOP'].isin(FRETE_CFOPS)
    
    # Garante que as colunas sejam numéricas
    df['Valor líquido'] = pd.to_numeric(df['Valor líquido'], errors='coerce').fillna(0)
    # Garante que as colunas sejam numéricas
    df['Valor líquido'] = pd.to_numeric(df['Valor líquido'], errors='coerce').fillna(0)
    cfops_material = df.groupby('Material')['CFOP'].apply(set)
    materiais_apenas_frete = cfops_material[cfops_material.apply(lambda s: s.issubset(FRETE_CFOPS))].index
    #-- INÍCIO DA CORREÇÃO DEFINITIVA (preservada) ---
    # "Achata" a coluna, pegando apenas os valores numéricos brutos.
    # Isso remove o "Name: Para: Qtd..." que quebra o pd.to_numeric
    df['Quantidade_Convertida'] = df['Quantidade_Convertida'].values
    # --- FIM DA CORREÇÃO DEFINITIVA ---

    # Esta linha agora vai funcionar corretamente
    df['Quantidade_Convertida'] = pd.to_numeric(df['Quantidade_Convertida'], errors='coerce').fillna(0)

    # NOVA COLUNA PARA SOMA:
    # Onde a máscara de frete for Verdadeira, usa 0.
    # Onde for Falsa (não é frete), usa a Quantidade_Convertida.
    df['Quantidade_Para_Soma'] = np.where(mask_frete, 0.0, df['Quantidade_Convertida'])
    
    print("[DEBUG] ...linhas de frete tratadas.")
    # --- FIM DA LÓGICA DE FRETE ---


    # Agrupamento (MODIFICADO)
    agrupado = df.groupby(['Material', 'Descrição do item', 'Centro'], as_index=False).agg(
        valor_liquido=('Valor líquido', 'sum'),      # Soma o valor de TUDO (material + frete)
        quantidade=('Quantidade_Para_Soma', 'sum'), # Soma a quantidade (0 para frete, X para material)
    )

    # --- 4. Juntar os Resultados (Lógica Robusta) ---
    # Começa com a base de Itens (Cenário 2)
    # E junta os fretes (Cenário 3)
    # Itens "Só Frete" (Cenário 1) não entrarão aqui.
    df_final = pd.merge(
        df_itens, 
        df_fretes, 
        on=['Material', 'Descrição do item', 'Centro'], 
        how='left' # Começa pela base de ITENS, garantindo que "só frete" seja ignorado
    )
    
    # Preenche com 0s onde não houver frete
    df_final = df_final.fillna(0)

    # --- 5. Implementar Lógica de Exclusão e Cálculo ---

    # Cenário 1: Excluir se SÓ tem frete
    # (Já foi feito pelo 'how=left' no merge. Se um item não estava em 'df_itens', ele é excluído)
    
    # Cenário 2 e 3: Calcular Preços Unitários Separadamente
    
    # 1. Preço do Item (nunca terá divisão por zero, pois partimos de 'df_itens')
    df_final['preco_item_unitario'] = df_final['valor_item_total'] / df_final['qtd_item_total']
    
    # 2. Preço do Frete (dividido pela QTD do FRETE)
    df_final['preco_frete_unitario'] = np.where(
        df_final['qtd_frete_total'] > 0,
        df_final['valor_frete_total'] / df_final['qtd_frete_total'],
        0  # Adiciona 0 se não houver frete (Cenário 2)
    )
    
    # 3. SOMA OS DOIS (Sua Lógica)
    df_final['preco_sem_imposto'] = df_final['preco_item_unitario'] + df_final['preco_frete_unitario']

    # 4. Define o 'valor_liquido' e 'quantidade' FINAIS para o relatório
    df_final['valor_liquido'] = df_final['valor_item_total'] + df_final['valor_frete_total']
    df_final['quantidade'] = df_final['qtd_item_total'] # <-- Quantidade final é SÓ a do item


    # Renomeia colunas
    agrupado_final = df_final.rename(columns={
        'Material': 'codigo',
        'Descrição do item': 'descricao_item',
        'Centro': 'centro'
    })
    
    print(f"[DEBUG] Concluído: preparar_df_base (V5). {len(agrupado_final)} grupos finais.")
    
    # Retorna apenas as colunas que o resto do script espera
    colunas_finais = ['codigo', 'descricao_item', 'centro', 'valor_liquido', 'quantidade', 'preco_sem_imposto']
    
    # Garante que apenas as colunas necessárias sejam retornadas
    colunas_presentes = [col for col in colunas_finais if col in agrupado_final.columns]
    return agrupado_final[colunas_presentes]

# --- FUNÇÃO MODIFICADA ---
def obter_indicadores(df_indicadores: pd.DataFrame):
    """Obtém as linhas de indicadores, retornando uma mensagem de aviso em caso de fallback."""
    print("[DEBUG] Iniciando obter_indicadores...")
    atual = df_indicadores.iloc[0]
    mes_anterior_sigla = atual.get('Mês Ref. Anterior', '').lower()
    ano_anterior = atual.get('Ano Ref. Anterior', 0)
    anterior_df = df_indicadores[
        (df_indicadores['Ano'] == ano_anterior) & 
        (df_indicadores['Mês'].str.lower() == mes_anterior_sigla)
    ]
    if anterior_df.empty:
        mensagem = f"Indicadores do mês anterior ({mes_anterior_sigla}/{ano_anterior}) não encontrados. Usando dados do mês atual como fallback."
        print(f"[DEBUG] AVISO: {mensagem}")
        return atual, atual, mensagem
    
    # --- ESTA É A LINHA CORRIGIDA ---
    print("[DEBUG] Concluído: obter_indicadores.")
    return atual, anterior_df.iloc[0], None
# --- FIM DA MODIFICAÇÃO ---

def adicionar_data(df: pd.DataFrame, df_original: pd.DataFrame) -> pd.DataFrame:
    """Adiciona uma coluna de data unificada ao DataFrame."""
    print("[DEBUG] Iniciando adicionar_data...")
    # Tenta 'Dt Lanct' primeiro, depois 'Data documento'
    if 'Dt Lanct' in df_original.columns:
        primeira_data_valida = pd.to_datetime(df_original.get('Dt Lanct'), dayfirst=True, errors='coerce').dropna().min()
    elif 'Data documento' in df_original.columns:
         primeira_data_valida = pd.to_datetime(df_original.get('Data documento'), dayfirst=True, errors='coerce').dropna().min()
    else:
        primeira_data_valida = None
        
    data_final = primeira_data_valida if pd.notna(primeira_data_valida) else datetime.now()
    df['Data'] = data_final.strftime('%Y-%m-%d') # Puxa a data do mês pelo próprio Relatório mensal

    print("[DEBUG] Concluído: adicionar_data.")
    return df

# --- FUNÇÃO MODIFICADA (Correção '... or 0.0') ---
def calcular_mp_vetorizado(df: pd.DataFrame, linha_indicadores: pd.Series, premio_metal: float) -> pd.Series:
    print("[DEBUG] Iniciando calcular_mp_vetorizado...")
    #Busca os indicadores na planilha auxiliar e assume como variáveis para fazer os cálculos de acordo com a matéria-prima do item
    
    # --- INÍCIO DA CORREÇÃO (pd.notna) ---
    dolar_raw = linha_indicadores.get('Dólar')
    dolar = dolar_raw if pd.notna(dolar_raw) else 0.0
    
    cobre_raw = linha_indicadores.get('Cobre')
    cobre = cobre_raw if pd.notna(cobre_raw) else 0.0
    
    zinco_raw = linha_indicadores.get('Zinco')
    zinco = zinco_raw if pd.notna(zinco_raw) else 0.0
    
    chumbo_raw = linha_indicadores.get('Chumbo')
    chumbo = chumbo_raw if pd.notna(chumbo_raw) else 0.0
    
    niquel_raw = linha_indicadores.get('Níquel')
    niquel = niquel_raw if pd.notna(niquel_raw) else 0.0
    
    paladio_raw = linha_indicadores.get('Paládio')
    paladio = paladio_raw if pd.notna(paladio_raw) else 0.0
    # --- FIM DA CORREÇÃO ---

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
    
    print("[DEBUG] Concluído: calcular_mp_vetorizado.")
    return np.select(condicoes, resultados, default=0.0) # Faz a busca pela função select, na qual a 1º posição de condicoes vai ser relacionada a 1º posição de resultados
# --- FIM DA MODIFICAÇÃO ---

def calcular_ref_mercado_vetorizado(df: pd.DataFrame, ind_atual: pd.Series, ind_anterior: pd.Series, inputs_fixos: pd.DataFrame) -> pd.DataFrame:
    print("[DEBUG] Iniciando calcular_ref_mercado_vetorizado...")
    
    try:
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
        print("[DEBUG] ...criando condicao_tem_mp...")
        condicao_tem_mp = df['principaismp'].notna() & (df['principaismp'] != "")

        print("[DEBUG] ...criando variacao_map...")
        variacao_map = {idx.replace('Variação ', ''): val for idx, val in ind_atual.items() if isinstance(idx, str) and idx.startswith('Variação ') and pd.notna(val)} 
        
        print("[DEBUG] ...calculando variacao_aplicada...")
        variacao_aplicada = df['indexador'].map(variacao_map).fillna(0)
        
        # Cálculo de ref_merc em casos de que não há Principais MP
        print("[DEBUG] ...calculando ref_merc_sem_mp...")
        ref_merc_sem_mp = df['preco_anterior'] * (1 + variacao_aplicada)
        
        # Cálculo de todos os parâmetros necessários para construção da ref_merc
        print("[DEBUG] ...chamando mp_atual...")
        mp_atual = calcular_mp_vetorizado(df, ind_atual, premio_metal)
        print("[DEBUG] ...chamando mp_anterior...")
        mp_anterior = calcular_mp_vetorizado(df, ind_anterior, premio_metal) 
        
        print("[DEBUG] ...calculando frete, perda, mdo...")
        frete = mp_anterior * pct_frete_aquisicao 
        perda_fusao_valor = mp_anterior * pct_perda_fusao
        mdo = df['valor_mes']
        
        print("[DEBUG] ...calculando taxa_financeira...")
        tbf_decimal = tbf_estimada / 100 if pd.notna(tbf_estimada) else 0.0
        fator_tempo = df['numero_dias'] / 30.0
        taxa_composta = (1 + tbf_decimal) ** fator_tempo - 1
        taxa_financeira_valor = (mp_anterior + perda_fusao_valor + mdo) * taxa_composta
        
        # Cálculo de ref_merc em casos de que há Principais MP
        print("[DEBUG] ...calculando ref_merc_com_mp...")
        ref_merc_com_mp = (mp_atual + frete + taxa_financeira_valor + mdo + perda_fusao_valor) * (df['mercado_perc'])
        
        # Define qual método de cálculo vai ser utilizado e retorna a coluna calculada
        print("[DEBUG] ...calculando np.where final...")
        df['ref_merc'] = np.where(condicao_tem_mp, ref_merc_com_mp, ref_merc_sem_mp)

        print("[DEBUG] Concluído: calcular_ref_mercado_vetorizado.")
        return df

    except ValueError as e:
        # --- BLOCO DE DEBUG ADICIONADO ---
        if "The truth value of a Series is ambiguous" in str(e):
            print("\n" + "="*60)
            print("ERRO DE AMBIGUIDADE DETECTADO DENTRO DE calcular_ref_mercado_vetorizado")
            print("Analisando as Séries usadas na condição `np.where`:")
            
            print("\n--- Análise: condicao_tem_mp ---")
            print(f"Contém NaN? {condicao_tem_mp.isna().any()}")
            print(f"Tipo: {condicao_tem_mp.dtype}")
            print(f"Valores únicos: {condicao_tem_mp.unique()}")

            print("\n--- Análise: ref_merc_com_mp ---")
            print(f"Contém NaN? {ref_merc_com_mp.isna().any()}")
            print(f"Tipo: {ref_merc_com_mp.dtype}")
            
            print("\n--- Análise: ref_merc_sem_mp ---")
            print(f"Contém NaN? {ref_merc_sem_mp.isna().any()}")
            print(f"Tipo: {ref_merc_sem_mp.dtype}")
            
            print("\n" + "="*60)
        
        # Re-levanta o erro para o Streamlit mostrar
        raise e
    # --- FIM DO BLOCO DE DEBUG ---


# --- FUNÇÃO MODIFICADA (Ordem do pipeline corrigida) ---
# @st.cache_data
def processar_itens_refatorado(df_original, df_indicadores, inputs_fixos, referencia, inputs_itens, compras_itens, mes_input, ano_input, df_conversao): # NOVO PARÂMETRO
    
    print("\n--- INICIANDO processar_itens_refatorado ---")
    
    # --- INÍCIO DO PIPELINE CORRIGIDO ---
    # 1. Excluir Sucata e Beneficiamento (Agora normaliza o Material primeiro)
    print("[DEBUG-ITENS] Etapa 1: Excluindo sucata/beneficiamento...")
    df_filtrado = excluir_sucata_e_beneficiamento(df_original)

    # 2. FILTRAR POR PREFIXO (ANTES de normalizar)
    print("[DEBUG-ITENS] Etapa 2: Filtrando prefixos '10' e '11'...")
    prefixos_itens = ('10', '11')
    # A coluna 'Material' já está normalizada pela função anterior
    condicao_itens = df_filtrado['Material'].str.startswith(prefixos_itens)
    df_itens_filtrados = df_filtrado[condicao_itens].copy()
    # --- INÍCIO DO DEBUG - CHECKPOINT 1 ---
    debug_item_1 = df_itens_filtrados[df_itens_filtrados['Material'].str.contains("10051652000")].copy()
    if not debug_item_1.empty:
        st.info("DEBUG CHECKPOINT 1: PÓS-FILTRO (Dados Brutos)")
        st.write("Aqui, a 'Quantidade' deve ser a original (ex: 12) e a 'Unidade de medida' também (ex: RL).")
        st.dataframe(debug_item_1[['Material', 'Quantidade', 'Unidade de medida', 'Valor líquido']])
    # --- FIM DO DEBUG - CHECKPOINT 1 ---

    # 3. Normalizar Quantidades (APENAS dos itens filtrados)
    print(f"[DEBUG-ITENS] Etapa 3: Normalizando quantidades de {len(df_itens_filtrados)} linhas...")
    df_normalizado = normalizar_quantidades(df_itens_filtrados, df_conversao)
        
    # ...
    print(f"[DEBUG-ITENS] Etapa 3: Normalizando quantidades de {len(df_itens_filtrados)} linhas...")
    # --- INÍCIO DA CORREÇÃO ---
    # "Achata" a coluna complexa, pegando apenas os valores brutos.
    df_normalizado['Quantidade_Convertida'] = df_normalizado['Quantidade_Convertida'].values
    # --- FIM DA CORREÇÃO -

    # --- INÍCIO DO DEBUG - CHECKPOINT 2 (VERSÃO MELHORADA) ---
    debug_item_2_group = df_normalizado[df_normalizado['Material'].str.contains("10051652000")].copy()
    if not debug_item_2_group.empty:
        st.info("DEBUG CHECKPOINT 2: PÓS-NORMALIZAÇÃO (PRÉ-AGRUPAMENTO)")
        st.write("Mostrando *todas* as transações para este item. Se houver devoluções, a 'Quantidade' original pode ser negativa.")
        # Mostra todas as linhas individuais
        st.dataframe(debug_item_2_group[['Material', 'Quantidade', 'Unidade de medida', 'fator', 'Quantidade_Convertida', 'Valor líquido']])
        
        st.write("Soma de verificação (o que o GroupBy fará):")
        # Mostra a soma que o groupby está prestes a fazer
        st.dataframe(debug_item_2_group.groupby('Material').agg(
            Qtd_Convertida_SOMA=('Quantidade_Convertida', 'sum'),
            Valor_Liquido_SOMA=('Valor líquido', 'sum')
        ))
    # --- FIM DO DEBUG - CHECKPOINT 2 (VERSÃO MELHORADA) ---

    # 4. Preparar/Agrupar Base...
    
    # 4. Preparar/Agrupar Base (agora SÓ agrupa)
    print(f"[DEBUG-ITENS] Etapa 4: Agrupando {len(df_normalizado)} linhas (preparar_df_base)...")
    df_processado = preparar_df_base(df_normalizado) # Não precisa mais de prefixos_material
    # --- FIM DO PIPELINE CORRIGIDO ---
    # --- INÍCIO DO DEBUG - CHECKPOINT 3 ---
    debug_item_3 = df_processado[df_processado['codigo'].str.contains("10051652000")].copy()
    if not debug_item_3.empty:
        st.info("DEBUG CHECKPOINT 3: PÓS-AGRUPAMENTO (FINAL)")
        st.write("Esta é a 'quantidade' que vai para o relatório. Deve ser 3612.")
        st.dataframe(debug_item_3[['codigo', 'descricao_item', 'centro', 'quantidade', 'valor_liquido', 'preco_sem_imposto']])
    else:
        st.error("DEBUG CHECKPOINT 3: ERRO! O item '10051652000' desapareceu ANTES do agrupamento.")
    # --- FIM DO DEBUG - CHECKPOINT 3 ---

    if df_processado.empty:
        st.warning("Nenhum item com prefixo '10' ou '11' encontrado para o período (após filtros).")
        return pd.DataFrame()

    df_processado_baseline = df_processado.copy()
    
    print("[DEBUG-ITENS] Etapa 5: Obtendo indicadores...")
    ind_atual, ind_anterior, _ = obter_indicadores(df_indicadores)
    
    print("[DEBUG-ITENS] Etapa 6: Normalizando códigos e preparando merges...")
    inputs_itens['codigo'] = normalizar_codigo(inputs_itens['codigo'])
    compras_itens['codigo'] = normalizar_codigo(compras_itens['Código']) 
    referencia = referencia.rename(columns={'material': 'codigo', 'unamed8': 'principaismp'})
    referencia['codigo'] = normalizar_codigo(referencia['codigo'])
    
    col_mes_dinamica = f'{MESES_MAP[mes_input]}' 
    if col_mes_dinamica not in inputs_itens.columns:
        st.error(f"Coluna '{col_mes_dinamica}' não encontrada no arquivo de Inputs Manuais. Colunas disponíveis: {list(inputs_itens.columns)}")
        return pd.DataFrame()
    
    inputs_selecionados = (
        inputs_itens[['codigo', 'numero_dias', 'mercado_perc', col_mes_dinamica]]
            .rename(columns={col_mes_dinamica: 'valor_mes'})
            .drop_duplicates(subset=['codigo'], keep='first')
    )
    compras_dedup = compras_itens[['codigo', 'preco_anterior']].drop_duplicates(subset=['codigo'], keep='first')
    referencia_dedup = referencia[['codigo', 'indexador', 'principaismp']].drop_duplicates(subset=['codigo'], keep='first')
    
    print(f"[DEBUG-ITENS] Etapa 7: Executando Merges... (Tamanho antes: {len(df_processado)})")
    df_processado = (
        df_processado
            .merge(inputs_selecionados, on="codigo", how="left")
            .merge(compras_dedup, on="codigo", how="left")
            .merge(referencia_dedup, on="codigo", how="left")
    )
    print(f"[DEBUG-ITENS] ...Merges concluídos. (Tamanho depois: {len(df_processado)})")

    if len(df_processado) > len(df_processado_baseline) * 1.05:
        print(f"[WARN] Linhas pularam de {len(df_processado_baseline)} para {len(df_processado)} após merges.")
    
    print("[DEBUG-ITENS] Etapa 8: Calculando Ref. Mercado (Início)...")
    df_processado = calcular_ref_mercado_vetorizado(df_processado, ind_atual, ind_anterior, inputs_fixos)
    print("[DEBUG-ITENS] Etapa 8: Calculando Ref. Mercado (Fim).")

    print("[DEBUG-ITENS] Etapa 9: Calculando Saving e Saving %...")
    df_processado[['ref_merc', 'quantidade', 'valor_liquido']] = df_processado[['ref_merc', 'quantidade', 'valor_liquido']].apply(pd.to_numeric, errors='coerce')
    
    condicao_saving = (df_processado['ref_merc'] > 0) & df_processado['ref_merc'].notna()
    
    df_processado['saving'] = np.where(condicao_saving, (df_processado['ref_merc'] * df_processado['quantidade']) - df_processado['valor_liquido'], 0)
    
    denominador_saving_perc = df_processado['valor_liquido'].replace(0, np.nan)
    df_processado['saving_perc'] = (df_processado['saving'] / denominador_saving_perc) * 100
    df_processado['saving'] = df_processado['saving'].round(2)
    df_processado['saving_perc'] = df_processado['saving_perc'].round(2)

    condicao_sem_calculo = (df_processado['preco_anterior'].fillna(0) <= 0) | (df_processado['ref_merc'].fillna(0) <= 0)
    df_processado.loc[condicao_sem_calculo, 'saving'] = np.nan
    df_processado.loc[condicao_sem_calculo, 'saving_perc'] = np.nan
    print("[DEBUG-ITENS] Etapa 9: Concluída.")

    print("[DEBUG-ITENS] Etapa 10: Adicionando data e formatando colunas...")
    df_processado = adicionar_data(df_processado, df_original)

    df_processado = df_processado.rename(columns={'Data': 'data', 'valor_liquido': 'valor_liquido_total'})

    final_cols = ['data', 'codigo', 'descricao_item', 'centro', 'indexador', 'quantidade', 'valor_liquido_total', 
                  'preco_sem_imposto', 'preco_anterior', 'ref_merc', 'saving', 'saving_perc']
    
    for col in final_cols:
        if col not in df_processado.columns: df_processado[col] = np.nan

    cols_to_round = df_processado[final_cols].select_dtypes(include=np.number).columns.tolist()
    df_processado[cols_to_round] = df_processado[cols_to_round].round(2)

    print("--- CONCLUÍDO: processar_itens_refatorado ---")
    return df_processado[final_cols]
# --- FIM DA MODIFICAÇÃO ---


# --- LÓGICA DE PROCESSAMENTO PARA LOUÇAS ---

def calcular_saving_loucas_vetorizado(df: pd.DataFrame, df_indicadores: pd.DataFrame) -> pd.DataFrame:
    print("[DEBUG] Iniciando calcular_saving_loucas_vetorizado...")
    
    try:
        # --- ALTERAÇÃO AQUI: USA ind_atual (iloc[0]) ---
        ind_atual = df_indicadores.iloc[0]
        ipc_china_variacao = ind_atual.get('IPC China', 0.0) 
        dolar_variacao = ind_atual.get('Variação Dólar', 0.0) 
        # --- FIM DA ALTERAÇÃO ---

        ipc_china_variacao = 0.0 if pd.isna(ipc_china_variacao) else ipc_china_variacao
        dolar_variacao = 0.0 if pd.isna(dolar_variacao) else dolar_variacao

        df['preco_anterior'] = pd.to_numeric(df['preco_anterior'], errors='coerce').fillna(0)
        df['preco_sem_imposto'] = pd.to_numeric(df['preco_sem_imposto'], errors='coerce').fillna(0)
        df['quantidade'] = pd.to_numeric(df['quantidade'], errors='coerce').fillna(0)
        df['valor_liquido_total'] = pd.to_numeric(df['valor_liquido_total'], errors='coerce').fillna(0)

        df['ref_merc'] = df['preco_anterior'] * (1 + ipc_china_variacao) * (1 + dolar_variacao)
        
        print("[DEBUG-LOUCAS] ...calculando saving e saving_perc...")
        df['saving'] = (df['ref_merc'] - df['preco_sem_imposto']) * df['quantidade']
        df['saving_perc'] = np.where(df['valor_liquido_total'] != 0, (df['saving'] / df['valor_liquido_total']) * 100, 0.0)

        df.loc[df['quantidade'] <= 0, ['ref_merc', 'saving', 'saving_perc']] = 0.0

        df['saving'] = df['saving'].round(2)
        df['saving_perc'] = df['saving_perc'].round(2)
        
        condicao_sem_preco_anterior = df['preco_anterior'] <= 0
        df.loc[(condicao_sem_preco_anterior) & (df['quantidade'] > 0), 'saving'] = np.nan
        df.loc[(condicao_sem_preco_anterior) & (df['quantidade'] > 0), 'saving_perc'] = np.nan

        print("[DEBUG] Concluído: calcular_saving_loucas_vetorizado.")
        return df
        
    except ValueError as e:
        # --- BLOCO DE DEBUG ADICIONADO ---
        if "The truth value of a Series is ambiguous" in str(e):
            print("\n" + "="*60)
            print("ERRO DE AMBIGUIDADE DETECTADO DENTRO DE calcular_saving_loucas_vetorizado")
            print("Analisando as Séries usadas na condição `np.where`:")
            
            print("\n--- Análise: df['valor_liquido_total'] != 0 ---")
            print(f"Contém NaN? {df['valor_liquido_total'].isna().any()}")
            print(f"Tipo: {df['valor_liquido_total'].dtype}")
            
            print("\n" + "="*60)
        
        # Re-levanta o erro para o Streamlit mostrar
        raise e
    # --- FIM DO BLOCO DE DEBUG ---


# --- FUNÇÃO MODIFICADA (Ordem do pipeline corrigida) ---
@st.cache_data
def processar_loucas_refatorado(df_original: pd.DataFrame, dados_ref_loucas: pd.DataFrame, df_indicadores: pd.DataFrame, df_conversao: pd.DataFrame) -> pd.DataFrame: # NOVO PARÂMETRO
    
    print("\n--- INICIANDO processar_loucas_refatorado ---")
    
    # --- INÍCIO DO PIPELINE CORRIGIDO ---
    # 1. Excluir Sucata e Beneficiamento (Agora normaliza o Material primeiro)
    print("[DEBUG-LOUCAS] Etapa 1: Excluindo sucata/beneficiamento...")
    df_filtrado = excluir_sucata_e_beneficiamento(df_original)

    # 2. FILTRAR POR PREFIXO (ANTES de normalizar)
    print("[DEBUG-LOUCAS] Etapa 2: Filtrando prefixo '12'...")
    prefixos_loucas = ('12',)
    # A coluna 'Material' já está normalizada pela função anterior
    condicao_loucas = df_filtrado['Material'].str.startswith(prefixos_loucas)
    df_loucas_filtradas = df_filtrado[condicao_loucas].copy()

    # 3. Normalizar Quantidades (APENAS das louças filtradas)
    print(f"[DEBUG-LOUCAS] Etapa 3: Normalizando quantidades de {len(df_loucas_filtradas)} linhas...")
    df_normalizado = normalizar_quantidades(df_loucas_filtradas, df_conversao)
    
    # 4. Preparar/Agrupar Base (agora SÓ agrupa)
    print(f"[DEBUG-LOUCAS] Etapa 4: Agrupando {len(df_normalizado)} linhas (preparar_df_base)...")
    df_processado = preparar_df_base(df_normalizado) # Não precisa mais de prefixos_material
    # --- FIM DO PIPELINE CORRIGIDO ---

    if df_processado.empty:
        st.warning("Nenhum item com prefixo '12' (Louças) encontrado para o período (após filtros).")
        return pd.DataFrame()

    print("[DEBUG-LOUCAS] Etapa 5: Executando Merges...")
    df_processado['codigo_comparacao'] = df_processado['codigo'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-11:]
    dados_ref_loucas['codigo_comparacao'] = dados_ref_loucas['Código'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-11:]

    df_processado = pd.merge(df_processado, dados_ref_loucas[['codigo_comparacao', 'preco_anterior']], on='codigo_comparacao', how='left')

    df_processado['preco_anterior'] = df_processado['preco_anterior'].fillna(0)

    df_processado = df_processado.rename(columns={'valor_liquido': 'valor_liquido_total'})

    print("[DEBUG-LOUCAS] Etapa 6: Calculando Saving (Início)...")
    # --- ALTERAÇÃO: Passa o df_indicadores COMPLETO ---
    df_processado = calcular_saving_loucas_vetorizado(df_processado, df_indicadores)
    # --- FIM DA ALTERAÇÃO ---
    print("[DEBUG-LOUCAS] Etapa 6: Calculando Saving (Fim).")


    print("[DEBUG-LOUCAS] Etapa 7: Adicionando data e formatando colunas...")
    df_processado = adicionar_data(df_processado, df_original)

    df_processado = df_processado.rename(columns={'Data': 'data'}) # 'Centro' já está correto

    final_cols = ['data', 'codigo', 'descricao_item', 'centro', 'quantidade', 'valor_liquido_total',
                  'preco_sem_imposto', 'preco_anterior', 'ref_merc', 'saving', 'saving_perc']

    for col in final_cols:
        if col not in df_processado.columns: df_processado[col] = np.nan # Alterado para np.nan

    # Arredonda apenas colunas numéricas para evitar erros
    cols_to_round = df_processado[final_cols].select_dtypes(include=np.number).columns.tolist()
    df_processado[cols_to_round] = df_processado[cols_to_round].round(2)

    print("--- CONCLUÍDO: processar_loucas_refatorado ---")
    return df_processado[final_cols]
# --- FIM DA MODIFICAÇÃO ---