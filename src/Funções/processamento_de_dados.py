import pandas as pd
import numpy as np
import streamlit as st
from datetime import datetime

MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

mapa_colunas_ind = {
    'LME - Zinco': 'Zinco',
    'LME - Cobre': 'Cobre',
    'LME - Chumbo': 'Chumbo',
    'LME - Níquel': 'Níquel',
    'LME - Prata': 'Prata'
}

# --- FUNÇÕES AUXILIARES ---

def calcular_inflacao_acumulada(df_historico, indicador_nome, data_inicio, data_atual):
    """
    Calcula o fator acumulado (1 + i1) * (1 + i2)... para indexadores de inflação.
    Considera a inflação do mês SEGUINTE ao da compra até o mês atual.
    """
    if df_historico is None or df_historico.empty or pd.isna(data_inicio):
        return 0.0
    
    # Define o período: começa no mês seguinte à compra
    # Se comprou em Nov/24, a primeira correção é a de Dez/24
    inicio_periodo = data_inicio + pd.DateOffset(months=1)
    
    # Cria um range de datas (mês a mês) do início até a data atual
    periodo = pd.date_range(start=inicio_periodo, end=data_atual, freq='MS')
    
    fator_acumulado = 1.0
    
    for data_ponto in periodo:
        # Busca o valor mensal no histórico usando sua função já existente
        valor_mensal = buscar_indicador_data(df_historico, indicador_nome, data_ponto)
        
        if valor_mensal is not None:
            # Converte de porcentagem (ex: 1,3) para fator (ex: 0,013) e acumula
            fator_acumulado *= (1 + (valor_mensal / 100.0))
            
    return fator_acumulado - 1 # Retorna a variação total (ex: 0,025 para 2,5%)

def _safe_float(val):
    """
    Garante conversão correta de números BR (9.952,73) e US (9,952.73).
    Detecta automaticamente qual formato está sendo usado.
    """
    if pd.isna(val) or str(val).strip() == '': return 0.0
    
    # Se já for número (float/int), devolve direto para não estragar a escala
    if isinstance(val, (float, int)):
        return float(val)

    s = str(val).replace('R$', '').replace('%', '').strip()
    
    try:
        # Caso 1: Tem Ponto E Vírgula (Ocorre confusão de milhar)
        if ',' in s and '.' in s:
            indice_virgula = s.find(',')
            indice_ponto = s.find('.')
            
            if indice_virgula < indice_ponto:
                # É US (10,696.02) -> Remove vírgula, mantém ponto
                s = s.replace(',', '')
            else:
                # É BR (10.696,02) -> Remove ponto, troca vírgula por ponto
                s = s.replace('.', '').replace(',', '.')
                
        # Caso 2: Só tem vírgula (Ex: 2,5 ou 10696,02 como milhar errada)
        elif ',' in s:
            # Assume decimal BR por padrão
            s = s.replace(',', '.')
            
        # Caso 3: Só tem ponto (Ex: 10.696)
        # PERIGO: O Python lê 10.696 como 10 vírgula 6.
        # Se for metal (>1000), isso está errado. 
        # Mas sem outro separador, não dá para adivinhar 100%. 
        # O ideal é confiar que os passos anteriores (Caso 1) resolveram.
        
        return float(s)
    except:
        return 0.0
    
# MUDEI O NOME DA FUNÇÃO AQUI 👇
def excluir_beneficiamento(df_original: pd.DataFrame) -> pd.DataFrame:
    """
    Remove APENAS itens de Beneficiamento.
    (Lógica de Sucata foi removida para permitir que apareçam no relatório).
    """
    if df_original.empty:
        return df_original
        
    df_filtrado = df_original.copy()

    # Normaliza o Material ANTES de qualquer filtro
    df_filtrado['Material'] = df_filtrado['Material'].astype(str).str.strip().str.replace(r'\D+', '', regex=True).str.lstrip('0')

    # Verifica se a coluna CFOP existe
    if 'CFOP' in df_filtrado.columns:
        df_filtrado['CFOP'] = df_filtrado['CFOP'].astype(str)
    else:
        st.error("Erro fatal: Coluna 'CFOP' não encontrada no arquivo 'Completo'.")
        st.stop()
    
    # --- Lógica de Exclusão de Beneficiamento (MANTIDA) ---
    if 'Cliente/Fornec' in df_filtrado.columns:
        cliente_fornec_numeric = pd.to_numeric(df_filtrado['Cliente/Fornec'], errors='coerce')
        fornecedores_benef = [1048374, 1028618]
        mask_benef = (cliente_fornec_numeric.isin(fornecedores_benef)) & (df_filtrado['CFOP'] == '2124AA')
    else:
        st.error("Erro fatal: Coluna 'Cliente/Fornec' não encontrada no arquivo 'Completo'.")
        st.stop()

    # --- 2. NOVA LÓGICA: Exclusão de CFOPs Adicionais ---
    # Pega apenas os 4 primeiros caracteres para garantir que ignora sufixos como "AA", "AB" etc.
    cfops_excluir = ['1949', '2949', '1903', '2903', '1911', '2911']
    mask_cfops = df_filtrado['CFOP'].str[:4].isin(cfops_excluir)
    
    # --- Aplica a exclusão conjunta (Beneficiamento OU CFOPs bloqueados) ---
    mask_excluir = mask_benef | mask_cfops 
    df_final = df_filtrado[~mask_excluir].copy()
    
    return df_final

def normalizar_quantidades(df_filtrado: pd.DataFrame, mapa_conversao: dict) -> pd.DataFrame: 
    """
    Converte a coluna 'Quantidade' para uma 'Quantidade_Convertida'
    usando unidades simples e o dicionário de conversão.
    """
    if df_filtrado.empty:
        return df_filtrado
        
    COL_UNIDADE = 'Unidade de medida' 
    COL_QUANTIDADE = 'Quantidade' 
    
    CONVERSOES_SIMPLES = {
        'MIL': 1000, 'CT': 100, 'TON': 1000, 'M': 1, 'UN': 1, 'MI': 1000,
        'KG': 1, 'PC': 1, 'M2': 1, 'M3': 1, 'L': 1, 'G': 0.001, 'TO': 1000, 'PAR': 1, 'BB': 1
    }
    
    df = df_filtrado.copy() 
    
    if COL_UNIDADE not in df.columns:
        st.error(f"Erro fatal: A coluna '{COL_UNIDADE}' não foi encontrada no arquivo 'Completo'.")
        st.stop()
        
    if COL_QUANTIDADE not in df.columns:
        st.error(f"Erro fatal: A coluna '{COL_QUANTIDADE}' não foi encontrada no arquivo 'Completo'.")
        st.stop()
        
    df[COL_QUANTIDADE] = pd.to_numeric(df[COL_QUANTIDADE], errors='coerce').fillna(0)
    
    erros_encontrados = set()

    def get_fator(row):
        unidade = str(row[COL_UNIDADE]).strip().upper()
        material = str(row['Material']).strip()
        tupla_item = (material, unidade) # Chave para o dicionário
        
        # 1. Tenta conversão simples
        if unidade in CONVERSOES_SIMPLES:
            return CONVERSOES_SIMPLES[unidade]
            
        # 2. Tenta conversão complexa 
        fator = mapa_conversao.get(tupla_item)
        
        if fator is not None and pd.notna(fator):
            return fator 
        
        # 3. Erro
        erros_encontrados.add(tupla_item)
        raise ValueError(f"ERRO: O item {material} com a unidade '{unidade}' precisa ser cadastrado na Planilha de Conversão.")

    try:
        df['fator'] = df.apply(get_fator, axis=1)
    except ValueError as e:
        if erros_encontrados:
             st.error("Caminho 3 (ERRO - Não encontrado em lugar nenhum):")
             st.dataframe(pd.DataFrame(list(erros_encontrados), columns=['Material', 'Unidade']))
        st.error(str(e)) 
        st.stop()
        
    df['Quantidade_Convertida'] = df[COL_QUANTIDADE] * df['fator']
    
    return df

def normalizar_codigo(series: pd.Series) -> pd.Series:
    """Normaliza uma série de códigos para um formato padrão."""
    return (series.astype(str)
            .str.strip()
            .str.replace(r'\D+', '', regex=True) # Remove letras/traços se houver
            .str.lstrip('0'))                    # Tira zeros à esquerda

def preparar_df_base(df_filtrado_e_normalizado: pd.DataFrame) -> pd.DataFrame:
    """
    Limpa e agrega o DataFrame base.
    MUDANÇA: Agora agrega também a coluna 'Despesas' para uso futuro.
    """
    print("[DEBUG] Iniciando preparar_df_base...")
    df = df_filtrado_e_normalizado.copy()

    # --- 1. Normalização e Limpeza Inicial ---
    df['Material'] = (
        df['Material']
        .astype(str)
        .str.strip()
        .str.replace(r'\D+', '', regex=True)
        .str.lstrip('0')
    )

    if 'UF' in df.columns:
        df['uf'] = df['UF'].fillna('ND').astype(str).str.strip().str.upper()
    else:
        df['uf'] = 'ND'

    if 'Nome Cliente/Forn' in df.columns:
        df['fornecedor'] = df['Nome Cliente/Forn'].fillna('N/A').astype(str).str.strip().str.upper()
    else:
        df['fornecedor'] = 'N/A'

    # Remove linhas sem material
    mask_valido = df['Material'].notna() & (df['Material'] != '')
    df = df[mask_valido].copy() 
    
    if df.empty:
        print("[DEBUG] AVISO: Nenhum material válido após filtro em preparar_df_base.")
        return pd.DataFrame()
        
    if 'CFOP' not in df.columns:
        st.error("Erro fatal: A coluna 'CFOP' não foi encontrada para a lógica de frete.")
        st.stop()

    # Garante tipos numéricos básicos
    df['Valor líquido'] = pd.to_numeric(df['Valor líquido'], errors='coerce').fillna(0)
    df['Quantidade_Convertida'] = pd.to_numeric(df['Quantidade_Convertida'], errors='coerce').fillna(0)

    # --- MUDANÇA: TRATAMENTO DA COLUNA DESPESAS ---
    # Procura por "Despesas" ou "Vl.desp.imp." (comum no SAP), ou usa 0 se não achar
    col_despesa = 'Despesas'
    if col_despesa not in df.columns:
        # Tenta achar variações comuns se o nome exato não vier
        col_despesa = next((c for c in df.columns if 'desp' in c.lower()), None)
    
    if col_despesa:
        df['vlr_despesas'] = pd.to_numeric(df[col_despesa], errors='coerce').fillna(0)
    else:
        df['vlr_despesas'] = 0.0
    # ----------------------------------------------

    # --- 2. Separar Itens de Frete ---
    frete_cfops = {'2352', '1352','2352AA', '1352AA'}
    df['is_frete'] = df['CFOP'].astype(str).str.strip().isin(frete_cfops)

    # --- 3. Agrupar Itens e Fretes SEPARADAMENTE ---
    group_keys = ['Material', 'Descrição do item', 'Centro', 'uf', 'fornecedor']
    
    # Agrupa ITENS (is_frete == False)
    # MUDANÇA: Adicionado 'vlr_despesas' na soma
    df_itens = df[~df['is_frete']].groupby(group_keys, as_index=False).agg(
        valor_item_total=('Valor líquido', 'sum'),
        qtd_item_total=('Quantidade_Convertida', 'sum'),
        despesas_total=('vlr_despesas', 'sum')  # <--- NOVA SOMA
    )
    
    # Agrupa FRETES (is_frete == True)
    df_fretes = df[df['is_frete']].groupby(['Material', 'Centro'], as_index=False).agg(
        valor_frete_total=('Valor líquido', 'sum')
    )

    # --- 4. Juntar os Resultados ---
    df_final = pd.merge(
        df_itens, 
        df_fretes, 
        on=['Material', 'Centro'], 
        how='left'
    )
    
    df_final = df_final.fillna(0)

    # --- 5. Lógica de Totais e Preço Unitário ---
    df_final['valor_liquido'] = df_final['valor_item_total'] + df_final['valor_frete_total']
    df_final['quantidade'] = df_final['qtd_item_total']
    
    # Mantemos a coluna despesa separada para usar na próxima função
    df_final['valor_despesas'] = df_final['despesas_total']

    # Cálculo Padrão Inicial (será ajustado na próxima função dependendo se é EX ou Nacional)
    df_final['preco_sem_imposto'] = np.where(
        df_final['quantidade'] > 0,
        df_final['valor_liquido'] / df_final['quantidade'],
        0
    )
    
    df_final['preco_anterior'] = 0 

    agrupado_final = df_final.rename(columns={
        'Material': 'codigo',
        'Descrição do item': 'descricao_item',
        'Centro': 'centro'
    })
    
    print(f"[DEBUG] Concluído: preparar_df_base. {len(agrupado_final)} linhas geradas.")
    
    # MUDANÇA: Retornar também a coluna 'valor_despesas'
    colunas_finais = ['codigo', 'descricao_item', 'centro', 'uf', 'fornecedor', 'valor_liquido', 'valor_despesas', 'quantidade', 'preco_sem_imposto']
    colunas_presentes = [col for col in colunas_finais if col in agrupado_final.columns]
    
    return agrupado_final[colunas_presentes]

def obter_indicadores(df_indicadores: pd.DataFrame):
    """Obtém as linhas de indicadores, retornando uma mensagem de aviso em caso de fallback."""
    atual = df_indicadores.iloc[0]
    mes_anterior_sigla = atual.get('Mês Ref. Anterior', '').lower()
    
    # Garante int na conversão para evitar o erro do .0
    try:
        ano_anterior = int(float(atual.get('Ano Ref. Anterior', 0)))
    except:
        ano_anterior = 0

    anterior_df = df_indicadores[
        (df_indicadores['Ano'] == ano_anterior) & 
        (df_indicadores['Mês'].str.lower() == mes_anterior_sigla)
    ]
    
    if anterior_df.empty:
        mensagem = None 
        # A lógica de fallback continua funcionando (retorna 'atual' duas vezes), 
        # mas sem avisar o usuário.
        return atual, atual, mensagem
    
    return atual, anterior_df.iloc[0], None

def adicionar_data(df: pd.DataFrame, df_original: pd.DataFrame) -> pd.DataFrame:
    """Adiciona uma coluna de data unificada ao DataFrame."""
    # Tenta 'Dt Lanct' primeiro, depois 'Data documento'
    if 'Dt Lanct' in df_original.columns:
        primeira_data_valida = pd.to_datetime(df_original.get('Dt Lanct'), dayfirst=True, errors='coerce').dropna().min()
    elif 'Data documento' in df_original.columns:
         primeira_data_valida = pd.to_datetime(df_original.get('Data documento'), dayfirst=True, errors='coerce').dropna().min()
    else:
        primeira_data_valida = None
        
    data_final = primeira_data_valida if pd.notna(primeira_data_valida) else datetime.now()
    df['Data'] = data_final.strftime('%Y-%m-%d') # Puxa a data do mês pelo próprio Relatório mensal

    return df



# --- CÁLCULOS CENTRAIS (VERSÃO INDIVIDUALIZADA POR ITEM) ---

def calcular_mp_vetorizado(df: pd.DataFrame, linha_indicadores: pd.Series) -> pd.Series:
    """
    Calcula o custo da Matéria-Prima usando parâmetros do próprio item (taxa_internacao, premio).
    """
    # 1. Indicadores Econômicos
    dolar = _safe_float(linha_indicadores.get('Dólar', 0.0) or 0.0)
    cobre = _safe_float(linha_indicadores.get('Cobre', 0.0) or 0.0)
    zinco = _safe_float(linha_indicadores.get('Zinco', 0.0) or 0.0)
    chumbo = _safe_float(linha_indicadores.get('Chumbo', 0.0) or 0.0)
    niquel = _safe_float(linha_indicadores.get('Níquel', 0.0) or 0.0)
    paladio = _safe_float(linha_indicadores.get('Paládio', 0.0) or 0.0)

    # 2. Parâmetros do Item (Vêm do merge com Inputs_Itens)
    # Se não tiver valor na coluna, assume padrões seguros ou 0
    # taxa_internacao: Padrão 1.18 se vier vazio/zero (para evitar erro em itens antigos)
    # premio: Padrão 0
    
    taxa_int = df['taxa_internacao'].fillna(0)
    taxa_int = np.where(taxa_int == 0, 1.18, taxa_int) # Fallback para 1.18 se for 0
    
    premio_item = df['premio'].fillna(0.0)

    # 3. Preparação da Coluna de Busca
    mp_col = df['principaismp'].fillna('').astype(str)

    # 4. Condições (Matérias-Primas)
    condicoes = [
        mp_col.str.contains("Sucata Bronze", case=False),
        mp_col.str.contains("Sucata Latao", case=False) | mp_col.str.contains("Sucata Latão", case=False),
        mp_col.str.contains("Liga Forja", case=False),
        mp_col.str.contains("Liga CLA", case=False),
        mp_col.str.contains("baixo chumbo", case=False),
        mp_col.str.contains("Liga fio máq", case=False) | mp_col.str.contains("Liga cartucho", case=False),
        mp_col.str.contains("Cobre", case=False)  | mp_col.str.contains("LME - Cobre Prata", case=False),
        mp_col.str.contains("Corpo hidrometro", case=False),
        mp_col.str.contains("Níquel", case=False) | mp_col.str.contains("Niquel", case=False),
        mp_col.str.contains("Paládio", case=False) | mp_col.str.contains("Paladio", case=False),
        mp_col.str.contains("Zinco", case=False)
    ]

    # 5. Fórmulas (Agora usando variáveis do Dataframe)
    resultados = [
        cobre * dolar / 1000,                                                    # Sucata Bronze
        cobre * dolar / 1000,                                                    # Sucata Latão
        (((cobre * 0.59) + (zinco * 0.39) + (chumbo * 0.02)) * dolar) * taxa_int / 1000,# Forja (Usa taxa_int)
        (((cobre * 0.61) + (zinco * 0.36) + (chumbo * 0.03)) * dolar) * taxa_int / 1000,# CLA (Usa taxa_int)
        (((cobre * 0.62) + (zinco * 0.36) + (chumbo * 0.02)) * dolar) * taxa_int / 1000,# Baixo Chumbo (Usa taxa_int)
        (((cobre * 0.63) + (zinco * 0.37)) * dolar) * taxa_int / 1000,                  # Fio Maq/Cartucho (Usa taxa_int)
        (cobre * dolar) / 1000,                                                         # Cobre  Puro   
        (cobre * dolar) / 1000,                                                         # Corpo Hidrometro                                                                                                      # Cobre Puro
        (niquel * dolar) / 1000,                                                        # Níquel
        (paladio * dolar ) / 31.1035,                                                   # Paládio
        (zinco + premio_item) * dolar / 1000                                            # Zinco (Usa premio_item)
    ]

    return np.select(condicoes, resultados, default=0.0)


def calcular_ref_mercado_vetorizado(df, ind_atual, ind_anterior):
    """
    Calcula o valor de referência usando APENAS parâmetros das colunas do item.
    Lógica híbrida: se o item tiver MP, usa a lógica completa com MP."""
    try:
        # 1. Parâmetros Econômicos
        tbf_estimada = ind_atual.get('TBF Estimada', 0.0)
        tbf_decimal = 0.0
        try:
             tbf_decimal = _safe_float(tbf_estimada) / 100 if pd.notna(tbf_estimada) else 0.0
        except: tbf_decimal = 0.0

        # 2. Tratamento de Nulos nos Inputs do Item
        df['preco_anterior'] = df['preco_anterior'].fillna(0)
        df['numero_dias'] = df['numero_dias'].fillna(30) 
        df['mercado_perc'] = df['mercado_perc'].apply(_safe_float).replace(0, 1.0).fillna(1.0)
        df['mo_base_tm'] = pd.to_numeric(df['mo_base_tm'], errors='coerce').fillna(0.0)
        
        # Garante que as colunas novas existam e sejam float
        for col in ['mo', 'pf', 'frete']:
            if col not in df.columns: df[col] = 0.0
            df[col] = df[col].fillna(0.0)

        condicao_tem_mp = df['principaismp'].notna() & (df['principaismp'] != "")

        # ---------------------------------------------------------
        # LÓGICA 1: COMMODITIES (HÍBRIDA)
        # ---------------------------------------------------------
        
        # A) Matéria-Prima (Já puxa premio e taxa_internacao do df internamente)
        mp_ant = calcular_mp_vetorizado(df, ind_anterior)
        
        # B) Mão de Obra (MO)
        # Usa a coluna 'mo' (percentual) do item
        # Se 'mo' for 0 na planilha, o acrescimo será 0.
        mdo_final = df['mo_base_tm'] * (1 + df['mo']) 
        
        # C) Perda de Fusão
        # Usa a coluna 'pf' (percentual) do item
        perda_fusao_valor = mp_ant * df['pf']
        
        # D) Financeiro
        # Incide sobre a soma dos custos anteriores
        fator_tempo = df['numero_dias'] / 30.0
        taxa_composta = (1 + tbf_decimal) ** fator_tempo - 1
        taxa_financeira_valor = (mp_ant + perda_fusao_valor + mdo_final) * taxa_composta
        
        # E) Frete
        # Usa a coluna 'frete' (percentual) do item.
        # Se o item tiver 0% na planilha, o frete será 0. Se tiver 3.4%, será calculado.
        # Não existem mais listas de exceção!
        base_frete = mp_ant + mdo_final + perda_fusao_valor + taxa_financeira_valor
        frete_valor = base_frete * df['frete']
        
        # F) Soma Final
        soma_bruta = mp_ant + frete_valor + taxa_financeira_valor + mdo_final + perda_fusao_valor
        ref_merc_com_mp = soma_bruta * df['mercado_perc']

        # ---------------------------------------------------------
        # LÓGICA 2: INDEXADORES (YTD)
        # ---------------------------------------------------------
        variacao_map = {}
        for idx_ind, val in ind_atual.items():
            valor_base = _safe_float(val)
            chave_limpa = str(idx_ind).replace('Variação ', '').strip()
            if chave_limpa.upper() == 'IGP-M':
                valor_final = valor_base / 100.0
            else:
                valor_final = valor_base
            variacao_map[chave_limpa] = valor_final
            variacao_map[str(idx_ind).strip()] = valor_final
        
        variacao_aplicada = df['indexador'].map(variacao_map).fillna(0)
        ref_sem_mp = df['preco_anterior'] * (1 + variacao_aplicada)

        # ---------------------------------------------------------
        # CONSOLIDAÇÃO
        # ---------------------------------------------------------
        df['ref_merc'] = np.where(condicao_tem_mp, ref_merc_com_mp, ref_sem_mp)

        return df

    except Exception as e:
        st.error(f"Erro no cálculo de Ref Mercado: {e}")
        return df


def processar_itens_refatorado(
    df_original, df_indicadores, inputs_fixos, referencia,
    inputs_itens, compras_itens, mes_input, ano_input,
    df_conversao, df_mo_tm, df_prazos,
    df_historico_indicadores=None
):
    """
    Processa itens aplicando agora as regras de PIS/COFINS (Nacional) e Despesas (Importado).
    """
    
    # 1. Filtros e Normalização
    df_filtrado = excluir_beneficiamento(df_original)
    prefixos_itens = ('10', '11', '30')
    df_itens_filtrados = df_filtrado[df_filtrado['Material'].str.startswith(prefixos_itens)].copy()
    df_normalizado = normalizar_quantidades(df_itens_filtrados, df_conversao)
    
    # Aqui o df_processado já vem com a coluna 'valor_despesas' da função anterior
    df_processado = preparar_df_base(df_normalizado)
    if df_processado.empty: return pd.DataFrame()

    # 2. Indicadores
    if 'Tipo_Linha' in df_indicadores.columns:
        ind_atual = df_indicadores[df_indicadores['Tipo_Linha'] == 'ATUAL'].iloc[0] if not df_indicadores[df_indicadores['Tipo_Linha'] == 'ATUAL'].empty else df_indicadores.iloc[0]
        ind_ant = df_indicadores[df_indicadores['Tipo_Linha'] == 'ANTERIOR_IMEDIATO']
        ind_anterior_imediato = ind_ant.iloc[0] if not ind_ant.empty else ind_atual
    else:
        ind_atual, ind_anterior_imediato, _ = obter_indicadores(df_indicadores)

    if ind_anterior_imediato is None: 
        ind_anterior_imediato = ind_atual 

    # Pool de Indicadores
    df_pool = df_historico_indicadores.copy() if df_historico_indicadores is not None else pd.DataFrame()
    try:
        if not ind_atual.empty:
            df_pool = pd.concat([df_pool, ind_atual.to_frame().T], ignore_index=True)
    except: pass

    # 3. Preparação e Merges
    inputs_itens['codigo'] = normalizar_codigo(inputs_itens['codigo'])
    compras_itens['codigo'] = normalizar_codigo(compras_itens['Código']) 
    referencia = referencia.rename(columns={'material': 'codigo', 'unamed8': 'principaismp'})
    referencia['codigo'] = normalizar_codigo(referencia['codigo'])

    cols_input = ['codigo', 'numero_dias', 'mercado_perc', 'taxa_internacao', 'mo', 'pf', 'frete', 'premio']
    cols_existentes = [c for c in cols_input if c in inputs_itens.columns]
    
    inputs_selecionados = inputs_itens[cols_existentes].copy()
    inputs_selecionados = inputs_selecionados.drop_duplicates(subset=['codigo'])
    
    compras_dedup = compras_itens.drop_duplicates(subset=['codigo'])
    referencia_dedup = referencia[['codigo', 'indexador', 'principaismp']].drop_duplicates(subset=['codigo'])

    # Merge Principal
    df_processado = (
        df_processado
            .merge(inputs_selecionados, on="codigo", how="left")
            .merge(compras_dedup, on="codigo", how="left")
            .merge(referencia_dedup, on="codigo", how="left")
            .merge(df_mo_tm, on="codigo", how="left") 
    )

    # 5. Prazo Fornecedor
    def limpar_chave(txt):
        return str(txt).upper().strip().replace('.', '').replace('-', '').replace('/', '').replace('  ', ' ')

    df_processado['chave_match'] = df_processado['fornecedor'].apply(limpar_chave)

    if not df_prazos.empty:
        cols = df_prazos.columns.tolist()
        if len(cols) >= 2:
            df_prazos = df_prazos.rename(columns={cols[0]: 'fornecedor_ref', cols[1]: 'prazo_ref'})
        
        df_prazos['chave_match'] = df_prazos['fornecedor_ref'].apply(limpar_chave)
        df_prazos_lookup = df_prazos[['chave_match', 'prazo_ref']].drop_duplicates(subset=['chave_match'])
        
        df_processado = df_processado.merge(df_prazos_lookup, on='chave_match', how='left')
        
        df_processado['numero_dias'] = pd.to_numeric(df_processado['numero_dias'], errors='coerce')
        df_processado['prazo_ref'] = pd.to_numeric(df_processado['prazo_ref'], errors='coerce')
        df_processado['numero_dias'] = df_processado['numero_dias'].fillna(df_processado['prazo_ref'])
    else:
        df_processado['prazo_ref'] = np.nan
    
    df_processado.drop(columns=['chave_match', 'prazo_ref', 'fornecedor_ref'], inplace=True, errors='ignore')

    # ==============================================================================
    # 🆕 NOVA LÓGICA DE PREÇIFICAÇÃO (PIS/COFINS E DESPESAS IMPORTAÇÃO)
    # ==============================================================================
    
    # A. Recupera o Fator do Ano (Inputs Fixos)
    fator_pis_cofins = 1.0
    if not inputs_fixos.empty and 'Conversao_pis_cofins' in inputs_fixos.columns:
        val = inputs_fixos['Conversao_pis_cofins'].iloc[0]
        if val > 0:
            fator_pis_cofins = val
            print(f"[LOGICA] Aplicando Fator PIS/COFINS do ano: {fator_pis_cofins}")

    # B. Define as Máscaras (Filtros)
    mask_louca = df_processado['codigo'].astype(str).str.startswith('12')
    mask_importado = df_processado['uf'].astype(str).str.strip().str.upper() == 'EX'
    mask_excecao_cod = (
        df_processado['codigo'].astype(str).str.contains('2833000') | 
        df_processado['codigo'].astype(str).str.contains('3267700')
    )

    # 1. Salva o valor original bruto para auditoria futura
    df_processado['valor_fatura_bruto'] = df_processado['valor_liquido'] 

    # 2. Definição das Regras
    mask_regra_importado = (mask_importado) & (~mask_louca)
    mask_regra_nacional = (~mask_importado) & (~mask_louca) & (~mask_excecao_cod)

    # 3. Ajusta a coluna 'valor_liquido' para virar VALOR LÍQUIDO REAL (NET)
    # ----------------------------------------------------------------------
    
    # A) Importados: Soma Despesas ao Total da Nota
    df_processado.loc[mask_regra_importado, 'valor_liquido'] = (
        df_processado.loc[mask_regra_importado, 'valor_liquido'] + 
        df_processado.loc[mask_regra_importado, 'valor_despesas']
    )

    # B) Nacionais: Aplica o Fator para tirar PIS/COFINS do Total
    if fator_pis_cofins != 1.0:
        df_processado.loc[mask_regra_nacional, 'valor_liquido'] = (
            df_processado.loc[mask_regra_nacional, 'valor_liquido'] * fator_pis_cofins
        )

    # 4. Recalcula o Preço Unitário para ficar coerente com o novo Total Net
    df_processado['preco_sem_imposto'] = np.where(
        df_processado['quantidade'] > 0,
        df_processado['valor_liquido'] / df_processado['quantidade'],
        0
    )

    # ==============================================================================

    # 6. Cálculo Inicial (Referência de Mercado)
    df_processado = calcular_ref_mercado_vetorizado(df_processado, ind_atual, ind_anterior_imediato)

    # 7. Recálculo Dinâmico (Regra de Ouro - Indexadores)
    mask_indexador = (df_processado['principaismp'].isna() | (df_processado['principaismp'] == "")) & (df_processado['indexador'].notna())
    
    if mask_indexador.any() and not df_pool.empty:
        mapa_cols = {
            'LME - Zinco': 'Zinco', 'LME - Cobre': 'Cobre', 'LME - Chumbo': 'Chumbo',
            'LME - Níquel': 'Níquel', 'LME - Latão': 'Latão', 
            'LME - Cobre Prata': 'Cobre', 'LME - Prata': 'Prata', 'LME - Alumínio': 'Alumínio',
            'Dólar': 'Dólar', 'Euro': 'Euro', 'DOLAR': 'Dólar', 'EURO': 'Euro', 'USD': 'Dólar', 'EUR': 'Euro'
        }
        indexadores_taxa = ['IGP-M', 'IGPM', 'IPC CHINA', 'IPC', 'IPCA']

        try:
            meses_lista = list(MESES_MAP.keys())
            mes_num = meses_lista.index(mes_input) + 1
            data_ref_atual = pd.to_datetime(f"{ano_input}-{mes_num:02d}-01")
        except:
            data_ref_atual = datetime.now()

        mask_din = (df_processado['principaismp'].fillna('').str.strip() == '') & (df_processado['indexador'].notna())
    
        for idx, row in df_processado[mask_din].iterrows():
            try:
                dt_raw = row['data_preco_anterior']
                if pd.isna(dt_raw) or row['preco_anterior'] <= 0: continue
                dt_compra = pd.to_datetime(dt_raw, dayfirst=not str(dt_raw).startswith('20'), errors='coerce')
                if pd.isna(dt_compra): continue

                nome_ind_original = str(row['indexador']).strip()
                
                if any(x in nome_ind_original.upper() for x in indexadores_taxa):
                    var_final = calcular_inflacao_acumulada(df_pool, nome_ind_original, dt_compra, data_ref_atual)
                    df_processado.at[idx, 'ref_merc'] = row['preco_anterior'] * (1 + var_final)
                else:
                    nome_ind_real = mapa_cols.get(nome_ind_original, nome_ind_original)
                    v_base = buscar_indicador_data(df_pool, nome_ind_real, dt_compra)
                    col_atual_nome = next((c for c in ind_atual.index if str(c).strip().lower() == nome_ind_real.lower()), None)
                    v_at = _safe_float(ind_atual.get(col_atual_nome)) if col_atual_nome else 0.0

                    if v_base and v_base > 0 and v_at > 0:
                        var_dinamica = (v_at / v_base) - 1
                        df_processado.at[idx, 'ref_merc'] = row['preco_anterior'] * (1 + var_dinamica)
                        
            except Exception:
                continue

    # 8. Finalização 
    cols_calc = ['ref_merc', 'quantidade', 'valor_liquido']
    df_processado[cols_calc] = df_processado[cols_calc].apply(pd.to_numeric, errors='coerce')
    
    condicao_saving = (df_processado['ref_merc'] > 0) & df_processado['ref_merc'].notna()
    
    # O 'valor_liquido' AGORA JÁ É LÍQUIDO (NET). 
    # Então podemos comparar direto com o Ref Merc (que também é NET).
    df_processado['saving'] = np.where(condicao_saving, (df_processado['ref_merc'] * df_processado['quantidade']) - df_processado['valor_liquido'], 0)
    
    denominador = df_processado['valor_liquido'].replace(0, np.nan)
    df_processado['saving_perc'] = (df_processado['saving'] / denominador)
    
    no_calc = (df_processado['ref_merc'].fillna(0) <= 0)
    df_processado.loc[no_calc, ['saving', 'saving_perc']] = np.nan

    df_processado['ref_merc'] = df_processado['ref_merc'].round(4)
    df_processado['saving'] = df_processado['saving'].round(2)
    df_processado['saving_perc'] = df_processado['saving_perc'].round(4)

    df_processado = adicionar_data(df_processado, df_original)
    
    # Renomeia no final para exibição
    df_processado = df_processado.rename(columns={'Data': 'data', 'valor_liquido': 'valor_liquido_total'})

    final_cols = [
        'data', 'uf', 'tipo', 'fornecedor', 'codigo', 'descricao_item', 'centro', 
        'indexador', 'principaismp', 
        'mo_base_tm', 'mercado_perc', 'numero_dias', 
        'taxa_internacao', 'mo', 'pf', 'frete', 'premio', 
        'quantidade', 'valor_liquido_total', 'valor_fatura_bruto', # Adicionei valor_fatura_bruto aqui para você conferir
        'preco_sem_imposto', 'preco_anterior', 'data_preco_anterior', 'ref_merc', 'saving', 'saving_perc'
    ]
    
    # Garante que colunas novas existam
    for col in final_cols:
        if col not in df_processado.columns: df_processado[col] = np.nan

    cols_moeda = ['ref_merc', 'saving', 'valor_liquido_total', 'valor_fatura_bruto', 'preco_anterior', 'preco_sem_imposto', 'premio', 'mo_base_tm']
    for c in cols_moeda:
        if c in df_processado.columns:
            df_processado[c] = df_processado[c].round(2)
            
    cols_taxas = ['mo', 'pf', 'frete', 'taxa_internacao', 'mercado_perc', 'saving_perc']
    for c in cols_taxas:
        if c in df_processado.columns:
            df_processado[c] = df_processado[c].round(6)

    return df_processado[final_cols]


def processar_loucas_refatorado(df_original, dados_ref_loucas, df_indicadores, df_conversao, df_historico_indicadores=None):
    """
    Processa itens de Louças com lógica de variação dinâmica (Dólar e IPC China ACUMULADO).
    """
    if df_original.empty: return pd.DataFrame()

    # --- 1. FILTRO E PREPARAÇÃO ---
    df_work = df_original.copy()
    df_work.columns = df_work.columns.str.strip()
    if 'Material' not in df_work.columns: return pd.DataFrame()

    # Limpeza do código para filtro
    df_work['mat_clean'] = df_work['Material'].astype(str).str.strip().str.replace(r'\D+', '', regex=True).str.lstrip('0')
    
    mask_cod = df_work['mat_clean'].str.startswith('12')
    mask_cat = pd.Series([False] * len(df_work), index=df_work.index)
    if 'Categoria' in df_work.columns:
        mask_cat = df_work['Categoria'].astype(str).str.lower().str.contains('lou', na=False)

    df_loucas = df_work[mask_cod | mask_cat].copy()
    if df_loucas.empty: return pd.DataFrame()

    if 'Material' not in df_loucas.columns and 'mat_clean' in df_loucas.columns:
         df_loucas['Material'] = df_loucas['mat_clean']

    # 2. Normalização
    df_normalizado = normalizar_quantidades(df_loucas, df_conversao)
    df_processado = preparar_df_base(df_normalizado)
    if df_processado.empty: return pd.DataFrame()

    # 3. Dados de Referência
    cols_ref = ['codigo', 'preco_anterior']
    if 'data_preco_anterior' in dados_ref_loucas.columns:
        cols_ref.append('data_preco_anterior')
        
    ref_loucas = dados_ref_loucas[cols_ref].copy()
    ref_loucas['codigo'] = normalizar_codigo(ref_loucas['codigo'])
    if 'data_preco_anterior' in ref_loucas.columns:
        ref_loucas = ref_loucas.sort_values('data_preco_anterior', ascending=False)
    ref_loucas = ref_loucas.drop_duplicates(subset=['codigo'])

    # 4. Indicadores (Dados Atuais)
    if 'Tipo_Linha' in df_indicadores.columns:
        ind_atual = df_indicadores[df_indicadores['Tipo_Linha'] == 'ATUAL'].iloc[0] if not df_indicadores[df_indicadores['Tipo_Linha'] == 'ATUAL'].empty else df_indicadores.iloc[0]
    else:
        ind_atual = df_indicadores.iloc[0]

    # Valores Padrão (Fallback)
    vd_padrao = float(ind_atual.get('Variação Dólar', 0.0) or 0.0)
    if abs(vd_padrao) > 2.0: vd_padrao = vd_padrao / 100.0
    
    ipc_padrao = float(ind_atual.get('IPC China', 0.0) or 0.0)
    if abs(ipc_padrao) > 1.0: ipc_padrao = ipc_padrao / 100.0

    # 5. Merge
    for col_drop in ['preco_anterior', 'data_preco_anterior']:
        if col_drop in df_processado.columns: df_processado = df_processado.drop(columns=[col_drop])

    df_processado = df_processado.merge(ref_loucas, on='codigo', how='left')
    if 'preco_anterior' not in df_processado.columns: df_processado['preco_anterior'] = 0.0
    df_processado['preco_anterior'] = df_processado['preco_anterior'].fillna(0.0)

    # 6. CÁLCULO DINÂMICO LINHA A LINHA
    resultados_ref = []
    
    # --- CORREÇÃO DE MÊS APLICADA AQUI ---
    MESES_REV = {
        "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
        "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12
    }
    
    # Pega o mês da planilha (ex: "out") e converte para número (10)
    mes_raw = str(ind_atual.get('Mês', '')).lower().strip()
    if mes_raw.isdigit():
        mes_atual_num = int(mes_raw)
    else:
        # Se for "out", o MESES_REV vai achar o 10. 
        mes_atual_num = MESES_REV.get(mes_raw[:3], datetime.now().month)

    ano_atual_num = int(ind_atual.get('Ano', datetime.now().year))
    data_consulta = pd.to_datetime(f"{ano_atual_num}-{mes_atual_num:02d}-01")
    # -------------------------------------

    for idx, row in df_processado.iterrows():
        preco_ant = row.get('preco_anterior', 0.0)
        data_compra = row.get('data_preco_anterior') if 'data_preco_anterior' in row else None
        
        # A) Variação Dólar
        fator_dolar = 1 + vd_padrao
        # B) IPC China
        fator_ipc = 1 + ipc_padrao

        if pd.notna(data_compra) and df_historico_indicadores is not None:
            try:
                dt_obj = pd.to_datetime(data_compra, dayfirst=True)
                
                # 1. Dólar Dinâmico (Base vs Atual)
                dolar_base = buscar_indicador_data(df_historico_indicadores, 'Dólar', dt_obj)
                dolar_atual = float(ind_atual.get('Dólar', 0.0) or 0.0)
                if dolar_base and dolar_atual and dolar_base > 0:
                    var_dinamica = (dolar_atual / dolar_base) - 1
                    fator_dolar = 1 + var_dinamica
                
                # 2. IPC China Acumulado (Juros Compostos)
                # Usa a mesma função do IGP-M
                var_ipc_acum = calcular_inflacao_acumulada(df_historico_indicadores, 'IPC China', dt_obj, data_consulta)
                if var_ipc_acum != 0:
                    fator_ipc = 1 + var_ipc_acum
                    
            except: pass
        
        ref = preco_ant * fator_ipc * fator_dolar
        resultados_ref.append(ref)

    df_processado['ref_merc'] = resultados_ref
    
    # 7. Finalização
    df_processado['valor_liquido'] = pd.to_numeric(df_processado['valor_liquido'], errors='coerce').fillna(0)
    df_processado['quantidade'] = pd.to_numeric(df_processado['quantidade'], errors='coerce').fillna(0)
    
    condicao_saving = (df_processado['ref_merc'] > 0)
    df_processado['saving'] = np.where(condicao_saving, (df_processado['ref_merc'] * df_processado['quantidade']) - df_processado['valor_liquido'], 0)
    
    denominador = df_processado['valor_liquido'].replace(0, np.nan)
    df_processado['saving_perc'] = (df_processado['saving'] / denominador)
    
    df_processado['ref_merc'] = df_processado['ref_merc'].round(2)
    df_processado['saving'] = df_processado['saving'].round(2)
    df_processado['saving_perc'] = df_processado['saving_perc'].round(4)

    df_processado = adicionar_data(df_processado, df_original)
    df_processado = df_processado.rename(columns={'Data': 'data', 'valor_liquido': 'valor_liquido_total'})
    
    cols = ['data', 'uf', 'tipo', 'fornecedor', 'codigo', 'descricao_item', 'centro', 
            'quantidade', 'valor_liquido_total', 'preco_sem_imposto', 'preco_anterior', 'data_preco_anterior',
            'ref_merc', 'saving', 'saving_perc']
            
    for c in cols: 
        if c not in df_processado.columns: df_processado[c] = np.nan
        
    return df_processado[cols]

def calcular_saving_loucas_vetorizado(df: pd.DataFrame, df_indicadores: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula ref_merc e saving para louças usando dados YTD da linha ATUAL.
    """
    if df.empty:
        return df

    ind_atual = pd.Series()
    
    if 'Tipo_Linha' in df_indicadores.columns:
        # Tenta pegar a linha marcada explicitamente como ATUAL
        filtro = df_indicadores[df_indicadores['Tipo_Linha'] == 'ATUAL']
        if not filtro.empty:
            ind_atual = filtro.iloc[0]
        else:
            # Se não achar, pega a primeira (fallback)
            ind_atual = df_indicadores.iloc[0]
    else:
        # Compatibilidade com versões anteriores
        ind_atual = df_indicadores.iloc[0] if not df_indicadores.empty else pd.Series()

    # ────────────────────────────────────────────────
    # VALORES CRUS + DEBUG
    ipc_raw   = ind_atual.get('IPC China', np.nan)
    dolar_raw = ind_atual.get('Variação Dólar', np.nan)

    # Proteção robusta (O IPC agora vem como decimal do buscar_ipc, ex: 0.025)
    # Se vier > 1 (ex: 2.5), divide por 100. Se vier < 1 (ex: 0.025), mantém.
    ipc   = ipc_raw   / 100 if pd.notna(ipc_raw)   and abs(ipc_raw)   > 1 else (ipc_raw   if pd.notna(ipc_raw)   else 0)
    vd    = dolar_raw / 100 if pd.notna(dolar_raw) and abs(dolar_raw) > 2 else (dolar_raw if pd.notna(dolar_raw) else 0)

    # Cálculo vetorizado dos fatores
    fator_ipc   = 1 + ipc
    fator_dolar = 1 + vd

    # Calcula Ref Mercado
    df['ref_merc'] = df['preco_anterior'] * fator_ipc * fator_dolar

    # 1. Calcula Saving em valor (R$) apenas se preço anterior > 0
    condicao_tem_historico = df['preco_anterior'] > 0
    
    df['saving'] = np.where(
        condicao_tem_historico,
        (df['ref_merc'] - df['preco_sem_imposto']) * df['quantidade'],
        0.0
    )

    # 2. Calcula Saving %
    df['saving_perc'] = np.where(
        (df['valor_liquido_total'] != 0) & (df['valor_liquido_total'].notna()),
        df['saving'] / df['valor_liquido_total'],
        0.0
    )

    return df

def enriquecer_com_compradores(df_resultado: pd.DataFrame, df_compradores: pd.DataFrame) -> pd.DataFrame:
    """
    Adiciona colunas 'Categoria' e 'Comprador' fazendo match exato do código do Material.
    """
    
    if df_resultado.empty:
        return df_resultado

    # Remove colunas antigas se já existirem para evitar duplicidade no merge
    if 'categoria' in df_resultado.columns: df_resultado.drop(columns=['categoria'], inplace=True)
    if 'comprador' in df_resultado.columns: df_resultado.drop(columns=['comprador'], inplace=True)

    if df_compradores.empty or 'Material' not in df_compradores.columns:
        df_resultado['categoria'] = 'Outros'
        df_resultado['comprador'] = 'N/A'
        return df_resultado

    # Garante que as chaves de ligação sejam strings limpas
    df_resultado['codigo'] = df_resultado['codigo'].astype(str).str.strip()
    
    # Prepara a tabela de referência (seleciona só o necessário e renomeia para facilitar debug se quiser)
    # A normalização de 'Material' (lstrip 0) já foi feita no carregamento do arquivo.
    df_ref = df_compradores[['Material', 'Categoria', 'Comprador']].copy()
    
    # Remove duplicatas de material na referência para não explodir linhas (pega o primeiro que achar)
    df_ref = df_ref.drop_duplicates(subset=['Material'], keep='first')

    # --- EXECUTA O MERGE (LEFT JOIN) ---
    # df_resultado['codigo'] <---> df_ref['Material']
    df_merged = pd.merge(
        df_resultado,
        df_ref,
        left_on='codigo',
        right_on='Material',
        how='left'
    )
    
    # Preenche vazios (quem não achou na tabela)
    df_merged['Categoria'] = df_merged['Categoria'].fillna('Outros')
    df_merged['Comprador'] = df_merged['Comprador'].fillna('N/A')
    
    # Renomeia para minúsculo para manter padrão do sistema (opcional, mas recomendado)
    df_merged = df_merged.rename(columns={'Categoria': 'categoria', 'Comprador': 'comprador'})
    
    # Remove a coluna 'Material' que veio do merge (pois já temos 'codigo')
    if 'Material' in df_merged.columns:
        df_merged.drop(columns=['Material'], inplace=True)

    return df_merged

def gerar_aba_por_item(df_consolidado: pd.DataFrame) -> pd.DataFrame:
    if df_consolidado.empty:
        return df_consolidado

    df = df_consolidado.copy()
    
    # Extrai o ano para o novo agrupamento
    if 'data' in df.columns:
        df['ano_grupo'] = pd.to_datetime(df['data']).dt.year
    else:
        df['ano_grupo'] = datetime.now().year

    # 1. Definição das chaves de Agrupamento incluindo o ANO
    group_cols = ['ano_grupo', 'codigo', 'descricao_item', 'tipo']

    # 2. Dicionário de Agregação
    agg_dict = {
        'quantidade': 'sum',
        'valor_liquido_total': 'sum',
        'saving': 'sum',
        'indexador': 'first',
        'principaismp': 'first', 
        'categoria': 'first',
        'comprador': 'first'
    }

    agg_dict_final = {k: v for k, v in agg_dict.items() if k in df.columns}

    # 3. Executa o Groupby
    df_resumo = df.groupby(group_cols, as_index=False).agg(agg_dict_final)

    # 4. Renomeia a coluna do ano para 'data' conforme solicitado
    df_resumo.rename(columns={'ano_grupo': 'data'}, inplace=True)

    # 5. Recalcula o Saving %
    df_resumo['saving_perc'] = np.where(
        df_resumo['valor_liquido_total'] != 0,
        (df_resumo['saving'] / df_resumo['valor_liquido_total']),
        0.0
    )

    # 5. Arredondamento e Limpeza
    cols_numericas = ['valor_liquido_total', 'saving', 'saving_perc']
    for col in cols_numericas:
        if col in df_resumo.columns:
            df_resumo[col] = df_resumo[col].round(2)

    # 6. Ordenação (Opcional: mostra os maiores savings/prejuízos primeiro)
    if 'saving' in df_resumo.columns:
        df_resumo = df_resumo.sort_values(by='saving', ascending=True)

    return df_resumo

def buscar_indicador_data(df_historico, indicador_nome, data_alvo):
    """
    Busca valor do indicador no histórico usando ANO + MÊS.
    Versão unificada: Blindada contra tipos (int/str) e nomes de colunas.
    """
    if df_historico is None or df_historico.empty or pd.isna(data_alvo):
        return None

    try:
        data_alvo = pd.to_datetime(data_alvo, errors='coerce')
        if pd.isna(data_alvo): return None

        ano_alvo = data_alvo.year
        mes_alvo = data_alvo.month

        MESES_REV = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
                     "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}

        df = df_historico.copy()

        # Normaliza ANO para inteiro (resolve o bug do "2024.0")
        df['Ano_limpo'] = pd.to_numeric(df['Ano'], errors='coerce').fillna(0).astype(int)

        # Normaliza MÊS para número (trata "jan", "Janeiro" ou "1")
        def parse_mes(x):
            s = str(x).strip().lower()
            if s.isdigit(): return int(s)
            return MESES_REV.get(s[:3], 0)
        df['Mes_limpo'] = df['Mês'].apply(parse_mes)

        # Filtra a linha exata
        match = df[(df['Ano_limpo'] == ano_alvo) & (df['Mes_limpo'] == mes_alvo)]

        if match.empty:
            return None

        # Busca a coluna ignorando acentos/espaços (Dólar vs Dolar)
        col_procurada = str(indicador_nome).strip().lower()
        col_real = next((c for c in match.columns if str(c).strip().lower() == col_procurada), None)

        return _safe_float(match.iloc[0][col_real]) if col_real else None
    except:
        return None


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

# Em Funções/processamento_de_dados.py

def exibir_ultra_debug(df_resultado: pd.DataFrame, df_indicadores: pd.DataFrame, inputs_fixos: pd.DataFrame, df_historico_indicadores: pd.DataFrame = None):
    """
    PAINEL DE AUDITORIA: VERSÃO 100% GRANULAR (SEM LISTAS DE EXCEÇÃO)
    - Obedece estritamente as colunas do item: 'mo', 'pf', 'frete'.
    - Mantém TODAS as fórmulas químicas de MP detalhadas.
    - Se o item tiver 0 na planilha, calcula 0. Se tiver valor, calcula o valor.
    - AGORA MOSTRA A REGRA DE PREÇO (PIS/COFINS ou DESPESAS IMPORTAÇÃO).
    """
    st.markdown("---")
    st.header("🕵️‍♂️ ULTRA DEBUG: Auditoria de Fórmulas (Granular)")

    if df_resultado.empty:
        st.warning("Sem dados para auditar.")
        return

    # --- HELPER RESTAURADO (Sua lógica exata) ---
    def _buscar_valor_historico_local(df, indicador, data):
        if df is None or df.empty or pd.isna(data): return None
        try:
            mes = data.month
            ano = data.year
            MESES_REV = {
                "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
                "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12
            }
            
            mask_ano = df['Ano'].astype(str).str.strip() == str(ano).strip()
            df_ano = df[mask_ano]
            
            if df_ano.empty: return None
            
            for idx, row in df_ano.iterrows():
                m_val = str(row['Mês']).strip().lower()
                m_num = MESES_REV.get(m_val[:3], 0)
                if m_num == 0 and m_val.isdigit(): m_num = int(m_val)
                
                if m_num == mes:
                    val = row.get(indicador)
                    try:
                        if pd.isna(val) or str(val).strip() == '': return 0.0
                        s = str(val).replace('R$', '').replace('%', '').strip()
                        if ',' in s: 
                            s = s.replace('.', '').replace(',', '.')
                        return float(s)
                    except: return 0.0
            return None
        except: return None

    # --- 1. DADOS DE REFERÊNCIA & POOL ---
    try:
        if df_indicadores.empty:
            st.error("Tabela de indicadores vazia.")
            return

        if 'Tipo_Linha' in df_indicadores.columns:
             ind_atual = df_indicadores[df_indicadores['Tipo_Linha'] == 'ATUAL'].iloc[0] if not df_indicadores[df_indicadores['Tipo_Linha'] == 'ATUAL'].empty else df_indicadores.iloc[0]
        else:
             ind_atual = df_indicadores.iloc[0]

        MESES_REV_DEBUG = {
            "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
            "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12,
            "janeiro": 1, "fevereiro": 2, "março": 3, "abril": 4, "maio": 5, "junho": 6,
            "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12
        }
        
        mes_raw_dbg = str(ind_atual.get('Mês', '')).lower().strip()
        
        # Lógica inteligente: se for número usa, se for texto traduz
        if mes_raw_dbg.isdigit():
            mes_atual_dbg = int(mes_raw_dbg)
        else:
            mes_atual_dbg = MESES_REV_DEBUG.get(mes_raw_dbg[:3], datetime.now().month)
        
        ano_atual_dbg = int(ind_atual.get('Ano', datetime.now().year))
        
        # ESTA É A VARIÁVEL QUE VAI SALVAR O CÁLCULO
        data_ref_debug = pd.to_datetime(f"{ano_atual_dbg}-{mes_atual_dbg:02d}-01")
        
        # Pool
        df_pool = df_historico_indicadores.copy() if df_historico_indicadores is not None else pd.DataFrame()
        try:
            df_atual_row = ind_atual.to_frame().T
            df_pool = pd.concat([df_pool, df_atual_row], ignore_index=True)
        except: pass

        ind_anterior_imediato = None
        if 'Tipo_Linha' in df_indicadores.columns:
            linha_m1 = df_indicadores[df_indicadores['Tipo_Linha'] == 'ANTERIOR_IMEDIATO']
            if not linha_m1.empty: ind_anterior_imediato = linha_m1.iloc[0]
        
        if ind_anterior_imediato is None: ind_anterior_imediato = ind_atual

        tbf_taxa = float(ind_atual.get('TBF Estimada', 0.0) or 0.0) / 100
        
        # --- NOVO: PEGA O FATOR PIS/COFINS PARA EXIBIÇÃO ---
        fator_pis_cofins_dbg = 1.0
        if not inputs_fixos.empty and 'Conversao_pis_cofins' in inputs_fixos.columns:
            try:
                val = float(inputs_fixos['Conversao_pis_cofins'].iloc[0])
                if val > 0: fator_pis_cofins_dbg = val
            except: pass
        # ---------------------------------------------------

    except Exception as e:
        st.error(f"Erro crítico inputs Debug: {e}")
        return
    
    # --- [INÍCIO DO DEBUGGER DE DADOS BRUTOS] ---
    with st.expander("🔍 RAIO-X DOS DADOS (O que o Python está lendo?)", expanded=True):
        st.warning("Verifique se os valores abaixo correspondem à realidade:")
        c_dbg1, c_dbg2 = st.columns(2)
        with c_dbg1:
            st.markdown("### 📋 Linha 'ATUAL' Completa")
            st.write(ind_atual)
            st.info(f"Fator PIS/COFINS (Lido): **{fator_pis_cofins_dbg}**")
        with c_dbg2:
            st.markdown("### 🔬 Teste de Tipos (Colunas Críticas)")
            cols_teste = ['Dólar', 'Cobre', 'Zinco', 'Níquel', 'IPC China', 'IGP-M']
            for col in cols_teste:
                val = ind_atual.get(col)
                msg = "❌ None" if val is None else f"Valor: `{val}`\nTipo: `{type(val).__name__}`"
                st.info(f"**{col}**:\n{msg}")
        st.markdown("---")
    # --- [FIM DO DEBUGGER] ---

    # --- 2. PREPARAÇÃO DADOS DE TRABALHO ---
    df_work = df_resultado.copy()
    for col in ['principaismp', 'indexador', 'tipo', 'codigo', 'descricao_item', 'uf']:
        if col not in df_work.columns: df_work[col] = ''
        df_work[col] = df_work[col].astype(str).replace('nan', '')
    
    def safe_float(val):
        try:
            if isinstance(val, (int, float)): return float(val)
            if pd.isna(val) or str(val).strip() == '': return 0.0
            s = str(val).replace('R$', '').replace(' ', '').replace('%', '').strip()
            if ',' in s: s = s.replace('.', '').replace(',', '.')
            return float(s)
        except: return 0.0

    # !!! CRÍTICO: Carrega as colunas novas do item para o Debug !!!
    cols_params = ['preco_anterior', 'mo_base_tm', 'mercado_perc', 'numero_dias', 
                   'mo', 'pf', 'frete', 'premio', 'taxa_internacao', 'valor_despesas', 'valor_liquido_total', 'quantidade']
    
    for c in cols_params:
        if c not in df_work.columns: df_work[c] = 0.0
        df_work[f"{c}_num"] = df_work[c].apply(safe_float)

    # --- 3. HELPER INDICADORES ---
    mapa_colunas = {
        'LME - Latão': 'Cobre', 'LME - Cobre': 'Cobre', 'LME - ZINCO': 'Zinco', 
        'LME - Zinco': 'Zinco', 'LME - Níquel': 'Níquel', 'LME - Chumbo': 'Chumbo',
        'LME - Prata': 'Prata', 'LME - Cobre Prata': 'Cobre', 'LME - Alumínio': 'Alumínio',
        'Dólar': 'Dólar', 'Euro': 'Euro', 'IGP-M': 'IGP-M'
    }

    def get_ind(row_ind, nome):
        nome = str(nome)
        real = mapa_colunas.get(nome, nome)
        if real in row_ind: return float(row_ind[real])
        for k in row_ind.index:
            if str(real).upper() == str(k).upper(): return float(row_ind[k])
        return 0.0

    # --- 4. AUDITORIA ---
    def auditar_exemplo(item, tipo_calculo):
        titulo = item['principaismp'] if tipo_calculo == 'commodity' else (item['indexador'] if tipo_calculo == 'indexador' else "Louças")
        
        with st.expander(f" {titulo} | {item['codigo']} - {item['descricao_item']}", expanded=False):
            try:
                # =========================================================
                # NOVO BLOCO DE VISUALIZAÇÃO DE PREÇIFICAÇÃO (PIS/COFINS)
                # =========================================================
                st.markdown("#### 0. Regra de Precificação (Novo)")
                
                is_louca = str(item['codigo']).startswith('12') or 'lou' in str(item.get('tipo', '')).lower()
                is_ex = str(item['uf']).strip().upper() == 'EX'
                cod = str(item['codigo'])
                is_excecao = '2833000' in cod or '3267700' in cod
                
                vlr_liq = item['valor_liquido_total_num']
                vlr_desp = item['valor_despesas_num']
                qtd = item['quantidade_num']
                
                if is_ex and not is_louca:
                    st.info("📦 **Regra: IMPORTADO (UF=EX)**")
                    st.write(f"Vlr Líquido: R$ {vlr_liq:,.2f} | Despesas: R$ {vlr_desp:,.2f} | Qtd: {qtd}")
                    if qtd > 0:
                        calc_imp = (vlr_liq + vlr_desp) / qtd
                        st.code(f"Preço = ({vlr_liq:.2f} + {vlr_desp:.2f}) / {qtd:.0f} = R$ {calc_imp:.4f}")
                    else:
                        st.error("Quantidade Zero.")
                
                elif not is_ex and not is_louca and not is_excecao:
                    st.info(f"🇧🇷 **Regra: NACIONAL (PIS/COFINS)** | Fator: {fator_pis_cofins_dbg}")
                    if qtd > 0:
                        preco_cru = vlr_liq / qtd
                        preco_final = preco_cru * fator_pis_cofins_dbg
                        st.write(f"Preço Original (s/ ajuste): R$ {preco_cru:.4f}")
                        st.code(f"Preço Final = {preco_cru:.4f} * {fator_pis_cofins_dbg} = R$ {preco_final:.4f}")
                    else:
                        st.error("Quantidade Zero.")
                
                else:
                    motivo = "Louça" if is_louca else ("Exceção Código" if is_excecao else "Padrão")
                    st.warning(f"🛡️ **Regra: SEM AJUSTE** ({motivo})")
                    if qtd > 0:
                        st.write(f"Preço = {vlr_liq:.2f} / {qtd} = R$ {vlr_liq/qtd:.4f}")

                st.divider()
                # =========================================================

                c1, c2 = st.columns([0.4, 0.6])
                
                with c1:
                    st.markdown("### 📥 Parâmetros do Item")
                    if tipo_calculo == 'commodity':
                        # Exibe EXATAMENTE o que veio da planilha (Inputs Itens)
                        st.write(f"🔹 **Taxa Int. (Ref 1.18):** {item['taxa_internacao_num']:.4f}")
                        st.write(f"🔹 **Prêmio Metal:** {item['premio_num']:.4f}")
                        st.divider()
                        st.write(f"🔹 **MO (%):** {item['mo_num']:.4%}")
                        st.write(f"🔹 **Perda (%):** {item['pf_num']:.4%}")
                        st.write(f"🔹 **Frete (%):** {item['frete_num']:.4%}")
                        st.divider()
                        st.write(f"🔹 **MO Base (TM):** {item['mo_base_tm_num']:.4f}")
                        st.write(f"🔹 **Dias Fin.:** {item['numero_dias_num']:.0f}")
                        st.write(f"🔹 **Mercado:** {item['mercado_perc_num']:.4f}")
                    else:
                        st.write(f"**Preço Ant:** {item['preco_anterior_num']:.4f}")
                        data_compra_raw = item.get('data_preco_anterior')
                        if pd.notna(data_compra_raw): st.write(f"📅 **Data:** {data_compra_raw}")

                with c2:
                    st.markdown("### 📝 Memória de Cálculo (Ref. Mercado)")
                    
                    if tipo_calculo == 'commodity':
                        dol = get_ind(ind_anterior_imediato, 'Dólar')
                        cu = get_ind(ind_anterior_imediato, 'Cobre')
                        zn = get_ind(ind_anterior_imediato, 'Zinco')
                        pb = get_ind(ind_anterior_imediato, 'Chumbo')
                        ni = get_ind(ind_anterior_imediato, 'Níquel')
                        pal = get_ind(ind_anterior_imediato, 'Paládio')
                        
                        # --- EXIBIÇÃO DOS METAIS DE REFERÊNCIA (NOVO) ---
                        mes_ref = ind_anterior_imediato.get('Mês', 'ND')
                        ano_ref = ind_anterior_imediato.get('Ano', 'ND')
                        st.info(f"🗓️ **Mês de Referência:** {mes_ref}/{ano_ref}")
                        
                        k1, k2, k3 = st.columns(3)
                        with k1:
                            st.markdown(f"**Dólar:** {dol:.4f}")
                            st.markdown(f"**Cobre:** {cu:.2f}")
                        with k2:
                            st.markdown(f"**Zinco:** {zn:.2f}")
                            st.markdown(f"**Chumbo:** {pb:.2f}")
                        with k3:
                            st.markdown(f"**Níquel:** {ni:.2f}")
                            st.markdown(f"**Paládio:** {pal:.2f}")
                        
                        st.divider()
                        # ------------------------------------------------
                        
                        mp_nome = str(item['principaismp']).upper()
                        mp_calc = 0.0
                        
                        # Recupera variáveis do item
                        taxa_int = item['taxa_internacao_num'] if item['taxa_internacao_num'] > 0 else 1.18
                        premio_item = item['premio_num']
                        
                        st.markdown("**1. Custo Matéria-Prima (MP)**")
                        
                        # --- FÓRMULAS DE MP COMPLETAS (SEM CORTES) ---
                        if "SUCATA LATAO" in mp_nome or "SUCATA LATÃO" in mp_nome:
                            st.markdown("**Fórmula:** (Cobre * Dólar) / 1000")
                            mp_calc = (cu * dol ) / 1000
                            st.code(f"MP = ({cu:.2f} * {dol:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "SUCATA BRONZE" in mp_nome:
                            st.markdown("**Fórmula:** (Cobre * Dólar) / 1000")
                            mp_calc = (cu * dol) / 1000
                            st.code(f"MP = ({cu:.2f} * {dol:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "LIGA CLA" in mp_nome:
                            st.markdown("**Fórmula:** ((Cu * 61%) + (Zn * 36%) + (Pb * 3%)) * Dólar * Taxa / 1000")
                            mix = (cu*0.61) + (zn*0.36) + (pb*0.03)
                            mp_calc = (mix * dol * taxa_int) / 1000
                            st.code(f"MP = ({mix:.2f} * {dol:.4f} * {taxa_int:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "LIGA FORJA" in mp_nome:
                            st.markdown("**Fórmula:** ((Cu * 59%) + (Zn * 39%) + (Pb * 2%)) * Dólar * Taxa / 1000")
                            mix = (cu*0.59) + (zn*0.39) + (pb*0.02)
                            mp_calc = (mix * dol * taxa_int) / 1000
                            st.code(f"MP = ({mix:.2f} * {dol:.4f} * {taxa_int:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "BAIXO CHUMBO" in mp_nome:
                            st.markdown("**Fórmula:** ((Cu * 62%) + (Zn * 36%) + (Pb * 2%)) * Dólar * Taxa / 1000")
                            mix = (cu*0.62) + (zn*0.36) + (pb*0.02)
                            mp_calc = (mix * dol * taxa_int) / 1000
                            st.code(f"MP = ({mix:.2f} * {dol:.4f} * {taxa_int:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "FIO MÁQ" in mp_nome or "CARTUCHO" in mp_nome:
                            st.markdown("**Fórmula:** ((Cu * 63%) + (Zn * 37%)) * Dólar * Taxa / 1000")
                            mix = (cu*0.63) + (zn*0.37)
                            mp_calc = (mix * dol * taxa_int) / 1000
                            st.code(f"MP = ({mix:.2f} * {dol:.4f} * {taxa_int:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "ZINCO" in mp_nome:
                            st.markdown("**Fórmula:** ((Zinco + Prêmio) * Dólar) / 1000")
                            mp_calc = ((zn + premio_item) * dol) / 1000
                            st.code(f"MP = (({zn:.2f} + {premio_item:.2f}) * {dol:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "NÍQUEL" in mp_nome or "NIQUEL" in mp_nome:
                            st.markdown("**Fórmula:** (Níquel * Dólar) / 1000")
                            mp_calc = (ni * dol) / 1000
                            st.code(f"MP = ({ni:.2f} * {dol:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "PALÁDIO" in mp_nome or "PALADIO" in mp_nome:
                            st.markdown("**Fórmula:** (Paládio * Dólar * 5.1) / 31.1035")
                            mp_calc = (pal * dol * 5.1) / 31.1035
                            st.code(f"MP = ({pal:.2f} * {dol:.4f} * 5.1) / 31.1035 = {mp_calc:.4f}")
                        elif "COBRE" in mp_nome: 
                            st.markdown("**Fórmula:** (Cobre * Dólar) / 1000")
                            mp_calc = (cu * dol) / 1000
                            st.code(f"MP = ({cu:.2f} * {dol:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "CORPO HIDROMETRO" in mp_nome:
                            st.markdown("**Fórmula:** (Cobre * Dólar) / 1000")
                            # Calcula para exibir
                            mp_calc = (cu * dol) / 1000
                            st.code(f"MP = ({cu:.2f} * {dol:.4f} / 1000 = {mp_calc:.4f}")
                        
                        # --- CÁLCULO CUSTOS ADICIONAIS (SEM REGRAS DE EXCEÇÃO) ---
                        # Aqui está a mudança: Não tem IF. Tem conta direta.
                        
                        st.markdown("**2. Custos Adicionais**")
                        
                        # MO (Valor da Planilha)
                        mo_perc = item['mo_num']
                        mo_val = item['mo_base_tm_num'] * (1 + mo_perc)
                        st.caption(f"🔧 **MO:** {item['mo_base_tm_num']:.4f} * (1 + {mo_perc:.2%}) = **{mo_val:.4f}**")
                        
                        # Perda (Valor da Planilha)
                        pf_perc = item['pf_num']
                        perda = mp_calc * pf_perc
                        st.caption(f"🔥 **Perda:** {mp_calc:.4f} * {pf_perc:.2%} = **{perda:.4f}**")
                        
                        # Financeiro (Sempre calcula sobre a base acumulada)
                        base_fin = mp_calc + mo_val + perda
                        dias = item['numero_dias_num'] if item['numero_dias_num'] > 0 else 30
                        fin = base_fin * (((1+tbf_taxa)**(dias/30)) - 1)
                        st.caption(f"💰 **Financ:** ({base_fin:.2f}) * ((1+{tbf_taxa:.2%})^({dias:.0f}/30)-1) = **{fin:.4f}**")
                        
                        # Frete (Valor da Planilha - Se for 0%, vai dar 0)
                        frete_perc_item = item['frete_num']
                        base_frete = base_fin + fin
                        frete = base_frete * frete_perc_item
                        st.caption(f"🚚 **Frete:** ({base_frete:.2f}) * {frete_perc_item:.2%} = **{frete:.4f}**")
                        
                        # Totais
                        soma = mp_calc + mo_val + perda + fin + frete
                        merc = item['mercado_perc_num'] if item['mercado_perc_num'] != 0 else 1.0
                        final = soma * merc
                        
                        st.divider()
                        st.markdown(f"**Total Custos:** R$ {soma:.4f}")
                        st.success(f"REF = {soma:.4f} * {merc} (Mercado) = R$ {final:.4f}")

                    elif tipo_calculo == 'indexador':
                        # Lógica indexador (mantida)
                        p_ant = item['preco_anterior_num']
                        var = 0.0
                        msg_metodo = "YTD (Padrão)"

                        if 'IGP-M' in str(item['indexador']).upper() or 'IPC' in str(item['indexador']).upper():
                            try:
                                if pd.notna(data_compra_raw) and not df_pool.empty:
                                    dt_obj = pd.to_datetime(data_compra_raw, dayfirst=True)
                                    mes_atual_num = MESES_MAP.get(ind_atual['Mês'], datetime.now().month)
                                    ano_atual_num = int(ind_atual['Ano'])
                                    var = calcular_inflacao_acumulada(df_pool, 'IGP-M', dt_obj, data_ref_debug)                                   
                                    msg_metodo = "Acumulado Real (Desde Compra)"
                                else:
                                    raise Exception("Sem data")
                            except:
                                v_at = get_ind(ind_atual, 'IGP-M')
                                var = v_at / 100 
                                msg_metodo = "IGP-M YTD (Fallback)"
                        else:
                            v_base_compra = None
                            if pd.notna(data_compra_raw) and not df_pool.empty:
                                try:
                                    dt_obj = pd.to_datetime(data_compra_raw, dayfirst=True)
                                    col_nome = mapa_colunas.get(str(item['indexador']), str(item['indexador']))
                                    v_base_compra = _buscar_valor_historico_local(df_pool, col_nome, dt_obj)
                                except: pass
                            
                            v_atual = get_ind(ind_atual, item['indexador'])
                            
                            if v_base_compra is not None and v_base_compra > 0 and v_atual > 0:
                                var = (v_atual / v_base_compra) - 1
                                msg_metodo = f"Dinâmico (Base: {v_base_compra:.2f})"
                            else:
                                col_var = f"Variação {item['indexador']}"
                                var = float(ind_atual.get(col_var, 0.0))

                        st.write(f"**Método:** {msg_metodo}")
                        st.code(f"Variação = {var:.4%}")
                        st.success(f"REF = {p_ant:.4f} * {(1+var):.4f} = R$ {p_ant * (1+var):.4f}")

                    elif tipo_calculo == 'louca':
                        # Lógica Louça (mantida)
                        p_ant = item['preco_anterior_num']
                        ipc_raw = get_ind(ind_atual, 'IPC China')
                        ipc = ipc_raw / 100 if abs(ipc_raw) > 1 else ipc_raw
                        msg_ipc = "YTD (Padrão)"

                        data_compra = item.get('data_preco_anterior')
                        if pd.notna(data_compra) and not df_pool.empty:
                            try:
                                dt_obj = pd.to_datetime(data_compra, dayfirst=True)
                                mes_atual_num = MESES_MAP.get(ind_atual['Mês'], datetime.now().month)
                                ano_atual_num = int(ind_atual['Ano'])
                                var_ipc_acum = calcular_inflacao_acumulada(df_pool, 'IPC China', dt_obj, data_ref_debug)
                                if var_ipc_acum != 0:
                                    ipc = var_ipc_acum
                                    msg_ipc = "Acumulado Real"
                            except: pass

                        vd_raw = get_ind(ind_atual, 'Variação Dólar')
                        vd_padrao = vd_raw / 100 if abs(vd_raw) > 2 else vd_raw
                        fator_dolar = 1 + vd_padrao
                        msg_dolar = "YTD (Padrão)"

                        if pd.notna(data_compra) and not df_pool.empty:
                            try:
                                dt_obj = pd.to_datetime(data_compra, dayfirst=True)
                                dolar_base = _buscar_valor_historico_local(df_pool, 'Dólar', dt_obj)
                                dolar_atual = get_ind(ind_atual, 'Dólar')
                                if dolar_base is not None and dolar_base > 0 and dolar_atual > 0:
                                    var_dinamica = (dolar_atual / dolar_base) - 1
                                    fator_dolar = 1 + var_dinamica
                                    msg_dolar = f"Dinâmico (Base: {dolar_base:.4f})"
                            except: pass

                        st.markdown("**Fatores:**")
                        st.code(f"IPC China ({msg_ipc}) = {ipc:.4%} (Fator {1+ipc:.4f})")
                        st.code(f"Dólar ({msg_dolar}) = {fator_dolar-1:.4%} (Fator {fator_dolar:.4f})")
                        final = p_ant * (1 + ipc) * fator_dolar
                        st.markdown("**Cálculo Final:**")
                        st.code(f"{p_ant:.2f} * (1+{ipc:.4f}) * ({fator_dolar:.4f})")
                        st.success(f"REF = R$ {final:.4f}")

            except Exception as e:
                st.error(f"Erro visualização: {e}")

    # --- 5. EXIBIÇÃO ---
    mps = df_work[df_work['principaismp'] != '']['principaismp'].unique()
    if len(mps) > 0:
        st.subheader("🛠️ Commodities")
        for mp in mps:
            ex = df_work[(df_work['principaismp'] == mp) & (df_work['preco_anterior_num'] > 0.01)]
            if not ex.empty: auditar_exemplo(ex.iloc[0], 'commodity')

    idxs = df_work[(df_work['principaismp'] == '') & (df_work['indexador'] != '')]['indexador'].unique()
    if len(idxs) > 0:
        st.subheader("📈 Indexadores")
        for idx in idxs:
            ex = df_work[(df_work['indexador'] == idx) & (df_work['principaismp'] == '')]
            if not ex.empty: auditar_exemplo(ex.iloc[0], 'indexador')

    mask_loucas = df_work['tipo'].astype(str).str.lower().str.contains('lou', na=False) | df_work['codigo'].astype(str).str.startswith('12')
    loucas = df_work[mask_loucas]
    if not loucas.empty:
        st.subheader("🏺 Louças")
        ex = loucas[loucas['preco_anterior_num'] > 0.01]
        if not ex.empty: 
            auditar_exemplo(ex.iloc[0], 'louca')
        else:
            st.warning("⚠️ Louças encontradas mas com preço zerado.")
            auditar_exemplo(loucas.iloc[0], 'louca')