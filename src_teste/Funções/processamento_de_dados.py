import pandas as pd
import numpy as np
import streamlit as st
from datetime import datetime

MESES_MAP = {
    "Janeiro": "jan", "Fevereiro": "fev", "Março": "mar", "Abril": "abr", "Maio": "mai", "Junho": "jun",
    "Julho": "jul", "Agosto": "ago", "Setembro": "set", "Outubro": "out", "Novembro": "nov", "Dezembro": "dez"
}

# --- FUNÇÕES AUXILIARES ---

def excluir_sucata_e_beneficiamento(df_original: pd.DataFrame) -> pd.DataFrame:
    """
    Remove itens de Sucata e Beneficiamento do DataFrame principal,
    com base na lógica do utils.py.
    """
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
    
    erros_encontrados = set()

    def get_fator(row):
        unidade = str(row[COL_UNIDADE]).strip().upper()
        material = str(row['Material']).strip()
        tupla_item = (material, unidade) # Chave para o dicionário
        
        # 1. Tenta conversão simples
        if unidade in CONVERSOES_SIMPLES:
            return CONVERSOES_SIMPLES[unidade]
            
        # 2. Tenta conversão complexa (AGORA USANDO O DICIONÁRIO)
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
    Limpa e agrega o DataFrame base (V10 - Com UF e Fornecedor).
    Mantém todos os logs e regras de exceção originais.
    """
    print("[DEBUG] Iniciando preparar_df_base...")
    df = df_filtrado_e_normalizado.copy()

    # --- 1. Normalização e Limpeza Inicial ---
    # Garante que Material é string limpa e numérica
    df['Material'] = (
        df['Material']
        .astype(str)
        .str.strip()
        .str.replace(r'\D+', '', regex=True)
        .str.lstrip('0')
    )

    # --- NOVO: Captura de UF e Fornecedor (Mantendo para Itens e Louças) ---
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

    # Garante tipos numéricos
    df['Valor líquido'] = pd.to_numeric(df['Valor líquido'], errors='coerce').fillna(0)
    df['Quantidade_Convertida'] = pd.to_numeric(df['Quantidade_Convertida'], errors='coerce').fillna(0)

    # --- 2. Separar Itens de Frete ---
    frete_cfops = {'2352', '1352','2352AA', '1352AA'}
    df['is_frete'] = df['CFOP'].astype(str).str.strip().isin(frete_cfops)

    # --- 3. Agrupar Itens e Fretes SEPARADAMENTE ---
    # Chaves de agrupamento (UF e Fornecedor adicionados aqui)
    group_keys = ['Material', 'Descrição do item', 'Centro', 'uf', 'fornecedor']
    
    # Agrupa ITENS (is_frete == False)
    df_itens = df[~df['is_frete']].groupby(group_keys, as_index=False).agg(
        valor_item_total=('Valor líquido', 'sum'),
        qtd_item_total=('Quantidade_Convertida', 'sum')
    )
    
    # Agrupa FRETES (is_frete == True)
    # Agrupamos frete apenas por Material/Centro para garantir o merge correto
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
    
    # Preenche com 0 onde não tem frete
    df_final = df_final.fillna(0)

    # --- 4.5. REGRA DE EXCEÇÃO ---
    # Zera o frete especificamente para o item 10001073000
    item_sem_frete = '10001073000'
    mask_excecao = df_final['Material'] == item_sem_frete
    if mask_excecao.any():
        df_final.loc[mask_excecao, 'valor_frete_total'] = 0
    # ------------------------------------

    # --- 5. Lógica de Totais e Preço Unitário ---
    df_final['valor_liquido'] = df_final['valor_item_total'] + df_final['valor_frete_total']
    df_final['quantidade'] = df_final['qtd_item_total']

    # CÁLCULO DO PREÇO UNITÁRIO REAL: (Total Gasto) / (Quantidade Peças)
    df_final['preco_sem_imposto'] = np.where(
        df_final['quantidade'] > 0,
        df_final['valor_liquido'] / df_final['quantidade'],
        0
    )
    
    df_final['preco_anterior'] = 0 

    # Renomeia para o padrão do sistema
    agrupado_final = df_final.rename(columns={
        'Material': 'codigo',
        'Descrição do item': 'descricao_item',
        'Centro': 'centro'
    })
    
    print(f"[DEBUG] Concluído: preparar_df_base. {len(agrupado_final)} linhas geradas.")
    
    # Retorna as colunas necessárias, incluindo UF e Fornecedor
    colunas_finais = ['codigo', 'descricao_item', 'centro', 'uf', 'fornecedor', 'valor_liquido', 'quantidade', 'preco_sem_imposto']
    colunas_presentes = [col for col in colunas_finais if col in agrupado_final.columns]
    
    return agrupado_final[colunas_presentes]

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

def calcular_mp_vetorizado(df: pd.DataFrame, linha_indicadores: pd.Series, premio_metal: float) -> pd.Series:
    # --- 1. PREPARAÇÃO DOS INDICADORES ---
    # Usa get com valor default 0.0 direto
    dolar = float(linha_indicadores.get('Dólar', 0.0) or 0.0)
    cobre = float(linha_indicadores.get('Cobre', 0.0) or 0.0)
    zinco = float(linha_indicadores.get('Zinco', 0.0) or 0.0)
    chumbo = float(linha_indicadores.get('Chumbo', 0.0) or 0.0)
    niquel = float(linha_indicadores.get('Níquel', 0.0) or 0.0)
    paladio = float(linha_indicadores.get('Paládio', 0.0) or 0.0)

    # --- 2. PREPARAÇÃO DA COLUNA DE BUSCA ---
    # Garante que é string para não dar erro no contains
    mp_col = df['principaismp'].fillna('').astype(str)

    # --- 3. CONDIÇÕES INTELIGENTES (Aceita partes do nome) ---
    condicoes = [
        mp_col.str.contains("Sucata Bronze", case=False),
        mp_col.str.contains("Sucata Latao", case=False) | mp_col.str.contains("Sucata Latão", case=False),
        mp_col.str.contains("Liga Forja", case=False),
        mp_col.str.contains("Liga CLA", case=False),
        mp_col.str.contains("baixo chumbo", case=False),
        mp_col.str.contains("Liga fio máq", case=False) | mp_col.str.contains("Liga cartucho", case=False),
        # AQUI: Aceita "Cobre", "LME - Cobre Prata", "Corpo hidrometro"
        mp_col.str.contains("Cobre", case=False) | mp_col.str.contains("Corpo hidrometro", case=False),
        mp_col.str.contains("Níquel", case=False) | mp_col.str.contains("Niquel", case=False),
        mp_col.str.contains("Paládio", case=False) | mp_col.str.contains("Paladio", case=False),
        mp_col.str.contains("Zinco", case=False)
    ]

    # --- 4. FÓRMULAS ---
    resultados = [
        cobre * dolar * 0.75 / 1000,                                                    # Sucata Bronze
        cobre * dolar * 0.80 / 1000,                                                    # Sucata Latão
        (((cobre * 0.59) + (zinco * 0.39) + (chumbo * 0.02)) * dolar) * 1.18 / 1000,    # Forja
        (((cobre * 0.61) + (zinco * 0.36) + (chumbo * 0.03)) * dolar) * 1.18 / 1000,    # CLA
        (((cobre * 0.62) + (zinco * 0.36) + (chumbo * 0.02)) * dolar) * 1.18 / 1000,    # Baixo Chumbo
        (((cobre * 0.63) + (zinco * 0.37)) * dolar) * 1.18 / 1000,                      # Fio Maq/Cartucho
        (cobre * dolar) / 1000,                                                         # Cobre Puro
        (niquel * dolar) / 1000,                                                        # Níquel
        (paladio * dolar * 5.1) / 31.1035,                                              # Paládio
        (zinco + premio_metal) * dolar / 1000                                           # Zinco
    ]

    return np.select(condicoes, resultados, default=0.0)

def calcular_ref_mercado_vetorizado(df: pd.DataFrame, ind_atual: pd.Series, ind_anterior: pd.Series, inputs_fixos: pd.DataFrame) -> pd.DataFrame:
    try:
        # 1. Parâmetros Fixos
        pct_frete_aquisicao = inputs_fixos['frete_aquisicao_perc'].iloc[0]
        pct_perda_fusao = inputs_fixos['perda_fusao_perc'].iloc[0]
        premio_metal = inputs_fixos['premio_metal'].iloc[0]
        acrescimo_mo_fixo = inputs_fixos['mo'].iloc[0] 

        tbf_estimada = ind_atual.get('TBF Estimada', 0.0)
        
        # 2. Preparação
        df['preco_anterior'] = df['preco_anterior'].fillna(0)
        df['numero_dias'] = df['numero_dias'].fillna(30)
        df['mercado_perc'] = df['mercado_perc'].fillna(1.0)
        
        condicao_tem_mp = df['principaismp'].notna() & (df['principaismp'] != "")

        # ---------------------------------------------------------
        # LÓGICA 1: COMMODITIES (HÍBRIDA)
        # ---------------------------------------------------------
        mp_atual = calcular_mp_vetorizado(df, ind_atual, premio_metal)
        mp_anterior = calcular_mp_vetorizado(df, ind_anterior, premio_metal) 
        
        df['mo_base_tm'] = pd.to_numeric(df['mo_base_tm'], errors='coerce').fillna(0.0)
        mdo_final = df['mo_base_tm'] * (1 + acrescimo_mo_fixo)
        
        # Custos Baseados no Histórico (MP Anterior)
        perda_fusao_valor = mp_anterior * pct_perda_fusao
        
        tbf_decimal = 0.0
        try:
             tbf_decimal = float(tbf_estimada) / 100 if pd.notna(tbf_estimada) else 0.0
        except:
             tbf_decimal = 0.0

        fator_tempo = df['numero_dias'] / 30.0
        taxa_composta = (1 + tbf_decimal) ** fator_tempo - 1
        taxa_financeira_valor = (mp_anterior + perda_fusao_valor + mdo_final) * taxa_composta
        
        base_para_frete = mp_anterior + mdo_final + perda_fusao_valor + taxa_financeira_valor
        frete_calculado = base_para_frete * pct_frete_aquisicao 
        
        lista_sem_frete = [
            '107300', '270900', '330000', '2833000', '3267700', 
            '107600', '2362100', '344600', '2457500', '102300'
        ]
        mask_excecao_frete = df['codigo'].astype(str).str.contains('|'.join(lista_sem_frete))
        frete = np.where(mask_excecao_frete, 0.0, frete_calculado)
        
        # Soma Final com MP ATUAL
        soma_bruta = mp_anterior + frete + taxa_financeira_valor + mdo_final + perda_fusao_valor
        ref_merc_com_mp = soma_bruta * df['mercado_perc']

        # ---------------------------------------------------------
        # LÓGICA 2: REAJUSTE SIMPLES
        # ---------------------------------------------------------
        variacao_map = {}
        for idx_ind, val in ind_atual.items():
            try:
                if pd.isna(val) or str(val).strip() == '': continue
                valor_base = float(val)
            except (ValueError, TypeError):
                continue 

            chave_limpa = str(idx_ind).replace('Variação ', '').strip()
            
            if chave_limpa.upper() == 'IGP-M':
                valor_final = valor_base / 100.0
            else:
                valor_final = valor_base
            
            variacao_map[chave_limpa] = valor_final
            variacao_map[str(idx_ind).strip()] = valor_final
        
        variacao_aplicada = df['indexador'].map(variacao_map).fillna(0)
        ref_merc_sem_mp = df['preco_anterior'] * (1 + variacao_aplicada)

        # ---------------------------------------------------------
        # CONSOLIDAÇÃO
        # ---------------------------------------------------------
        df['ref_merc'] = np.where(condicao_tem_mp, ref_merc_com_mp, ref_merc_sem_mp)

        # =========================================================
        # 🕵️‍♂️ DEBUG ITEM: 10001073000 (LING LAT COQ TIPO 1)
        # =========================================================
        item_debug = '10001073000'
        if item_debug in df['codigo'].values:
            idx = df[df['codigo'] == item_debug].index[0]
            
            with st.expander(f"⚙️ DEBUG COMMODITY: Item {item_debug}", expanded=True):
                st.markdown("### 1. Dados de Entrada")
                mp_nome = df['principaismp'][idx]
                st.write(f"**MP Principal (String):** `{mp_nome}`")
                
                c1, c2, c3 = st.columns(3)
                dolar = float(ind_anterior.get('Dólar', 0))
                cobre = float(ind_anterior.get('Cobre', 0))
                zinco = float(ind_anterior.get('Zinco', 0))
                
                c1.metric("Dólar", f"{dolar:.4f}")
                c2.metric("Cobre (LME)", f"{cobre:.2f}")
                c3.metric("Zinco (LME)", f"{zinco:.2f}")
                
                st.markdown("### 2. Validação da Fórmula LME")
                val_mp_anterior = mp_anterior[idx]
                
                # Simulação manual para conferir se bate
                simulacao = 0.0
                regra_usada = "NENHUMA (Caiu no default 0.0)"
                
                mp_str = str(mp_nome).lower()
                if "sucata latao" in mp_str or "sucata latão" in mp_str:
                    regra_usada = "Sucata Latão (Cu * $ * 0.80)"
                    simulacao = cobre * dolar * 0.80 / 1000
                elif "cobre" in mp_str:
                    regra_usada = "Cobre Puro ($ * Cu)"
                    simulacao = cobre * dolar / 1000
                elif "zinco" in mp_str:
                    regra_usada = "Zinco ($ * Zn)"
                    simulacao = (zinco + premio_metal) * dolar / 1000
                
                st.write(f"**Regra Detectada Manualmente:** {regra_usada}")
                st.write(f"**Valor MP Calculado pelo Sistema:** R$ {val_mp_anterior:.4f}")
                
                if val_mp_anterior == 0:
                    st.error("🚨 PERIGO: O sistema calculou R$ 0,00 para a MP! Verifique se o nome 'LME - Latão' está cadastrado no código.")
                
                st.markdown("### 3. Composição do Custo")
                cc1, cc2, cc3, cc4 = st.columns(4)
                cc1.metric("MP Base", f"{val_mp_anterior:.4f}")
                cc2.metric("M.O.", f"{mdo_final[idx]:.4f}")
                cc3.metric("Frete", f"{frete[idx]:.4f}")
                cc4.metric("Financeiro", f"{taxa_financeira_valor[idx]:.4f}")
                
                st.metric("REF. MERCADO FINAL", f"R$ {df['ref_merc'][idx]:.4f}")

        return df

    except Exception as e:
        st.error(f"Erro no cálculo de Ref Mercado: {e}")
        raise e
# --- FUNÇÃO MODIFICADA (Ordem do pipeline corrigida) ---
# @st.cache_data
# @st.cache_data
def processar_itens_refatorado(df_original, df_indicadores, inputs_fixos, referencia, inputs_itens, compras_itens, mes_input, ano_input, df_conversao, df_mo_tm): 
    
    print("\n--- INICIANDO processar_itens_refatorado (COM UF) ---")

    # 1. Filtros e Normalização Iniciais
    df_filtrado = excluir_sucata_e_beneficiamento(df_original)
    prefixos_itens = ('10', '11')
    df_itens_filtrados = df_filtrado[df_filtrado['Material'].str.startswith(prefixos_itens)].copy()
    df_normalizado = normalizar_quantidades(df_itens_filtrados, df_conversao)
    
    # AQUI JÁ VEM COM A UF
    df_processado = preparar_df_base(df_normalizado)

    if df_processado.empty:
        st.warning("Nenhum item com prefixo '10' ou '11' encontrado.")
        return pd.DataFrame()

    # 2. Preparação dos Dados de Apoio
    ind_atual, ind_anterior, _ = obter_indicadores(df_indicadores)
    
    inputs_itens['codigo'] = normalizar_codigo(inputs_itens['codigo'])
    compras_itens['codigo'] = normalizar_codigo(compras_itens['Código']) 
    referencia = referencia.rename(columns={'material': 'codigo', 'unamed8': 'principaismp'})
    referencia['codigo'] = normalizar_codigo(referencia['codigo'])

    # --- FUNÇÃO DE LIMPEZA DE PERCENTUAL ---
    def limpar_percentual_texto(valor):
        if pd.isna(valor) or str(valor).strip() == "": return 1.0
        v = str(valor).replace('%', '').replace('R$', '').strip().replace(',', '.')
        try:
            num = float(v)
            return num / 100 if abs(num) > 2.0 else num
        except:
            return 1.0

    # --- SELEÇÃO DE INPUTS ---
    inputs_selecionados = inputs_itens[['codigo', 'numero_dias', 'mercado_perc']].copy()
    inputs_selecionados['mercado_perc'] = inputs_selecionados['mercado_perc'].apply(limpar_percentual_texto)
    inputs_selecionados = inputs_selecionados.drop_duplicates(subset=['codigo'])
    
    # Debug Toast
    item_alvo = '10001024000'
    if item_alvo in inputs_selecionados['codigo'].values:
        val = inputs_selecionados[inputs_selecionados['codigo'] == item_alvo]['mercado_perc'].iloc[0]
        st.toast(f"🔎 DEBUG PERCENTUAL: Item {item_alvo} | Mercado Perc lido: {val:.4f}", icon="✅")

    compras_dedup = compras_itens[['codigo', 'preco_anterior']].drop_duplicates(subset=['codigo'])
    referencia_dedup = referencia[['codigo', 'indexador', 'principaismp']].drop_duplicates(subset=['codigo'])

    # 3. Merges 
    df_processado = (
        df_processado
            .merge(inputs_selecionados, on="codigo", how="left")
            .merge(compras_dedup, on="codigo", how="left")
            .merge(referencia_dedup, on="codigo", how="left")
            .merge(df_mo_tm, on="codigo", how="left") 
    )

    # 4. Cálculo da Ref Mercado
    df_processado = calcular_ref_mercado_vetorizado(df_processado, ind_atual, ind_anterior, inputs_fixos)

    # 5. Cálculos Finais de Saving
    cols_calc = ['ref_merc', 'quantidade', 'valor_liquido']
    df_processado[cols_calc] = df_processado[cols_calc].apply(pd.to_numeric, errors='coerce')
    
    condicao_saving = (df_processado['ref_merc'] > 0) & df_processado['ref_merc'].notna()
    
    df_processado['saving'] = np.where(condicao_saving, (df_processado['ref_merc'] * df_processado['quantidade']) - df_processado['valor_liquido'], 0)
    
    denominador_saving_perc = df_processado['valor_liquido'].replace(0, np.nan)
    df_processado['saving_perc'] = (df_processado['saving'] / denominador_saving_perc) * 100
    
    # Arredondamentos e Limpezas
    df_processado['saving'] = df_processado['saving'].round(2)
    df_processado['saving_perc'] = df_processado['saving_perc'].round(2)

    condicao_sem_calculo = (df_processado['preco_anterior'].fillna(0) <= 0) | (df_processado['ref_merc'].fillna(0) <= 0)
    df_processado.loc[condicao_sem_calculo, 'saving'] = np.nan
    df_processado.loc[condicao_sem_calculo, 'saving_perc'] = np.nan

    # 6. Finalização
    df_processado = adicionar_data(df_processado, df_original)
    df_processado = df_processado.rename(columns={'Data': 'data', 'valor_liquido': 'valor_liquido_total'})

    # --- ADICIONADO 'uf' NA LISTA FINAL ---
    final_cols = ['data', 'uf','tipo','fornecedor', 'codigo', 'descricao_item', 'centro', 'indexador', 'quantidade', 'valor_liquido_total', 
                  'preco_sem_imposto', 'preco_anterior', 'ref_merc', 'saving', 'saving_perc']
    
    for col in final_cols:
        if col not in df_processado.columns: df_processado[col] = np.nan

    cols_to_round = df_processado[final_cols].select_dtypes(include=np.number).columns.tolist()
    df_processado[cols_to_round] = df_processado[cols_to_round].round(2)

    return df_processado[final_cols]

def calcular_saving_loucas_vetorizado(df: pd.DataFrame, df_indicadores: pd.DataFrame) -> pd.DataFrame:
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
        
        df['saving'] = (df['ref_merc'] - df['preco_sem_imposto']) * df['quantidade']
        df['saving_perc'] = np.where(df['valor_liquido_total'] != 0, (df['saving'] / df['valor_liquido_total']) * 100, 0.0)

        df.loc[df['quantidade'] <= 0, ['ref_merc', 'saving', 'saving_perc']] = 0.0

        df['saving'] = df['saving'].round(2)
        df['saving_perc'] = df['saving_perc'].round(2)
        
        condicao_sem_preco_anterior = df['preco_anterior'] <= 0
        df.loc[(condicao_sem_preco_anterior) & (df['quantidade'] > 0), 'saving'] = np.nan
        df.loc[(condicao_sem_preco_anterior) & (df['quantidade'] > 0), 'saving_perc'] = np.nan

        return df
        
    except ValueError as e:
        # Re-levanta o erro para o Streamlit mostrar
        raise e


# --- FUNÇÃO MODIFICADA (Ordem do pipeline corrigida) ---
@st.cache_data
def processar_loucas_refatorado(df_original: pd.DataFrame, dados_ref_loucas: pd.DataFrame, df_indicadores: pd.DataFrame, df_conversao: pd.DataFrame) -> pd.DataFrame: # NOVO PARÂMETRO
    
    # --- INÍCIO DO PIPELINE CORRIGIDO ---
    # 1. Excluir Sucata e Beneficiamento (Agora normaliza o Material primeiro)
    df_filtrado = excluir_sucata_e_beneficiamento(df_original)

    # 2. FILTRAR POR PREFIXO (ANTES de normalizar)
    prefixos_loucas = ('12',)
    # A coluna 'Material' já está normalizada pela função anterior
    condicao_loucas = df_filtrado['Material'].str.startswith(prefixos_loucas)
    df_loucas_filtradas = df_filtrado[condicao_loucas].copy()

    # 3. Normalizar Quantidades (APENAS das louças filtradas)
    df_normalizado = normalizar_quantidades(df_loucas_filtradas, df_conversao)
    
    # 4. Preparar/Agrupar Base (agora SÓ agrupa)
    df_processado = preparar_df_base(df_normalizado) # Não precisa mais de prefixos_material
    # --- FIM DO PIPELINE CORRIGIDO ---

    if df_processado.empty:
        st.warning("Nenhum item com prefixo '12' (Louças) encontrado para o período (após filtros).")
        return pd.DataFrame()

    df_processado['codigo_comparacao'] = df_processado['codigo'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-11:]
    dados_ref_loucas['codigo_comparacao'] = dados_ref_loucas['Código'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-11:]

    df_processado = pd.merge(df_processado, dados_ref_loucas[['codigo_comparacao', 'preco_anterior']], on='codigo_comparacao', how='left')

    df_processado['preco_anterior'] = df_processado['preco_anterior'].fillna(0)

    df_processado = df_processado.rename(columns={'valor_liquido': 'valor_liquido_total'})

    # --- ALTERAÇÃO: Passa o df_indicadores COMPLETO ---
    df_processado = calcular_saving_loucas_vetorizado(df_processado, df_indicadores)
    # --- FIM DA ALTERAÇÃO ---

    df_processado = adicionar_data(df_processado, df_original)

    df_processado = df_processado.rename(columns={'Data': 'data'}) # 'Centro' já está correto

    final_cols = ['data', 'uf', 'tipo', 'fornecedor', 'codigo', 'descricao_item', 'centro', 'quantidade', 'valor_liquido_total',
                  'preco_sem_imposto', 'preco_anterior', 'ref_merc', 'saving', 'saving_perc']

    for col in final_cols:
        if col not in df_processado.columns: df_processado[col] = np.nan # Alterado para np.nan

    # Arredonda apenas colunas numéricas para evitar erros
    cols_to_round = df_processado[final_cols].select_dtypes(include=np.number).columns.tolist()
    df_processado[cols_to_round] = df_processado[cols_to_round].round(2)

    return df_processado[final_cols]
# --- FIM DA MODIFICAÇÃO ---

# --- Adicione no final de processamento_de_dados.py ---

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
    """
    Cria a aba simplificada: Soma tudo por código e descrição, 
    ignorando Centro, UF e Fornecedor.
    """
    if df_consolidado.empty:
        return df_consolidado

    # Agrupamento radical: só código, descrição e tipo (Item ou Louça)
    df_resumo = df_consolidado.groupby(['codigo', 'descricao_item', 'tipo'], as_index=False).agg({
        'quantidade': 'sum',
        'valor_liquido_total': 'sum',
        'saving': 'sum'
    })

    # Recalcula o Saving % da linha somada para não vir errado
    df_resumo['saving_perc'] = np.where(
        df_resumo['valor_liquido_total'] != 0,
        (df_resumo['saving'] / df_resumo['valor_liquido_total']) * 100,
        0
    )
    
    return df_resumo.round(2)