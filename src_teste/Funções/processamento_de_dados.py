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
    prefixos_itens = ('10', '11')
    df_itens_filtrados = df_filtrado[df_filtrado['Material'].str.startswith(prefixos_itens)].copy()
    df_normalizado = normalizar_quantidades(df_itens_filtrados, df_conversao)
    
    # Prepara base
    df_processado = preparar_df_base(df_normalizado)

    if df_processado.empty:
        return pd.DataFrame()

    # 2. Preparação dos Dados de Apoio
    ind_atual, ind_anterior, _ = obter_indicadores(df_indicadores)
    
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

    # 3. Merges
    df_processado = (
        df_processado
            .merge(inputs_selecionados, on="codigo", how="left")
            .merge(compras_dedup, on="codigo", how="left")
            .merge(referencia_dedup, on="codigo", how="left")
            .merge(df_mo_tm, on="codigo", how="left") 
    )

    # =================================================================
    # 🔥 LÓGICA DE PRAZO DE FORNECEDOR (CORRIGIDA)
    # =================================================================
    
    # 1. Define função de limpeza
    def limpar_chave(txt):
        # Remove pontos, traços, barras, espaços duplos e deixa maiúsculo
        return str(txt).upper().strip().replace('.', '').replace('-', '').replace('/', '').replace('  ', ' ')

    # 2. CRIA A CHAVE NO ITEM SEMPRE (Para evitar o KeyError no Debug)
    df_processado['chave_match'] = df_processado['fornecedor'].apply(limpar_chave)

    # 3. Processa a tabela de Prazos (SE ELA EXISTIR)
    if not df_prazos.empty:
        # Renomeia colunas na força bruta (Coluna A = Nome, Coluna B = Dias)
        cols = df_prazos.columns.tolist()
        if len(cols) >= 2:
            df_prazos = df_prazos.rename(columns={cols[0]: 'fornecedor_ref', cols[1]: 'prazo_ref'})
        
        # Cria a chave na tabela de prazos
        df_prazos['chave_match'] = df_prazos['fornecedor_ref'].apply(limpar_chave)
        
        # Remove duplicatas e faz o merge
        df_prazos_lookup = df_prazos[['chave_match', 'prazo_ref']].drop_duplicates(subset=['chave_match'])
        df_processado = df_processado.merge(df_prazos_lookup, on='chave_match', how='left')
        
        # Conversão numérica e Preenchimento
        df_processado['numero_dias'] = pd.to_numeric(df_processado['numero_dias'], errors='coerce')
        df_processado['prazo_ref'] = pd.to_numeric(df_processado['prazo_ref'], errors='coerce')
        
        # Preenche NaN com o valor do fornecedor
        df_processado['numero_dias'] = df_processado['numero_dias'].fillna(df_processado['prazo_ref'])
    else:
        # Se não tem tabela de prazos, cria coluna vazia para não dar erro
        df_processado['prazo_ref'] = np.nan

    # =================================================================
    # 🕵️‍♂️ DEBUG FORENSE: ITEM 10001013000
    # =================================================================
    item_debug = '10001013000'
    if item_debug in df_processado['codigo'].values:
        idx = df_processado[df_processado['codigo'] == item_debug].index[0]
        
        with st.expander(f"🕵️‍♂️ DEBUG DE PRAZO: Item {item_debug}", expanded=True):
            c1, c2 = st.columns(2)
            
            # Lado do ITEM
            nome_item_real = df_processado['fornecedor'].iloc[idx]
            chave_item = df_processado['chave_match'].iloc[idx]
            
            with c1:
                st.info("📦 Lado do ITEM (Relatório)")
                st.write(f"Nome Original: `{nome_item_real}`")
                st.write(f"🔑 Chave Gerada: `{chave_item}`")
            
            # Lado do FORNECEDOR
            with c2:
                st.info("📅 Lado da TABELA PRAZOS")
                if df_prazos.empty:
                    st.error("⚠️ A Tabela de Prazos está VAZIA ou não foi carregada!")
                else:
                    # Tenta achar exato
                    match_exato = df_prazos[df_prazos['chave_match'] == chave_item]
                    
                    if not match_exato.empty:
                        st.success(f"✅ Encontrou! Dias: {match_exato['prazo_ref'].iloc[0]}")
                    else:
                        st.error("❌ Não encontrou a chave exata.")
                        # Tenta mostrar parecidos
                        parecidos = df_prazos[df_prazos['chave_match'].str.contains(chave_item[:5], na=False)].head(5)
                        if not parecidos.empty:
                            st.write("Parecidos encontrados:")
                            st.dataframe(parecidos[['fornecedor_ref', 'chave_match', 'prazo_ref']], hide_index=True)
                        else:
                            st.warning("Nenhum parecido encontrado. Verifique se o nome está correto na aba 'Prazo_Medio_Fornecedor'.")

            # Resultado Final
            dias_final = df_processado['numero_dias'].iloc[idx]
            st.write("---")
            if pd.isna(dias_final) or dias_final == 30:
                 st.warning(f"⚠️ Dias Finais: {dias_final} (Usando padrão ou não achou)")
            else:
                 st.success(f"✅ Dias Finais: {dias_final} (Carregado corretamente)")

    # Limpeza final das colunas auxiliares
    df_processado.drop(columns=['chave_match', 'prazo_ref', 'fornecedor_ref'], inplace=True, errors='ignore')

    # 4. Cálculo Ref Mercado
    df_processado = calcular_ref_mercado_vetorizado(df_processado, ind_atual, ind_anterior, inputs_fixos)

    # 5. Cálculos Finais Saving
    cols_calc = ['ref_merc', 'quantidade', 'valor_liquido']
    df_processado[cols_calc] = df_processado[cols_calc].apply(pd.to_numeric, errors='coerce')
    
    condicao_saving = (df_processado['ref_merc'] > 0) & df_processado['ref_merc'].notna()
    df_processado['saving'] = np.where(condicao_saving, (df_processado['ref_merc'] * df_processado['quantidade']) - df_processado['valor_liquido'], 0)
    
    denominador = df_processado['valor_liquido'].replace(0, np.nan)
    df_processado['saving_perc'] = (df_processado['saving'] / denominador) * 100
    
    # Arredondamentos
    df_processado['saving'] = df_processado['saving'].round(2)
    df_processado['saving_perc'] = df_processado['saving_perc'].round(2)

    no_calc = (df_processado['preco_anterior'].fillna(0) <= 0) | (df_processado['ref_merc'].fillna(0) <= 0)
    df_processado.loc[no_calc, ['saving', 'saving_perc']] = np.nan

    # 6. Finalização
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
    Calcula ref_merc e saving para louças com proteção contra formato errado dos indicadores.
    CORREÇÃO: Usa np.where para condicional linha a linha (evita erro de ambiguidade).
    """
    if df.empty:
        return df

    # Pega a linha mais recente dos indicadores (MÊS ATUAL)
    ind_atual = df_indicadores.iloc[0] if not df_indicadores.empty else pd.Series()

    # ────────────────────────────────────────────────
    # VALORES CRUS + DEBUG
    ipc_raw   = ind_atual.get('IPC China', np.nan)
    dolar_raw = ind_atual.get('Variação Dólar', np.nan)

    print(f"[DEBUG LOUÇAS] IPC China (raw) = {ipc_raw}")
    print(f"[DEBUG LOUÇAS] Variação Dólar (raw) = {dolar_raw}")

    # Proteção robusta
    ipc   = ipc_raw   / 100 if pd.notna(ipc_raw)   and ipc_raw   > 1 else (ipc_raw   if pd.notna(ipc_raw)   else 0)
    vd    = dolar_raw / 100 if pd.notna(dolar_raw) and abs(dolar_raw) > 2 else (dolar_raw if pd.notna(dolar_raw) else 0)

    print(f"[DEBUG LOUÇAS] IPC ajustado   = {ipc:.6f}")
    print(f"[DEBUG LOUÇAS] Var Dólar ajustado = {vd:.6f}")

    # Cálculo vetorizado dos fatores
    fator_ipc   = 1 + ipc
    fator_dolar = 1 + vd

    # Calcula Ref Mercado
    df['ref_merc'] = df['preco_anterior'] * fator_ipc * fator_dolar

    # ─────────────────────────────────────────────────────────
    # CORREÇÃO AQUI: Lógica condicional usando np.where (Vetorizado)
    # ─────────────────────────────────────────────────────────
    
    # 1. Calcula Saving em valor (R$) apenas se preço anterior > 0
    # Sintaxe: np.where(condição, valor_se_true, valor_se_false)
    condicao_tem_historico = df['preco_anterior'] > 0
    
    df['saving'] = np.where(
        condicao_tem_historico,
        (df['ref_merc'] - df['preco_sem_imposto']) * df['quantidade'],
        0.0
    )

    # 2. Calcula Saving % (protegendo contra divisão por zero)
    # Se valor_liquido_total for 0 ou NaN, retorna 0
    df['saving_perc'] = np.where(
        (df['valor_liquido_total'] != 0) & (df['valor_liquido_total'].notna()),
        df['saving'] / df['valor_liquido_total'],
        0.0
    )

    # Debug final para conferir um exemplo
    if not df.empty:
        exemplo = df.iloc[0]
        print(f"[DEBUG FINAL] Exemplo louça:")
        print(f"  Preço ant.: {exemplo.get('preco_anterior', 0):.4f}")
        print(f"  ref_merc calculado: {exemplo.get('ref_merc', 0):.4f}")
        print(f"  Saving calculado: {exemplo.get('saving', 0):.2f}")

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
    PAINEL DE AUDITORIA: VERSÃO MATEMÁTICA EXPLÍCITA
    Mostra exatamente as fórmulas usadas e os valores substituídos.
    """
    st.markdown("---")
    st.header("🕵️‍♂️ ULTRA DEBUG: Auditoria de Fórmulas")

    if df_resultado.empty:
        st.warning("Sem dados para auditar.")
        return

    # --- 1. DADOS DE REFERÊNCIA (COM PROTEÇÃO) ---
    try:
        if df_indicadores.empty:
            st.error("Tabela de indicadores vazia.")
            return

        ind_atual = df_indicadores.iloc[0]
        # Tenta pegar mês anterior
        mes_ant = str(ind_atual.get('Mês Ref. Anterior', '')).lower()
        ano_ant = ind_atual.get('Ano Ref. Anterior', 0)
        
        mask = (df_indicadores['Ano'] == ano_ant) & (df_indicadores['Mês'].str.lower() == mes_ant)
        ind_anterior = df_indicadores[mask].iloc[0] if mask.any() else ind_atual
        
        # Leitura de Taxas
        tbf_taxa = float(ind_atual.get('TBF Estimada', 0.0) or 0.0) / 100
        mo_perc = float(inputs_fixos['mo'].iloc[0])
        perda_perc = float(inputs_fixos['perda_fusao_perc'].iloc[0])
        frete_perc = float(inputs_fixos['frete_aquisicao_perc'].iloc[0])
        premio_metal = float(inputs_fixos['premio_metal'].iloc[0])
        
    except Exception as e:
        st.error(f"Erro crítico ao ler indicadores/inputs: {e}")
        return

    # --- 2. PREPARAÇÃO DO DATAFRAME (FORÇA BRUTA) ---
    df_work = df_resultado.copy()
    
    # Garante colunas
    for col in ['principaismp', 'indexador', 'tipo', 'codigo', 'descricao_item']:
        if col not in df_work.columns: df_work[col] = ''
    
    for col in ['preco_anterior', 'mo_base_tm', 'mercado_perc', 'numero_dias']:
        if col not in df_work.columns: df_work[col] = 0.0

    # Limpeza Numérica Segura
    def safe_float(val):
        try:
            if pd.isna(val) or str(val).strip() == '': return 0.0
            s = str(val).replace('R$', '').replace(' ', '').strip()
            if ',' in s and '.' in s: s = s.replace('.', '').replace(',', '.') 
            elif ',' in s: s = s.replace(',', '.') 
            return float(s)
        except: return 0.0

    cols_num = ['preco_anterior', 'mo_base_tm', 'mercado_perc', 'numero_dias']
    for c in cols_num:
        df_work[f"{c}_num"] = df_work[c].apply(safe_float)

    df_work['principaismp'] = df_work['principaismp'].astype(str).replace('nan', '').str.strip()
    df_work['indexador'] = df_work['indexador'].astype(str).replace('nan', '').str.strip()

    # --- 3. MAPEAMENTO DE INDICADORES ---
    mapa_colunas = {
        'LME - Latão': 'Cobre', 'LME - Cobre': 'Cobre', 'LME - ZINCO': 'Zinco',
        'LME - Níquel': 'Níquel', 'LME - Chumbo': 'Chumbo', 'Dólar': 'Dólar', 'Euro': 'Euro', 'IGP-M': 'IGP-M'
    }

    def get_ind(row_ind, nome):
        real = mapa_colunas.get(nome, nome)
        if real in row_ind: return float(row_ind[real])
        for k in row_ind.index:
            if real.upper() in str(k).upper():
                try: return float(row_ind[k])
                except: pass
        return 0.0

    # --- 4. FUNÇÃO DE AUDITORIA DETALHADA ---
    def auditar_exemplo(item, tipo_calculo):
        titulo = f"{item['principaismp']}" if tipo_calculo == 'commodity' else f"{item['indexador']}"
        
        with st.expander(f"🧮 {tipo_calculo.upper()}: {titulo} | {item['codigo']} - {item['descricao_item']}", expanded=False):
            try:
                c1, c2 = st.columns([0.4, 0.6])
                
                # --- ESQUERDA: VARIÁVEIS ---
                with c1:
                    st.markdown("### 📥 Dados de Entrada")
                    st.caption("Valores extraídos das tabelas")
                    
                    if tipo_calculo == 'commodity':
                        dol = get_ind(ind_anterior, 'Dólar')
                        cu = get_ind(ind_anterior, 'Cobre')
                        zn = get_ind(ind_anterior, 'Zinco')
                        pb = get_ind(ind_anterior, 'Chumbo')
                        ni = get_ind(ind_anterior, 'Níquel')
                        pal = get_ind(ind_anterior, 'Paládio')
                        
                        st.markdown(f"**Cotações ({ind_anterior['Mês']}/{ind_anterior['Ano']}):**")
                        st.code(f"""
Dólar ($) = {dol:.4f}
Cobre (Cu) = {cu:.2f}
Zinco (Zn) = {zn:.2f}
Chumbo (Pb) = {pb:.2f}
Níquel (Ni) = {ni:.2f}
Paládio    = {pal:.2f}
 Prêmio Zn = {premio_metal:.2f}
                        """)
                        
                        st.markdown("**Parâmetros do Item:**")
                        st.code(f"""
MO Base    = {item['mo_base_tm_num']:.2f}
Mercado %  = {item['mercado_perc_num']:.4f}
Dias Prazo = {item['numero_dias_num']}
MO Fixa %  = {mo_perc:.2f}
Perda %    = {perda_perc:.4f}
Frete %    = {frete_perc:.4f}
TBF Taxa   = {tbf_taxa:.4f}
                        """)

                    else:
                        st.write(f"**Preço Anterior:** {item['preco_anterior_num']:.4f}")
                        if tipo_calculo == 'indexador':
                            idx = item['indexador']
                            st.write(f"**Indexador:** {idx}")
                            v_at = get_ind(ind_atual, idx)
                            v_ant = get_ind(ind_anterior, idx)
                            st.code(f"Atual: {v_at:.4f}\nAnt:  {v_ant:.4f}")

                # --- DIREITA: FÓRMULAS ---
                with c2:
                    st.markdown("### 📝 Memória de Cálculo Passo a Passo")
                    
                    if tipo_calculo == 'commodity':
                        dol = get_ind(ind_anterior, 'Dólar')
                        cu = get_ind(ind_anterior, 'Cobre')
                        zn = get_ind(ind_anterior, 'Zinco')
                        pb = get_ind(ind_anterior, 'Chumbo')
                        ni = get_ind(ind_anterior, 'Níquel')
                        pal = get_ind(ind_anterior, 'Paládio')

                        mp_nome = item['principaismp'].upper()
                        mp_calc = 0.0
                        
                        # 1. CÁLCULO DA MP
                        st.markdown("#### 1. Custo Matéria Prima (MP)")
                        
                        if "SUCATA LATAO" in mp_nome or "SUCATA LATÃO" in mp_nome:
                            mp_calc = (cu * dol * 0.80) / 1000
                            st.code(f"MP = (Cu {cu} * $ {dol} * 0.80) / 1000")
                            st.code(f"   = {mp_calc:.4f}")
                            
                        elif "SUCATA BRONZE" in mp_nome:
                            mp_calc = (cu * dol * 0.75) / 1000
                            st.code(f"MP = (Cu {cu} * $ {dol} * 0.75) / 1000")
                            st.code(f"   = {mp_calc:.4f}")

                        elif "LIGA CLA" in mp_nome:
                            mix = (cu*0.61) + (zn*0.36) + (pb*0.03)
                            mp_calc = (mix * dol * 1.18) / 1000
                            st.code(f"Mix = (Cu{cu}*0.61) + (Zn{zn}*0.36) + (Pb{pb}*0.03) = {mix:.2f}")
                            st.code(f"MP  = (Mix {mix:.2f} * $ {dol} * 1.18) / 1000")
                            st.code(f"    = {mp_calc:.4f}")

                        elif "LIGA FORJA" in mp_nome:
                            mix = (cu*0.59) + (zn*0.39) + (pb*0.02)
                            mp_calc = (mix * dol * 1.18) / 1000
                            st.code(f"Mix = (Cu{cu}*0.59) + (Zn{zn}*0.39) + (Pb{pb}*0.02) = {mix:.2f}")
                            st.code(f"MP  = (Mix {mix:.2f} * $ {dol} * 1.18) / 1000")
                            st.code(f"    = {mp_calc:.4f}")

                        elif "BAIXO CHUMBO" in mp_nome:
                            mix = (cu*0.62) + (zn*0.36) + (pb*0.02)
                            mp_calc = (mix * dol * 1.18) / 1000
                            st.code(f"Mix = (Cu{cu}*0.62) + (Zn{zn}*0.36) + (Pb{pb}*0.02) = {mix:.2f}")
                            st.code(f"MP  = (Mix {mix:.2f} * $ {dol} * 1.18) / 1000")
                            st.code(f"    = {mp_calc:.4f}")

                        elif "FIO MÁQ" in mp_nome or "CARTUCHO" in mp_nome:
                            mix = (cu*0.63) + (zn*0.37)
                            mp_calc = (mix * dol * 1.18) / 1000
                            st.code(f"Mix = (Cu{cu}*0.63) + (Zn{zn}*0.37) = {mix:.2f}")
                            st.code(f"MP  = (Mix {mix:.2f} * $ {dol} * 1.18) / 1000")
                            st.code(f"    = {mp_calc:.4f}")

                        elif "ZINCO" in mp_nome:
                            mp_calc = ((zn + premio_metal) * dol) / 1000
                            st.code(f"MP = ((Zn {zn} + Premio {premio_metal}) * $ {dol}) / 1000")
                            st.code(f"   = {mp_calc:.4f}")

                        elif "NÍQUEL" in mp_nome or "NIQUEL" in mp_nome:
                            mp_calc = (ni * dol) / 1000
                            st.code(f"MP = (Ni {ni} * $ {dol}) / 1000")
                            st.code(f"   = {mp_calc:.4f}")
                            
                        elif "PALÁDIO" in mp_nome or "PALADIO" in mp_nome:
                            mp_calc = (pal * dol * 5.1) / 31.1035
                            st.code(f"MP = (Pal {pal} * $ {dol} * 5.1) / 31.1035")
                            st.code(f"   = {mp_calc:.4f}")

                        elif "COBRE" in mp_nome: 
                            mp_calc = (cu * dol) / 1000
                            st.code(f"MP = (Cu {cu} * $ {dol}) / 1000")
                            st.code(f"   = {mp_calc:.4f}")
                        
                        # 2. CUSTOS ADICIONAIS
                        st.markdown("#### 2. Custos de Transformação")
                        mo_val = item['mo_base_tm_num'] * (1 + mo_perc)
                        st.code(f"MO Final = Base {item['mo_base_tm_num']:.2f} * (1 + {mo_perc:.2f}) = {mo_val:.4f}")
                        
                        perda = mp_calc * perda_perc
                        st.code(f"Perda = MP {mp_calc:.4f} * {perda_perc:.4f} = {perda:.4f}")

                        # 3. FINANCEIRO
                        st.markdown("#### 3. Custo Financeiro")
                        dias = item['numero_dias_num'] if item['numero_dias_num'] > 0 else 30
                        base_fin = mp_calc + mo_val + perda
                        fator_fin = ((1+tbf_taxa)**(dias/30)) - 1
                        fin = base_fin * fator_fin
                        
                        st.code(f"Base Fin. = MP {mp_calc:.2f} + MO {mo_val:.2f} + Perda {perda:.2f} = {base_fin:.4f}")
                        st.code(f"Taxa Comp. = ((1 + {tbf_taxa:.4f}) ^ ({dias}/30)) - 1 = {fator_fin:.6f}")
                        st.code(f"Custo Fin. = {base_fin:.4f} * {fator_fin:.6f} = {fin:.4f}")

                        # 4. FRETE
                        st.markdown("#### 4. Frete")
                        base_frete = base_fin + fin
                        frete = base_frete * frete_perc
                        if '107300' in str(item['codigo']): 
                            frete = 0.0
                            st.code("Frete = 0.00 (Exceção Sucata)")
                        else:
                            st.code(f"Frete = (Base {base_fin:.2f} + Fin {fin:.2f}) * {frete_perc:.4f} = {frete:.4f}")

                        # 5. FINAL
                        st.markdown("#### 5. Preço Final")
                        soma = mp_calc + mo_val + perda + fin + frete
                        merc = item['mercado_perc_num']
                        if merc == 0: merc = 1.0
                        
                        final = soma * merc
                        
                        st.code(f"Soma = {mp_calc:.2f} + {mo_val:.2f} + {perda:.2f} + {fin:.2f} + {frete:.2f} = {soma:.4f}")
                        st.success(f"REF. MERCADO = {soma:.4f} * {merc} = R$ {final:.4f}")

                    elif tipo_calculo == 'indexador':
                        st.markdown("#### Reajuste por Índice")
                        p_ant = item['preco_anterior_num']
                        idx = item['indexador']
                        var = 0.0
                        
                        if 'IGP-M' in idx.upper():
                            raw_igpm = get_ind(ind_atual, 'IGP-M')
                            var = raw_igpm / 100
                            st.code(f"IGP-M Bruto: {raw_igpm} -> Fator: {var:.6f}")
                        else:
                            v_at = get_ind(ind_atual, idx)
                            v_ant = get_ind(ind_anterior, idx)
                            if v_ant > 0: 
                                var = (v_at - v_ant) / v_ant
                                st.code(f"Var = ({v_at} - {v_ant}) / {v_ant} = {var:.6f}")
                        
                        final = p_ant * (1 + var)
                        st.code(f"Ref = Ant {p_ant:.4f} * (1 + {var:.6f})")
                        st.success(f"REF. MERCADO = R$ {final:.4f}")

                    elif tipo_calculo == 'louca':
                        st.markdown("#### Fórmula Louças")
                        p_ant = item['preco_anterior_num']
                        ipc = get_ind(ind_atual, 'IPC China') / 100 if get_ind(ind_atual, 'IPC China') > 1 else get_ind(ind_atual, 'IPC China')
                        vd_raw = get_ind(ind_atual, 'Variação Dólar')
                        vd = vd_raw if abs(vd_raw) < 2 else vd_raw/100 # Proteção se vier em % ou decimal

                        st.code(f"IPC China = {ipc:.4f}")
                        st.code(f"Var. Dólar = {vd:.4f}")
                        
                        final = p_ant * (1 + ipc) * (1 + vd)
                        st.code(f"Ref = {p_ant:.4f} * (1+{ipc:.4f}) * (1+{vd:.4f})")
                        st.success(f"REF. MERCADO = R$ {final:.4f}")
                        
            except Exception as e:
                st.error(f"Erro ao renderizar item: {e}")

    # --- 5. LOOP DE VARREDURA ---
    
    # A) Commodities
    mps = df_work[df_work['principaismp'] != '']['principaismp'].unique()
    if len(mps) > 0:
        st.subheader("🛠️ Itens Com Fórmula (Commodities)")
        for mp in mps:
            ex = df_work[(df_work['principaismp'] == mp) & (df_work['preco_anterior_num'] > 0.01)]
            if not ex.empty: auditar_exemplo(ex.iloc[0], 'commodity')

    # B) Indexadores
    idxs = df_work[(df_work['principaismp'] == '') & (df_work['indexador'] != '')]['indexador'].unique()
    if len(idxs) > 0:
        st.subheader("📈 Itens Com Reajuste (Indexadores)")
        for idx in idxs:
            ex = df_work[(df_work['indexador'] == idx) & (df_work['principaismp'] == '') & (df_work['preco_anterior_num'] > 0.01)]
            if not ex.empty: auditar_exemplo(ex.iloc[0], 'indexador')
                
    # C) Louças
    loucas = df_work[(df_work['tipo'] == 'Louças') & (df_work['preco_anterior_num'] > 0.01)]
    if not loucas.empty:
        st.subheader("🏺 Louças")
        auditar_exemplo(loucas.iloc[0], 'louca')