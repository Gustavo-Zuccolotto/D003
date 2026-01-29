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
        # Se numero_dias ainda for NaN aqui, vira 30. Mas a função anterior já deveria ter preenchido.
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
        # 🕵️‍♂️ DEBUG ITEM ALVO: 10001013000 (INVESTIGAÇÃO PRAZO)
        # =========================================================
        item_alvo = '10001013000'
        
        if item_alvo in df['codigo'].values:
            idx = df[df['codigo'] == item_alvo].index[0]
            
            with st.expander(f"🕵️‍♂️ DEBUG ESPECIAL: Item {item_alvo} (Prazo & Fornecedor)", expanded=True):
                st.info("Valores finais considerados no momento do cálculo:")
                
                c1, c2, c3 = st.columns(3)
                
                # 1. FORNECEDOR
                fornecedor_atual = df['fornecedor'].iloc[idx]
                c1.metric("Fornecedor", str(fornecedor_atual))
                
                # 2. PRAZO (DIAS)
                dias_atual = df['numero_dias'].iloc[idx]
                c2.metric("Prazo (Dias)", f"{dias_atual}")
                
                # 3. FINANCEIRO CALCULADO
                fin_calc = taxa_financeira_valor[idx]
                c3.metric("Custo Financeiro (R$)", f"{fin_calc:.4f}")

                st.write("---")
                if dias_atual == 30.0:
                    st.error("⚠️ ALERTA: Dias = 30. O sistema provavelmente NÃO encontrou o fornecedor na tabela de prazos e usou o padrão.")
                else:
                    st.success(f"✅ SUCESSO: Dias = {dias_atual}. O sistema encontrou um prazo específico (Diferente de 30).")
                
                st.write("**Dados Brutos da Linha:**")
                st.dataframe(df.iloc[[idx]][['codigo', 'fornecedor', 'numero_dias', 'mo_base_tm', 'principaismp']])
        # =========================================================

        return df

    except Exception as e:
        st.error(f"Erro no cálculo de Ref Mercado: {e}")
        raise e
# --- FUNÇÃO MODIFICADA (Ordem do pipeline corrigida) ---
# @st.cache_data
# @st.cache_data
# --- FUNÇÃO ATUALIZADA COM LÓGICA DE PRAZO DE FORNECEDOR (SEM REMOVER NADA) ---
def processar_itens_refatorado(df_original, df_indicadores, inputs_fixos, referencia, inputs_itens, compras_itens, mes_input, ano_input, df_conversao, df_mo_tm, df_prazos): 
    
    # 1. Filtros e Normalização Iniciais
    df_filtrado = excluir_sucata_e_beneficiamento(df_original)
    prefixos_itens = ('10', '11', '30')
    df_itens_filtrados = df_filtrado[df_filtrado['Material'].str.startswith(prefixos_itens)].copy()
    df_normalizado = normalizar_quantidades(df_itens_filtrados, df_conversao)
    
    # Prepara base
    df_processado = preparar_df_base(df_normalizado)

    if df_processado.empty:
        return pd.DataFrame()

    # 2. Preparação dos Indicadores (LÓGICA CORRIGIDA: M-1 para Commodity, Atual para Indexador)
    
    # A linha ATUAL contém as variações YTD calculadas.
    if 'Tipo_Linha' in df_indicadores.columns:
        ind_atual = df_indicadores[df_indicadores['Tipo_Linha'] == 'ATUAL'].iloc[0] if not df_indicadores[df_indicadores['Tipo_Linha'] == 'ATUAL'].empty else df_indicadores.iloc[0]
        
        # A linha ANTERIOR_IMEDIATO (ou M-1) contém os preços absolutos para reconstrução de custo.
        ind_anterior_imediato = df_indicadores[df_indicadores['Tipo_Linha'] == 'ANTERIOR_IMEDIATO'].iloc[0] if not df_indicadores[df_indicadores['Tipo_Linha'] == 'ANTERIOR_IMEDIATO'].empty else None
    else:
        # Fallback para compatibilidade antiga
        ind_atual, ind_anterior_imediato, _ = obter_indicadores(df_indicadores)

    # Se não achou M-1 pela tag (fallback robusto), tenta lógica de data
    if ind_anterior_imediato is None:
        meses_ordem = list(MESES_MAP.keys())
        idx_atual = meses_ordem.index(mes_input)
        if idx_atual == 0:
            m_busca, a_busca = "Dezembro", ano_input - 1
        else:
            m_busca, a_busca = meses_ordem[idx_atual - 1], ano_input
        
        m_busca_abrev = MESES_MAP.get(m_busca, m_busca).lower()
        
        mask_m1 = (df_indicadores['Ano'] == a_busca) & (
            (df_indicadores['Mês'] == m_busca) | (df_indicadores['Mês'].str.lower() == m_busca_abrev)
        )
        if mask_m1.any():
            ind_anterior_imediato = df_indicadores[mask_m1].iloc[0]
        else:
            # Se não achar M-1, usa Base YTD (Dezembro) como último recurso para não quebrar
            print(f"[AVISO] Mês anterior ({m_busca}/{a_busca}) não encontrado nos indicadores. Usando Base YTD.")
            ind_anterior_imediato, _, _ = obter_indicadores(df_indicadores)

    # 3. Preparação dos Dados de Apoio
    inputs_itens['codigo'] = normalizar_codigo(inputs_itens['codigo'])
    compras_itens['codigo'] = normalizar_codigo(compras_itens['Código']) 
    referencia = referencia.rename(columns={'material': 'codigo', 'unamed8': 'principaismp'})
    referencia['codigo'] = normalizar_codigo(referencia['codigo'])

    def limpar_percentual_texto(valor):
        if pd.isna(valor) or str(valor).strip() == "": return 1.0
        v = str(valor).replace('%', '').replace('R$', '').strip().replace(',', '.')
        try:
            num = float(v)
            return num / 100 if abs(num) > 2.0 else num
        except: return 1.0

    inputs_selecionados = inputs_itens[['codigo', 'numero_dias', 'mercado_perc']].copy()
    inputs_selecionados['mercado_perc'] = inputs_selecionados['mercado_perc'].apply(limpar_percentual_texto)
    inputs_selecionados = inputs_selecionados.drop_duplicates(subset=['codigo'])
    
    compras_dedup = compras_itens[['codigo', 'preco_anterior']].drop_duplicates(subset=['codigo'])
    referencia_dedup = referencia[['codigo', 'indexador', 'principaismp']].drop_duplicates(subset=['codigo'])

    # 4. Merges
    df_processado = (
        df_processado
            .merge(inputs_selecionados, on="codigo", how="left")
            .merge(compras_dedup, on="codigo", how="left")
            .merge(referencia_dedup, on="codigo", how="left")
            .merge(df_mo_tm, on="codigo", how="left") 
    )

    # LÓGICA DE PRAZO DE FORNECEDOR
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

    # Limpeza final das colunas auxiliares
    df_processado.drop(columns=['chave_match', 'prazo_ref', 'fornecedor_ref'], inplace=True, errors='ignore')

    # 5. Cálculo Ref Mercado
    # IMPORTANTE: Aqui passamos ind_anterior_imediato (M-1) para commodities!
    # A função calcular_ref_mercado_vetorizado usa o segundo parâmetro (ind_atual) para indexadores
    # e o terceiro parâmetro (ind_anterior) para commodities.
    df_processado = calcular_ref_mercado_vetorizado(df_processado, ind_atual, ind_anterior_imediato, inputs_fixos)

    # 6. Indexador LME - PRATA
    var_prata = float(ind_atual.get('Variação LME - Prata', 0.0) or 0.0)
    mask_prata = df_processado['indexador'].astype(str).str.upper().isin(['LME - PRATA', 'LME - PRATA', 'PRATA', 'SILVER'])
    
    if mask_prata.any():
        print(f"[INFO] Aplicando indexador PRATA para {mask_prata.sum()} itens. Variação: {var_prata:.2%}")
        df_processado.loc[mask_prata, 'ref_merc'] = df_processado.loc[mask_prata, 'preco_anterior'] * (1 + var_prata)

    # 7. Cálculos Finais Saving
    cols_calc = ['ref_merc', 'quantidade', 'valor_liquido']
    df_processado[cols_calc] = df_processado[cols_calc].apply(pd.to_numeric, errors='coerce')
    
    condicao_saving = (df_processado['ref_merc'] > 0) & df_processado['ref_merc'].notna()
    df_processado['saving'] = np.where(condicao_saving, (df_processado['ref_merc'] * df_processado['quantidade']) - df_processado['valor_liquido'], 0)
    
    denominador = df_processado['valor_liquido'].replace(0, np.nan)
    df_processado['saving_perc'] = (df_processado['saving'] / denominador)
    
    df_processado['saving'] = df_processado['saving'].round(2)
    df_processado['saving_perc'] = df_processado['saving_perc'].round(2)

    no_calc = (df_processado['preco_anterior'].fillna(0) <= 0) | (df_processado['ref_merc'].fillna(0) <= 0)
    df_processado.loc[no_calc, ['saving', 'saving_perc']] = np.nan

    # 8. Finalização
    df_processado = adicionar_data(df_processado, df_original)
    df_processado = df_processado.rename(columns={'Data': 'data', 'valor_liquido': 'valor_liquido_total'})

    final_cols = [
        'data', 'uf', 'tipo', 'fornecedor', 'codigo', 'descricao_item', 'centro', 
        'indexador', 'principaismp', 
        'mo_base_tm', 'mercado_perc', 'numero_dias', 
        'quantidade', 'valor_liquido_total', 
        'preco_sem_imposto', 'preco_anterior', 'ref_merc', 'saving', 'saving_perc'
    ]
    
    for col in final_cols:
        if col not in df_processado.columns: df_processado[col] = np.nan

    cols_round = df_processado[final_cols].select_dtypes(include=np.number).columns.tolist()
    df_processado[cols_round] = df_processado[cols_round].round(2)

    return df_processado[final_cols]


# --- FUNÇÃO MODIFICADA (Ordem do pipeline corrigida) ---
# @st.cache_data
def processar_loucas_refatorado(df_original: pd.DataFrame, dados_ref_loucas: pd.DataFrame, df_indicadores: pd.DataFrame, df_conversao: pd.DataFrame) -> pd.DataFrame:
    
    # --- INÍCIO DO PIPELINE (mantido exatamente igual ao seu) ---
    df_filtrado = excluir_sucata_e_beneficiamento(df_original)

    prefixos_loucas = ('12',)
    condicao_loucas = df_filtrado['Material'].str.startswith(prefixos_loucas)
    df_loucas_filtradas = df_filtrado[condicao_loucas].copy()

    df_normalizado = normalizar_quantidades(df_loucas_filtradas, df_conversao)
    
    df_processado = preparar_df_base(df_normalizado)

    if df_processado.empty:
        st.warning("Nenhum item com prefixo '12' (Louças) encontrado para o período (após filtros).")
        return pd.DataFrame()

    df_processado['codigo_comparacao'] = df_processado['codigo'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-11:]
    dados_ref_loucas['codigo_comparacao'] = dados_ref_loucas['Código'].astype(str).str.replace(r'\D+', '', regex=True).str.lstrip('0').str[-11:]

    df_processado = pd.merge(df_processado, dados_ref_loucas[['codigo_comparacao', 'preco_anterior']], on='codigo_comparacao', how='left')

    df_processado['preco_anterior'] = df_processado['preco_anterior'].fillna(0)

    df_processado = df_processado.rename(columns={'valor_liquido': 'valor_liquido_total'})

    # ────────────────────────────────────────────────
    #   CHAMADA CORRIGIDA: cálculo protegido das louças
    # ────────────────────────────────────────────────
    df_processado = calcular_saving_loucas_vetorizado(df_processado, df_indicadores)
    # ────────────────────────────────────────────────

    df_processado = adicionar_data(df_processado, df_original)

    df_processado = df_processado.rename(columns={'Data': 'data'})

    final_cols = ['data', 'uf', 'tipo', 'fornecedor', 'codigo', 'descricao_item', 'centro', 'quantidade', 'valor_liquido_total',
                  'preco_sem_imposto', 'preco_anterior', 'ref_merc', 'saving', 'saving_perc']

    for col in final_cols:
        if col not in df_processado.columns:
            df_processado[col] = np.nan

    cols_to_round = df_processado[final_cols].select_dtypes(include=np.number).columns.tolist()
    df_processado[cols_to_round] = df_processado[cols_to_round].round(2)

    return df_processado[final_cols]

def calcular_saving_loucas_vetorizado(df: pd.DataFrame, df_indicadores: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula ref_merc e saving para louças usando dados YTD da linha ATUAL.
    """
    if df.empty:
        return df

    # --- CORREÇÃO: Busca segura da linha ATUAL (onde estão os dados YTD) ---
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

    # print(f"[DEBUG LOUÇAS] IPC China (raw) = {ipc_raw}") # Descomente se quiser ver no terminal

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
    """
    CONSOLIDAÇÃO TOTAL POR ITEM:
    Soma todo o histórico (Jan, Fev... Jul) em uma única linha por código.
    Remove a coluna DATA para unificar.
    """
    if df_consolidado.empty:
        return df_consolidado

    # 1. Definição das chaves de Agrupamento (SEM DATA, SEM UF, SEM FORNECEDOR)
    # Isso garante que o mesmo item, comprado em meses diferentes ou de fornecedores diferentes, vire uma linha só.
    group_cols = ['codigo', 'descricao_item', 'tipo']

    # 2. Dicionário de Agregação
    # O que for número a gente SOMA. O que for texto fixo do item a gente pega o PRIMEIRO.
    agg_dict = {
        'quantidade': 'sum',
        'valor_liquido_total': 'sum',
        'saving': 'sum',
        # Mantém informações descritivas do item (pega a primeira ocorrência)
        'indexador': 'first',
        'principaismp': 'first', 
        'categoria': 'first', # Se tiver enriquecido
        'comprador': 'first'  # Se tiver enriquecido
    }

    # Remove chaves do agg_dict que não existam no dataframe para não dar erro
    agg_dict_final = {k: v for k, v in agg_dict.items() if k in df_consolidado.columns}

    # 3. Executa o Groupby
    df_resumo = df_consolidado.groupby(group_cols, as_index=False).agg(agg_dict_final)

    # 4. Recalcula o Saving % (Soma do Saving / Soma do Valor Líquido)
    # Isso é crucial: a média das porcentagens estaria errada matemática. Tem que ser sobre o total.
    df_resumo['saving_perc'] = np.where(
        df_resumo['valor_liquido_total'] != 0,
        (df_resumo['saving'] / df_resumo['valor_liquido_total']) * 100,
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


import streamlit as st
import pandas as pd
import numpy as np

# Em Funções/processamento_de_dados.py

def exibir_ultra_debug(df_resultado: pd.DataFrame, df_indicadores: pd.DataFrame, inputs_fixos: pd.DataFrame):
    """
    PAINEL DE AUDITORIA: VERSÃO CORRIGIDA (M-1 para Commodities, YTD para Indexadores)
    """
    st.markdown("---")
    st.header("🕵️‍♂️ ULTRA DEBUG: Auditoria de Fórmulas")

    if df_resultado.empty:
        st.warning("Sem dados para auditar.")
        return

    # --- 1. DADOS DE REFERÊNCIA (RECUPERAR 3 MOMENTOS) ---
    try:
        if df_indicadores.empty:
            st.error("Tabela de indicadores vazia.")
            return

        # A) MÊS ATUAL (Para Variações YTD)
        if 'Tipo_Linha' in df_indicadores.columns:
             ind_atual = df_indicadores[df_indicadores['Tipo_Linha'] == 'ATUAL'].iloc[0] if not df_indicadores[df_indicadores['Tipo_Linha'] == 'ATUAL'].empty else df_indicadores.iloc[0]
        else:
             ind_atual = df_indicadores.iloc[0]
        
        # B) MÊS ANTERIOR (M-1) (Para Commodities)
        ind_anterior_imediato = None
        if 'Tipo_Linha' in df_indicadores.columns:
            linha_m1 = df_indicadores[df_indicadores['Tipo_Linha'] == 'ANTERIOR_IMEDIATO']
            if not linha_m1.empty:
                ind_anterior_imediato = linha_m1.iloc[0]
        
        if ind_anterior_imediato is None:
             # Tenta achar pela data se a tag não existir
             mes_atual_nome = ind_atual['Mês']
             ano_atual = ind_atual['Ano']
             
             meses_ordem = list(MESES_MAP.keys())
             # Acha nome oficial
             mes_key = next((k for k, v in MESES_MAP.items() if v == str(mes_atual_nome).lower() or k == mes_atual_nome), None)
             
             if mes_key:
                 idx = meses_ordem.index(mes_key)
                 if idx == 0: m_busca, a_busca = "Dezembro", ano_atual - 1
                 else: m_busca, a_busca = meses_ordem[idx-1], ano_atual
                 
                 m_busca_abrev = MESES_MAP.get(m_busca).lower()
                 mask = (df_indicadores['Ano'] == a_busca) & ((df_indicadores['Mês'] == m_busca) | (df_indicadores['Mês'].str.lower() == m_busca_abrev))
                 if mask.any(): ind_anterior_imediato = df_indicadores[mask].iloc[0]
        
        # Se mesmo assim não achar, usa Dezembro como fallback (para não quebrar o debug)
        if ind_anterior_imediato is None:
             ind_anterior_imediato = ind_atual
             st.warning("⚠️ Debug: Não foi possível isolar o Mês-1. Os cálculos de commodity mostrados aqui podem usar dados atuais.")

        # C) BASE YTD (Dezembro) - Apenas informativo no Debug, pois a variação já vem pronta no ind_atual
        ind_base_ytd = None
        # Lógica simplificada de busca
        ano_base = ind_atual.get('Ano Ref. Anterior', ind_atual['Ano'] - 1)
        mask_base = (df_indicadores['Ano'] == ano_base) & (df_indicadores['Mês'].str.lower().str.contains('dez'))
        if mask_base.any():
            ind_base_ytd = df_indicadores[mask_base].iloc[0]
        else:
            ind_base_ytd = ind_atual # Fallback

        # Inputs fixos
        tbf_taxa = float(ind_atual.get('TBF Estimada', 0.0) or 0.0) / 100
        mo_perc = float(inputs_fixos['mo'].iloc[0])
        perda_perc = float(inputs_fixos['perda_fusao_perc'].iloc[0])
        frete_perc = float(inputs_fixos['frete_aquisicao_perc'].iloc[0])
        premio_metal = float(inputs_fixos['premio_metal'].iloc[0])
        
    except Exception as e:
        st.error(f"Erro crítico ao ler indicadores/inputs no Debug: {e}")
        return

    # --- 2. PREPARAÇÃO DO DATAFRAME ---
    df_work = df_resultado.copy()
    for col in ['principaismp', 'indexador', 'tipo', 'codigo', 'descricao_item']:
        if col not in df_work.columns: df_work[col] = ''
        df_work[col] = df_work[col].astype(str).replace('nan', '')
    
    def safe_float(val):
        try:
            if pd.isna(val) or str(val).strip() == '': return 0.0
            s = str(val).replace('R$', '').replace(' ', '').strip()
            s = s.replace('.', '').replace(',', '.') if ',' in s and '.' in s else s.replace(',', '.')
            return float(s)
        except: return 0.0

    cols_num = ['preco_anterior', 'mo_base_tm', 'mercado_perc', 'numero_dias']
    for c in cols_num:
        if c not in df_work.columns: df_work[c] = 0.0
        df_work[f"{c}_num"] = df_work[c].apply(safe_float)

    # --- 3. HELPER DE INDICADORES ---
    mapa_colunas = {
        'LME - Latão': 'Cobre', 'LME - Cobre': 'Cobre', 'LME - ZINCO': 'Zinco',
        'LME - Níquel': 'Níquel', 'LME - Chumbo': 'Chumbo', 'Dólar': 'Dólar', 'Euro': 'Euro', 'IGP-M': 'IGP-M'
    }

    def get_ind(row_ind, nome):
        nome = str(nome)
        real = mapa_colunas.get(nome, nome)
        if real in row_ind: return float(row_ind[real])
        for k in row_ind.index:
            if str(real).upper() == str(k).upper(): return float(row_ind[k])
        return 0.0

    # --- 4. FUNÇÃO DE AUDITORIA ---
    def auditar_exemplo(item, tipo_calculo):
        titulo = "Item"
        if tipo_calculo == 'commodity': titulo = item['principaismp']
        elif tipo_calculo == 'indexador': titulo = item['indexador']
        elif tipo_calculo == 'louca': titulo = "Louças"

        with st.expander(f"🧮 {titulo} | {item['codigo']} - {item['descricao_item']}", expanded=False):
            try:
                c1, c2 = st.columns([0.4, 0.6])
                
                # === LADO ESQUERDO (INPUTS) ===
                with c1:
                    st.markdown("### 📥 Dados")
                    
                    if tipo_calculo == 'commodity':
                        # MOSTRA DADOS DE M-1 (ANTERIOR IMEDIATO)
                        dol = get_ind(ind_anterior_imediato, 'Dólar')
                        cu = get_ind(ind_anterior_imediato, 'Cobre')
                        zn = get_ind(ind_anterior_imediato, 'Zinco')
                        
                        mes_ant_str = f"{ind_anterior_imediato['Mês']}/{ind_anterior_imediato['Ano']}"
                        
                        st.markdown(f"**Base Commodity (M-1): {mes_ant_str}**")
                        st.code(f"Dólar={dol:.4f}\nCu={cu:.2f}\nZn={zn:.2f}")
                        st.markdown("**Item:**")
                        st.caption(f"MO Base: {item['mo_base_tm_num']:.2f} | M. Perc: {item['mercado_perc_num']:.2f}")
                        st.caption(f"Prazo: {item['numero_dias_num']} dias")

                    else:
                        st.write(f"**Preço Ant:** {item['preco_anterior_num']:.4f}")
                        
                        if tipo_calculo == 'indexador':
                            st.write(f"**Indexador:** {item['indexador']}")
                            idx_str = str(item['indexador']).upper()
                            
                            if 'PRATA' in idx_str and 'COBRE' not in idx_str:
                                var = get_ind(ind_atual, "Variação LME - Prata")
                                st.info(f"🥈 Prata YTD: {var:.4%}")
                            else:
                                # Mostra Variação YTD que está na linha ATUAL
                                v_at = get_ind(ind_atual, item['indexador']) # Se for valor absoluto
                                # Tenta pegar a coluna de variação pronta
                                col_var = f"Variação {item['indexador']}"
                                var_val = ind_atual.get(col_var)
                                if var_val is not None:
                                     st.info(f"Variação YTD (Calc. Automático): {var_val:.4%}")
                                else:
                                     # Se não tiver calculado, mostra comparativo manual com Base YTD
                                     v_base = get_ind(ind_base_ytd, item['indexador'])
                                     st.code(f"Atual: {v_at:.4f}\nBase YTD: {v_base:.4f}")

                # === LADO DIREITO (CÁLCULOS DETALHADOS) ===
                with c2:
                    st.markdown("### 📝 Memória")
                    
                    if tipo_calculo == 'commodity':
                        # USA DADOS DE M-1
                        dol = get_ind(ind_anterior_imediato, 'Dólar')
                        cu = get_ind(ind_anterior_imediato, 'Cobre')
                        zn = get_ind(ind_anterior_imediato, 'Zinco')
                        pb = get_ind(ind_anterior_imediato, 'Chumbo')
                        ni = get_ind(ind_anterior_imediato, 'Níquel')
                        pal = get_ind(ind_anterior_imediato, 'Paládio')
                        
                        mp_nome = str(item['principaismp']).upper()
                        mp_calc = 0.0

                        st.markdown("**1. Custo Matéria Prima (MP) c/ M-1**")
                        
                        # --- FÓRMULAS DE MP ---
                        if "SUCATA LATAO" in mp_nome or "SUCATA LATÃO" in mp_nome:
                            mp_calc = (cu * dol * 0.80) / 1000
                            st.code(f"MP = ({cu} * {dol} * 0.80) / 1000 = {mp_calc:.4f}")
                        elif "SUCATA BRONZE" in mp_nome:
                            mp_calc = (cu * dol * 0.75) / 1000
                            st.code(f"MP = ({cu} * {dol} * 0.75) / 1000 = {mp_calc:.4f}")
                        elif "LIGA CLA" in mp_nome:
                            mix = (cu*0.61) + (zn*0.36) + (pb*0.03)
                            mp_calc = (mix * dol * 1.18) / 1000
                            st.code(f"MP = ({mix:.2f} * {dol} * 1.18) / 1000 = {mp_calc:.4f}")
                        elif "LIGA FORJA" in mp_nome:
                            mix = (cu*0.59) + (zn*0.39) + (pb*0.02)
                            mp_calc = (mix * dol * 1.18) / 1000
                            st.code(f"MP = ({mix:.2f} * {dol} * 1.18) / 1000 = {mp_calc:.4f}")
                        elif "BAIXO CHUMBO" in mp_nome:
                            mix = (cu*0.62) + (zn*0.36) + (pb*0.02)
                            mp_calc = (mix * dol * 1.18) / 1000
                            st.code(f"MP = ({mix:.2f} * {dol} * 1.18) / 1000 = {mp_calc:.4f}")
                        elif "FIO MÁQ" in mp_nome or "CARTUCHO" in mp_nome:
                            mix = (cu*0.63) + (zn*0.37)
                            mp_calc = (mix * dol * 1.18) / 1000
                            st.code(f"MP = ({mix:.2f} * {dol} * 1.18) / 1000 = {mp_calc:.4f}")
                        elif "ZINCO" in mp_nome:
                            mp_calc = ((zn + premio_metal) * dol) / 1000
                            st.code(f"MP = (({zn} + {premio_metal}) * {dol}) / 1000 = {mp_calc:.4f}")
                        elif "NÍQUEL" in mp_nome or "NIQUEL" in mp_nome:
                            mp_calc = (ni * dol) / 1000
                            st.code(f"MP = ({ni} * {dol}) / 1000 = {mp_calc:.4f}")
                        elif "PALÁDIO" in mp_nome or "PALADIO" in mp_nome:
                            mp_calc = (pal * dol * 5.1) / 31.1035
                            st.code(f"MP = ({pal} * {dol} * 5.1) / 31.1035 = {mp_calc:.4f}")
                        elif "COBRE" in mp_nome: 
                            mp_calc = (cu * dol) / 1000
                            st.code(f"MP = ({cu} * {dol}) / 1000 = {mp_calc:.4f}")
                        
                        st.markdown("**2. Transformação e Perdas**")
                        mo_val = item['mo_base_tm_num'] * (1 + mo_perc)
                        perda = mp_calc * perda_perc
                        st.code(f"MO = {item['mo_base_tm_num']:.2f} * (1+{mo_perc}) = {mo_val:.4f}")
                        st.code(f"Perda = {mp_calc:.4f} * {perda_perc} = {perda:.4f}")

                        st.markdown("**3. Financeiro e Frete**")
                        dias = item['numero_dias_num'] if item['numero_dias_num'] > 0 else 30
                        base_fin = mp_calc + mo_val + perda
                        fator_fin = ((1+tbf_taxa)**(dias/30)) - 1
                        fin = base_fin * fator_fin
                        
                        base_frete = base_fin + fin
                        
                        # --- CORREÇÃO: LISTA DE EXCEÇÃO DE FRETE COMPLETA NO DEBUG ---
                        lista_sem_frete = ['107300', '270900', '330000', '2833000', '3267700', '107600', '2362100', '344600', '2457500', '102300']
                        tem_frete = True
                        for exc in lista_sem_frete:
                            if exc in str(item['codigo']):
                                tem_frete = False
                                break
                        
                        frete = base_frete * frete_perc if tem_frete else 0.0

                        st.code(f"Fin = {base_fin:.2f} * {fator_fin:.6f} = {fin:.4f}")
                        if tem_frete:
                            st.code(f"Frete = {base_frete:.2f} * {frete_perc} = {frete:.4f}")
                        else:
                            st.code(f"Frete = 0.0 (Item na lista de exceção)")

                        soma = mp_calc + mo_val + perda + fin + frete
                        merc = item['mercado_perc_num']
                        if merc == 0: merc = 1.0
                        final = soma * merc
                        
                        st.success(f"REF = {soma:.4f} * {merc} = R$ {final:.4f}")
                        
                    elif tipo_calculo == 'indexador':
                        p_ant = item['preco_anterior_num']
                        idx = str(item['indexador']).upper()
                        var = 0.0
                        
                        # Pega a variação que já foi calculada no pipeline principal (YTD)
                        col_var = f"Variação {item['indexador']}"
                        var_pronta = ind_atual.get(col_var)
                        
                        if var_pronta is not None:
                            var = float(var_pronta)
                            st.code(f"Var YTD (Auto) = {var:.4%}")
                        elif 'IGP-M' in idx:
                            v_at = get_ind(ind_atual, 'IGP-M')
                            v_base = get_ind(ind_base_ytd, 'IGP-M')
                            if v_base > 0: var = (v_at / v_base) - 1
                            st.code(f"IGP-M YTD = ({v_at}/{v_base}) - 1 = {var:.4%}")
                        elif 'PRATA' in idx and 'COBRE' not in idx:
                            var = get_ind(ind_atual, "Variação LME - Prata")
                            st.code(f"Prata YTD = {var:.4%}")
                        else:
                            # Genérico YTD
                            v_at = get_ind(ind_atual, item['indexador'])
                            v_base = get_ind(ind_base_ytd, item['indexador'])
                            if v_base > 0: var = (v_at - v_base) / v_base
                            st.code(f"Var = ({v_at}-{v_base})/{v_base} = {var:.4%}")
                        
                        final = p_ant * (1 + var)
                        st.success(f"REF = {p_ant:.4f} * (1 + {var:.4f}) = R$ {final:.4f}")

                    elif tipo_calculo == 'louca':
                        p_ant = item['preco_anterior_num']
                        
                        # Busca valores na linha ATUAL (YTD)
                        ipc_raw = get_ind(ind_atual, 'IPC China')
                        vd_raw = get_ind(ind_atual, 'Variação Dólar')
                        
                        # Tratamento visual
                        ipc = ipc_raw / 100 if abs(ipc_raw) > 1 else ipc_raw
                        vd = vd_raw # Variação Dólar geralmente já vem decimal da função principal
                        if abs(vd) > 2: vd = vd / 100 # Segurança extra visual
                        
                        st.markdown("**Fatores Acumulados (YTD):**")
                        st.code(f"IPC China = {ipc:.4%} (Fator {1+ipc:.4f})")
                        st.code(f"Var Dólar = {vd:.4%} (Fator {1+vd:.4f})")
                        
                        final = p_ant * (1 + ipc) * (1 + vd)
                        
                        st.markdown("**Cálculo:**")
                        st.code(f"{p_ant:.2f} * (1+{ipc:.4f}) * (1+{vd:.4f})")
                        st.success(f"REF = R$ {final:.4f}")

            except Exception as e:
                st.error(f"Erro render: {e}")

    # --- 5. LOOP DE EXIBIÇÃO ---
    mps = df_work[df_work['principaismp'] != '']['principaismp'].unique()
    if len(mps) > 0:
        st.subheader("🛠️ Commodities (Usa Base M-1)")
        for mp in mps:
            ex = df_work[(df_work['principaismp'] == mp) & (df_work['preco_anterior_num'] > 0.01)]
            if not ex.empty: auditar_exemplo(ex.iloc[0], 'commodity')

    idxs = df_work[(df_work['principaismp'] == '') & (df_work['indexador'] != '')]['indexador'].unique()
    if len(idxs) > 0:
        st.subheader("📈 Indexadores (Usa Variação YTD)")
        for idx in idxs:
            ex = df_work[(df_work['indexador'] == idx) & (df_work['principaismp'] == '') & (df_work['preco_anterior_num'] > 0.01)]
            if not ex.empty: auditar_exemplo(ex.iloc[0], 'indexador')

    loucas = df_work[(df_work['tipo'] == 'Louças') & (df_work['preco_anterior_num'] > 0.01)]
    if not loucas.empty:
        st.subheader("🏺 Louças")
        auditar_exemplo(loucas.iloc[0], 'louca')