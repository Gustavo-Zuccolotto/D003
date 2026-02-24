import pandas as pd
import numpy as np
from datetime import datetime
import streamlit as st

# Importamos os helpers para garantir consistência matemática
from src.Funções.processamento_de_dados import _safe_float, calcular_inflacao_acumulada, buscar_indicador_data, normalizar_codigo
from src.Funções.manipulação_de_arquivos import ler_aba_como_df
from src.Funções.integração_local import atualizar_aba_completa

MESES_NUM = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6, 
             "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}
MESES_NOME = {v: k for k, v in MESES_NUM.items()}

def inicializar_aba_projecoes(planilha, ano_base):
    """
    Lê a aba 'Projecoes_Indicadores'. Se não existir ou faltar colunas do ano, ele cria.
    """
    nome_aba = "Projecoes_Indicadores"
    df_proj = ler_aba_como_df(planilha, nome_aba)
    
    indicadores_padrao = [
        "Cobre", "Zinco", "Chumbo", "Níquel", "Paládio", 
        "Dólar", "Euro", "IGP-M", "IPC China", "TBF Estimada", "Alumínio"
    ]
    
    if df_proj.empty:
        df_proj = pd.DataFrame({"Indicador": indicadores_padrao})
    else:
        # BLINDAGEM: Localiza a coluna de indicadores e força o nome exato para não dar erro
        col_ind = next((c for c in df_proj.columns if 'indicador' in str(c).lower()), df_proj.columns[0])
        df_proj = df_proj.rename(columns={col_ind: 'Indicador'})
    
    # Garante que as colunas dos 12 meses do ano base existam (ex: jan/26, fev/26)
    ano_abrev = str(ano_base)[-2:]
    colunas_ano = [f"{mes}/{ano_abrev}" for mes in MESES_NUM.keys()]
    
    precisa_salvar = False
    for col in colunas_ano:
        if col not in df_proj.columns:
            df_proj[col] = ""
            precisa_salvar = True
            
    # Garante que todos os indicadores padrão existam nas linhas
    if 'Indicador' in df_proj.columns:
        inds_existentes = df_proj['Indicador'].astype(str).str.strip().tolist()
        for ind in indicadores_padrao:
            if ind not in inds_existentes:
                nova_linha = {c: "" for c in df_proj.columns}
                nova_linha['Indicador'] = ind
                df_proj = pd.concat([df_proj, pd.DataFrame([nova_linha])], ignore_index=True)
                precisa_salvar = True

    if precisa_salvar:
        atualizar_aba_completa(planilha, nome_aba, df_proj)
        
    return df_proj

def criar_pool_hibrido(df_historico_real, df_projecoes, ano_base):
    """
    Pega o Histórico Real e 'cola' as Projeções do ano base embaixo,
    criando um Dataframe contínuo para o cálculo de inflação composta.
    """
    df_hibrido = df_historico_real.copy() if df_historico_real is not None else pd.DataFrame()
    
    # Normaliza o histórico real
    if not df_hibrido.empty:
        df_hibrido['Ano'] = pd.to_numeric(df_hibrido['Ano'], errors='coerce')
        # Remove qualquer dado do ano que estamos orçando para não duplicar
        df_hibrido = df_hibrido[df_hibrido['Ano'] < ano_base].copy()

    df_proj = df_projecoes.copy()
    
    # BLINDAGEM NO DERRETIMENTO (Evita o KeyError)
    col_ind = next((c for c in df_proj.columns if 'indicador' in str(c).lower()), df_proj.columns[0])
    df_proj = df_proj.rename(columns={col_ind: 'Indicador'})

    # Transforma as colunas projetadas (jan/26, fev/26) em linhas (Melt)
    ano_abrev = str(ano_base)[-2:]
    colunas_meses = [f"{mes}/{ano_abrev}" for mes in MESES_NUM.keys()]
    
    # Filtra apenas as colunas que existem
    cols_derreter = [c for c in colunas_meses if c in df_proj.columns]
    
    df_derretido = df_proj.melt(id_vars=['Indicador'], value_vars=cols_derreter, 
                                     var_name='Mes_Ano', value_name='Valor')
    
    # Extrai o Mês numérico
    df_derretido['Mês'] = df_derretido['Mes_Ano'].apply(lambda x: MESES_NUM.get(x.split('/')[0].lower(), 1))
    df_derretido['Ano'] = ano_base
    
    # Limpa os valores
    df_derretido['Valor'] = df_derretido['Valor'].apply(_safe_float)
    
    # ==============================================================================
    # 🧠 SUPER INTELIGÊNCIA DE CONTEXTO (Corretor de Ponto de Milhar)
    # ==============================================================================
    metais_pesados = ['Cobre', 'Zinco', 'Chumbo', 'Níquel', 'Paládio', 'Alumínio']
    
    def corrigir_escala(row):
        val = row['Valor']
        ind = str(row['Indicador']).strip()
        
        if ind in metais_pesados and 0 < val < 100:
            return val * 1000
        return val
        
    df_derretido['Valor'] = df_derretido.apply(corrigir_escala, axis=1)
    # ==============================================================================
    
    # Pivot (Gira) para ficar no formato da base de indicadores
    df_futuro = df_derretido.pivot_table(index=['Ano', 'Mês'], columns='Indicador', values='Valor').reset_index()
    
    # Limpa o nome do eixo das colunas criado pelo pandas
    df_futuro.columns.name = None
    
    # Ajusta nomes de meses para texto para bater com a base
    df_futuro['Mês'] = df_futuro['Mês'].map(MESES_NOME).str.capitalize()
    
    # Cola um embaixo do outro
    pool_final = pd.concat([df_hibrido, df_futuro], ignore_index=True)
    return pool_final


def gerar_orcamento_anual(df_compras, inputs_itens, referencia, df_mo_tm, df_pool_hibrido, ano_base, planilha):
    """
    Loop central: Calcula o preço de todos os itens mês a mês para o ano projetado.
    """
    print(f"\n[ORÇAMENTO] Gerando Forecast para o ano {ano_base}...")
    
    if df_compras.empty: return pd.DataFrame()
    
    # ---------------------------------------------------------------------------------
    # 1. PREPARAÇÃO E MERGE (Com a sua lógica original do processamento_de_dados)
    # ---------------------------------------------------------------------------------
    df_compras.columns = df_compras.columns.astype(str).str.strip()
    
    col_cod = next((c for c in df_compras.columns if c.lower() in ['código', 'codigo', 'material']), None)
    col_desc = next((c for c in df_compras.columns if 'descri' in c.lower()), None)
    col_preco = next((c for c in df_compras.columns if 'pre' in c.lower() or 'médio' in c.lower() or 'medio' in c.lower()), None)
    col_data = next((c for c in df_compras.columns if 'data' in c.lower()), None)

    if not col_cod or not col_preco:
        st.error("❌ Erro: Colunas de Código ou Preço não encontradas na aba Ref_Compras.")
        return pd.DataFrame()

    cols_to_keep = [col_cod, col_preco]
    if col_desc: cols_to_keep.append(col_desc)
    if col_data: cols_to_keep.append(col_data)

    base_orcamento = df_compras[cols_to_keep].copy()
    
    rename_map = {col_cod: 'codigo', col_preco: 'preco_anterior'}
    if col_desc: rename_map[col_desc] = 'descricao_item'
    if col_data: rename_map[col_data] = 'data_preco_anterior'
    
    base_orcamento = base_orcamento.rename(columns=rename_map)
    
    if 'descricao_item' not in base_orcamento.columns: base_orcamento['descricao_item'] = "N/A"
    if 'data_preco_anterior' not in base_orcamento.columns: base_orcamento['data_preco_anterior'] = None
    
    base_orcamento['codigo'] = normalizar_codigo(base_orcamento['codigo'])
    inputs_itens['codigo'] = normalizar_codigo(inputs_itens['codigo'])
    
    referencia = referencia.rename(columns={'material': 'codigo', 'unamed8': 'principaismp'})
    if 'codigo' in referencia.columns:
        referencia['codigo'] = normalizar_codigo(referencia['codigo'])
    
    if not df_mo_tm.empty and 'codigo' in df_mo_tm.columns:
        df_mo_tm['codigo'] = normalizar_codigo(df_mo_tm['codigo'])

    cols_input = ['codigo', 'numero_dias', 'mercado_perc', 'taxa_internacao', 'mo', 'pf', 'frete', 'premio']
    cols_existentes = [c for c in cols_input if c in inputs_itens.columns]
    inputs_selecionados = inputs_itens[cols_existentes].copy().drop_duplicates(subset=['codigo'])
    
    # MUDANÇA: Prepara o texto breve do material e renomeia
    cols_ref = ['codigo', 'indexador', 'principaismp', 'textobrevematerial']
    cols_ref_existentes = [c for c in cols_ref if c in referencia.columns]
    referencia_dedup = referencia[cols_ref_existentes].drop_duplicates(subset=['codigo'])
    
    if 'textobrevematerial' in referencia_dedup.columns:
        referencia_dedup = referencia_dedup.rename(columns={'textobrevematerial': 'descricao_item_ref'})
    
    if not df_mo_tm.empty:
        df_mo_tm_dedup = df_mo_tm.drop_duplicates(subset=['codigo'])
    else:
        df_mo_tm_dedup = pd.DataFrame(columns=['codigo', 'mo_base_tm'])

    # Executa os Merges
    base_orcamento = (
        base_orcamento
        .merge(inputs_selecionados, on="codigo", how="left")
        .merge(referencia_dedup, on="codigo", how="left")
        .merge(df_mo_tm_dedup, on="codigo", how="left")
    )
    
    # MUDANÇA: Substitui a descrição N/A pela descrição oficial do Ref_Itens
    if 'descricao_item_ref' in base_orcamento.columns:
        base_orcamento['descricao_item'] = np.where(
            (base_orcamento['descricao_item'] == "N/A") | (base_orcamento['descricao_item'].isna()) | (base_orcamento['descricao_item'] == ""),
            base_orcamento['descricao_item_ref'],
            base_orcamento['descricao_item']
        )
        base_orcamento = base_orcamento.drop(columns=['descricao_item_ref'])
    
    # ---------------------------------------------------------------------------------
    # 2. BLINDAGEM DE VALORES (Garante que matemática nunca falhe)
    # ---------------------------------------------------------------------------------
    colunas_padrao_numericas = {
        'mo': 0.0, 'pf': 0.0, 'frete': 0.0, 'mo_base_tm': 0.0, 
        'mercado_perc': 1.0, 'taxa_internacao': 1.18, 'premio': 0.0, 'numero_dias': 30.0
    }
    
    for col, default_val in colunas_padrao_numericas.items():
        if col not in base_orcamento.columns:
            base_orcamento[col] = default_val
        base_orcamento[col] = pd.to_numeric(base_orcamento[col], errors='coerce').fillna(default_val)
    
    base_orcamento['mercado_perc'] = base_orcamento['mercado_perc'].replace(0, 1.0)
    
    if 'principaismp' not in base_orcamento.columns: base_orcamento['principaismp'] = ''
    if 'indexador' not in base_orcamento.columns: base_orcamento['indexador'] = ''
    if 'descricao_item' not in base_orcamento.columns: base_orcamento['descricao_item'] = 'N/A'
    
    base_orcamento['principaismp'] = base_orcamento['principaismp'].fillna('').astype(str)
    base_orcamento['indexador'] = base_orcamento['indexador'].fillna('').astype(str)

    colunas_meses = {}
    ano_abrev = str(ano_base)[-2:]

    # ---------------------------------------------------------------------------------
    # 3. O LOOP DOS 12 MESES (CALCULO BASE ZERO E INDEXADORES)
    # ---------------------------------------------------------------------------------
    for mes_num in range(1, 13):
        mes_nome_str = MESES_NOME[mes_num]
        nome_coluna_mes = f"{mes_nome_str}/{ano_abrev}"
        
        df_ind_atual = df_pool_hibrido[
            (df_pool_hibrido['Ano'].astype(str) == str(ano_base)) & 
            (df_pool_hibrido['Mês'].astype(str).str.lower().str.startswith(mes_nome_str[:3]))
        ]
        
        if df_ind_atual.empty:
            colunas_meses[nome_coluna_mes] = 0.0
            continue
            
        ind_atual = df_ind_atual.iloc[0]
        
        mes_ant_num = 12 if mes_num == 1 else mes_num - 1
        ano_ant_num = ano_base - 1 if mes_num == 1 else ano_base
        mes_ant_nome = MESES_NOME[mes_ant_num]
        
        df_ind_ant = df_pool_hibrido[
            (df_pool_hibrido['Ano'].astype(str) == str(ano_ant_num)) & 
            (df_pool_hibrido['Mês'].astype(str).str.lower().str.startswith(mes_ant_nome[:3]))
        ]
        ind_anterior = df_ind_ant.iloc[0] if not df_ind_ant.empty else ind_atual
        
        valores_mes = []
        
        data_ref_atual = pd.to_datetime(f"{ano_base}-{mes_num:02d}-01")
        tbf_decimal = _safe_float(ind_atual.get('TBF Estimada', 0.0)) / 100
        vd_padrao = _safe_float(ind_atual.get('Dólar', 0.0)) 
        ipc_padrao = _safe_float(ind_atual.get('IPC China', 0.0))
        if abs(ipc_padrao) > 1: ipc_padrao /= 100

        for idx, row in base_orcamento.iterrows():
            preco_ant = _safe_float(row['preco_anterior'])
            dt_raw = row['data_preco_anterior']
            dt_compra = pd.to_datetime(dt_raw, dayfirst=True, errors='coerce') if pd.notna(dt_raw) else None
            
            if row['principaismp'].strip() != "":
                dolar = _safe_float(ind_anterior.get('Dólar', 0.0))
                cobre = _safe_float(ind_anterior.get('Cobre', 0.0))
                zinco = _safe_float(ind_anterior.get('Zinco', 0.0))
                chumbo = _safe_float(ind_anterior.get('Chumbo', 0.0))
                niquel = _safe_float(ind_anterior.get('Níquel', 0.0))
                paladio = _safe_float(ind_anterior.get('Paládio', 0.0))
                taxa_int = row['taxa_internacao']
                premio = row['premio']
                mp_nome = row['principaismp'].lower()
                
                mp_calc = 0.0
                if "sucata latao" in mp_nome or "sucata latão" in mp_nome or "sucata bronze" in mp_nome or "cobre" in mp_nome or "corpo hidrometro" in mp_nome:
                    mp_calc = (cobre * dolar) / 1000
                elif "liga forja" in mp_nome:
                    mp_calc = (((cobre * 0.59) + (zinco * 0.39) + (chumbo * 0.02)) * dolar) * taxa_int / 1000
                elif "liga cla" in mp_nome:
                    mp_calc = (((cobre * 0.61) + (zinco * 0.36) + (chumbo * 0.03)) * dolar) * taxa_int / 1000
                elif "baixo chumbo" in mp_nome:
                    mp_calc = (((cobre * 0.62) + (zinco * 0.36) + (chumbo * 0.02)) * dolar) * taxa_int / 1000
                elif "fio máq" in mp_nome or "cartucho" in mp_nome:
                    mp_calc = (((cobre * 0.63) + (zinco * 0.37)) * dolar) * taxa_int / 1000
                elif "niquel" in mp_nome or "níquel" in mp_nome:
                    mp_calc = (niquel * dolar) / 1000
                elif "paladio" in mp_nome or "paládio" in mp_nome:
                    mp_calc = (paladio * dolar * 5.1) / 31.1035
                elif "zinco" in mp_nome:
                    mp_calc = ((zinco + premio) * dolar) / 1000
                    
                mdo = row['mo_base_tm'] * (1 + row['mo'])
                pf_val = mp_calc * row['pf']
                fin_val = (mp_calc + pf_val + mdo) * (((1 + tbf_decimal)**(row['numero_dias']/30.0)) - 1)
                frete_val = (mp_calc + mdo + pf_val + fin_val) * row['frete']
                
                preco_projetado = (mp_calc + mdo + pf_val + fin_val + frete_val) * row['mercado_perc']
                valores_mes.append(preco_projetado)

            elif str(row['codigo']).startswith('12'):
                fator_dolar = 1.0
                fator_ipc = 1.0
                if dt_compra is not pd.NaT:
                    dolar_base = buscar_indicador_data(df_pool_hibrido, 'Dólar', dt_compra)
                    if dolar_base and dolar_base > 0:
                        fator_dolar = 1 + ((vd_padrao / dolar_base) - 1)
                    
                    var_ipc = calcular_inflacao_acumulada(df_pool_hibrido, 'IPC China', dt_compra, data_ref_atual)
                    fator_ipc = 1 + var_ipc
                
                preco_projetado = preco_ant * fator_ipc * fator_dolar
                valores_mes.append(preco_projetado)
                
            elif row['indexador'].strip() != "":
                idx_nome = row['indexador'].strip()
                var_final = 0.0
                if dt_compra is not pd.NaT:
                    if 'IGP-M' in idx_nome.upper() or 'IPC' in idx_nome.upper():
                        var_final = calcular_inflacao_acumulada(df_pool_hibrido, idx_nome, dt_compra, data_ref_atual)
                    else:
                        map_idx = {'LME - Cobre': 'Cobre', 'LME - Zinco': 'Zinco', 'Dólar': 'Dólar', 'Euro': 'Euro'}
                        col_busca = map_idx.get(idx_nome, idx_nome)
                        v_base = buscar_indicador_data(df_pool_hibrido, col_busca, dt_compra)
                        v_at = _safe_float(ind_atual.get(col_busca, 0))
                        if v_base and v_base > 0 and v_at > 0:
                            var_final = (v_at / v_base) - 1
                
                preco_projetado = preco_ant * (1 + var_final)
                valores_mes.append(preco_projetado)
            
            else:
                valores_mes.append(preco_ant)
                
        colunas_meses[nome_coluna_mes] = valores_mes

    # ---------------------------------------------------------------------------------
    # 4. FINALIZAÇÃO: Anexa as colunas e salva no Excel Local
    # ---------------------------------------------------------------------------------
    for col_nome, valores in colunas_meses.items():
        base_orcamento[col_nome] = np.round(valores, 4)

    # Organiza a exibição: Colunas fixas (ocultas) + todos os meses projetados
    cols_parametros = ['preco_anterior', 'mo_base_tm', 'mercado_perc', 'numero_dias', 'taxa_internacao', 'mo', 'pf', 'frete', 'premio']
    cols_finais = ['codigo', 'descricao_item', 'indexador', 'principaismp', 'data_preco_anterior'] + cols_parametros + list(colunas_meses.keys())
    cols_finais = [c for c in cols_finais if c in base_orcamento.columns]
    
    df_final = base_orcamento[cols_finais].copy()
    
    sucesso = atualizar_aba_completa(planilha, "Valor_Orcado", df_final)
    if sucesso:
        print("✅ Orçamento salvo na aba 'Valor_Orcado' com sucesso!")

    
    # ==============================================================================
    # 🤖 5. GERAÇÃO DA BASE PARA O BI (Unpivot / Formato Longo)
    # ==============================================================================
    try:
        cols_meses = list(colunas_meses.keys()) # Pega as colunas como 'jan/25', 'fev/25'
        cols_id = ['codigo', 'descricao_item', 'indexador', 'principaismp']
        cols_id = [c for c in cols_id if c in df_final.columns]

        # Derrete as colunas de meses em linhas
        df_bi = df_final.melt(
            id_vars=cols_id,
            value_vars=cols_meses,
            var_name='Mes_Ano_Texto',
            value_name='Preco_Projetado'
        )

        # Transforma "jan/25" num formato de Data Real (01-01-2025) para o BI reconhecer automático
        def converter_para_data_bi(texto):
            try:
                mes_str, ano_str = texto.split('/')
                mes_num = MESES_NUM.get(mes_str.lower(), 1)
                ano_completo = 2000 + int(ano_str)
                return f"{ano_completo}-{mes_num:02d}-01"
            except:
                return None
                
        df_bi['Data_Projecao'] = df_bi['Mes_Ano_Texto'].apply(converter_para_data_bi)
        
        # Remove colunas inúteis e reorganiza
        df_bi = df_bi.drop(columns=['Mes_Ano_Texto'])
        df_bi = df_bi[['codigo', 'descricao_item', 'indexador', 'principaismp', 'Data_Projecao', 'Preco_Projetado']]
        
        # 2. Salva a aba mastigada para o Power BI
        atualizar_aba_completa(planilha, "Valor_Orcado_BI", df_bi)
        print("✅ Base do BI salva na aba 'Valor_Orcado_BI' com sucesso!")
    except Exception as e:
        print(f"Erro ao gerar base BI: {e}")
    
    return df_final


# ==============================================================================
# 🔮 PAINEL ULTRA DEBUG FORECAST (NOVO)
# ==============================================================================

def exibir_ultra_debug_forecast(df_orcamento: pd.DataFrame, df_pool_hibrido: pd.DataFrame, ano_base: int):
    st.markdown("---")
    st.header("🔮 ULTRA DEBUG: Orçamento / Forecast (Granular)")

    if df_orcamento.empty or df_pool_hibrido.empty:
        st.warning("Sem dados de orçamento ou histórico para auditar.")
        return

    # 1. Filtro Interativo de Mês
    meses_nomes = list(MESES_NUM.keys())
    mes_selecionado = st.selectbox("Selecione o mês projetado para auditar a fórmula:", meses_nomes, index=0)
    mes_num = MESES_NUM[mes_selecionado]
    ano_abrev = str(ano_base)[-2:]
    col_mes_projetado = f"{mes_selecionado}/{ano_abrev}"

    # 2. Resgata a LME do Mês Selecionado (Atual do Orçamento)
    df_ind_atual = df_pool_hibrido[
        (df_pool_hibrido['Ano'].astype(str) == str(ano_base)) & 
        (df_pool_hibrido['Mês'].astype(str).str.lower().str.startswith(mes_selecionado[:3]))
    ]
    if df_ind_atual.empty:
        st.error(f"⚠️ Projeção não encontrada para {mes_selecionado}/{ano_base}.")
        return
    ind_atual = df_ind_atual.iloc[0]

    # 3. Resgata a LME do Mês Anterior (M-1)
    mes_ant_num = 12 if mes_num == 1 else mes_num - 1
    ano_ant_num = ano_base - 1 if mes_num == 1 else ano_base
    mes_ant_nome = MESES_NOME[mes_ant_num]
    
    df_ind_ant = df_pool_hibrido[
        (df_pool_hibrido['Ano'].astype(str) == str(ano_ant_num)) & 
        (df_pool_hibrido['Mês'].astype(str).str.lower().str.startswith(mes_ant_nome[:3]))
    ]
    ind_anterior_imediato = df_ind_ant.iloc[0] if not df_ind_ant.empty else ind_atual

    tbf_taxa = _safe_float(ind_atual.get('TBF Estimada', 0.0)) / 100
    data_ref_atual = pd.to_datetime(f"{ano_base}-{mes_num:02d}-01")

    # --- RAIO-X DOS INDICADORES DE CONTEXTO ---
    with st.expander(f"🔍 RAIO-X DOS DADOS PROJETADOS ({mes_selecionado.upper()}/{ano_base})", expanded=True):
        st.warning("Estes são os valores das tabelas que o motor matemático está lendo:")
        c_dbg1, c_dbg2 = st.columns(2)
        with c_dbg1:
            st.markdown(f"### 📋 Linha Projetada (Mês: {mes_selecionado})")
            st.write(ind_atual)
        with c_dbg2:
            st.markdown(f"### 📋 Linha M-1 (Cálculo LME: {mes_ant_nome})")
            st.write(ind_anterior_imediato)
    st.markdown("---")

    # --- HELPERS ---
    df_work = df_orcamento.copy()
    
    def safe_float(val):
        try:
            if isinstance(val, (int, float)): return float(val)
            if pd.isna(val) or str(val).strip() == '': return 0.0
            s = str(val).replace('R$', '').replace(' ', '').replace('%', '').strip()
            if ',' in s: s = s.replace('.', '').replace(',', '.')
            return float(s)
        except: return 0.0

    cols_params = ['preco_anterior', 'mo_base_tm', 'mercado_perc', 'numero_dias', 
                   'mo', 'pf', 'frete', 'premio', 'taxa_internacao', col_mes_projetado]
    for c in cols_params:
        if c not in df_work.columns: df_work[c] = 0.0
        df_work[f"{c}_num"] = df_work[c].apply(safe_float)

    mapa_colunas = {
        'LME - Latão': 'Cobre', 'LME - Cobre': 'Cobre', 'LME - Zinco': 'Zinco', 
        'LME - Níquel': 'Níquel', 'LME - Chumbo': 'Chumbo', 'LME - Prata': 'Prata', 
        'LME - Alumínio': 'Alumínio', 'Dólar': 'Dólar', 'Euro': 'Euro', 'IGP-M': 'IGP-M'
    }

    def get_ind(row_ind, nome):
        nome = str(nome)
        real = mapa_colunas.get(nome, nome)
        if real in row_ind: return safe_float(row_ind[real])
        for k in row_ind.index:
            if str(real).upper() == str(k).upper(): return safe_float(row_ind[k])
        return 0.0

    def _buscar_valor_historico_local(df, indicador, data):
        if df is None or df.empty or pd.isna(data): return None
        try:
            mes = data.month
            ano = data.year
            MESES_REV = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
                         "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}
            df_ano = df[df['Ano'].astype(str).str.strip() == str(ano).strip()]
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
                        if ',' in s: s = s.replace('.', '').replace(',', '.')
                        return float(s)
                    except: return 0.0
            return None
        except: return None

    # --- RENDERIZAÇÃO DA CONTA ---
    def auditar_exemplo(item, tipo_calculo):
        titulo = item['principaismp'] if tipo_calculo == 'commodity' else (item['indexador'] if tipo_calculo == 'indexador' else "Louças")
        
        with st.expander(f" {titulo} | {item['codigo']} - {item['descricao_item']}", expanded=False):
            try:
                st.markdown(f"#### 0. Preço Projetado (Orçado para {mes_selecionado}/{ano_base})")
                preco_final = item[f"{col_mes_projetado}_num"]
                st.info(f"💰 **Resultado do Motor de Cálculo:** R$ {preco_final:.4f}")
                st.divider()

                c1, c2 = st.columns([0.4, 0.6])
                
                with c1:
                    st.markdown("### 📥 Parâmetros do Item")
                    if tipo_calculo == 'commodity':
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
                        st.write(f"**Preço Referência (Antigo):** {item['preco_anterior_num']:.4f}")
                        data_compra_raw = item.get('data_preco_anterior')
                        if pd.notna(data_compra_raw): st.write(f"📅 **Data Última Compra:** {data_compra_raw}")

                with c2:
                    st.markdown("### 📝 Memória de Cálculo Matemático")
                    
                    if tipo_calculo == 'commodity':
                        dol = get_ind(ind_anterior_imediato, 'Dólar')
                        cu = get_ind(ind_anterior_imediato, 'Cobre')
                        zn = get_ind(ind_anterior_imediato, 'Zinco')
                        pb = get_ind(ind_anterior_imediato, 'Chumbo')
                        ni = get_ind(ind_anterior_imediato, 'Níquel')
                        pal = get_ind(ind_anterior_imediato, 'Paládio')
                        
                        st.info(f"🗓️ **Mês de Referência Metálica (M-1):** {mes_ant_nome}/{ano_ant_num}")
                        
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
                        
                        mp_nome = str(item['principaismp']).upper()
                        mp_calc = 0.0
                        taxa_int = item['taxa_internacao_num'] if item['taxa_internacao_num'] > 0 else 1.18
                        premio_item = item['premio_num']
                        
                        st.markdown("**1. Custo Matéria-Prima (MP Base Zero)**")
                        
                        if "SUCATA LATAO" in mp_nome or "SUCATA LATÃO" in mp_nome:
                            mp_calc = (cu * dol ) / 1000
                            st.code(f"MP = ({cu:.2f} * {dol:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "SUCATA BRONZE" in mp_nome:
                            mp_calc = (cu * dol) / 1000
                            st.code(f"MP = ({cu:.2f} * {dol:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "LIGA CLA" in mp_nome:
                            mix = (cu*0.61) + (zn*0.36) + (pb*0.03)
                            mp_calc = (mix * dol * taxa_int) / 1000
                            st.code(f"MP = (Mix {mix:.2f} * {dol:.4f} * {taxa_int:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "LIGA FORJA" in mp_nome:
                            mix = (cu*0.59) + (zn*0.39) + (pb*0.02)
                            mp_calc = (mix * dol * taxa_int) / 1000
                            st.code(f"MP = (Mix {mix:.2f} * {dol:.4f} * {taxa_int:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "BAIXO CHUMBO" in mp_nome:
                            mix = (cu*0.62) + (zn*0.36) + (pb*0.02)
                            mp_calc = (mix * dol * taxa_int) / 1000
                            st.code(f"MP = (Mix {mix:.2f} * {dol:.4f} * {taxa_int:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "FIO MÁQ" in mp_nome or "CARTUCHO" in mp_nome:
                            mix = (cu*0.63) + (zn*0.37)
                            mp_calc = (mix * dol * taxa_int) / 1000
                            st.code(f"MP = (Mix {mix:.2f} * {dol:.4f} * {taxa_int:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "ZINCO" in mp_nome:
                            mp_calc = ((zn + premio_item) * dol) / 1000
                            st.code(f"MP = (({zn:.2f} + {premio_item:.2f}) * {dol:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "NÍQUEL" in mp_nome or "NIQUEL" in mp_nome:
                            mp_calc = (ni * dol) / 1000
                            st.code(f"MP = ({ni:.2f} * {dol:.4f}) / 1000 = {mp_calc:.4f}")
                        elif "PALÁDIO" in mp_nome or "PALADIO" in mp_nome:
                            mp_calc = (pal * dol * 5.1) / 31.1035
                            st.code(f"MP = ({pal:.2f} * {dol:.4f} * 5.1) / 31.1035 = {mp_calc:.4f}")
                        elif "COBRE" in mp_nome or "CORPO HIDROMETRO" in mp_nome: 
                            mp_calc = (cu * dol) / 1000
                            st.code(f"MP = ({cu:.2f} * {dol:.4f}) / 1000 = {mp_calc:.4f}")
                        
                        st.markdown("**2. Custos Adicionais**")
                        mo_perc = item['mo_num']
                        mo_val = item['mo_base_tm_num'] * (1 + mo_perc)
                        st.caption(f"🔧 **MO:** {item['mo_base_tm_num']:.4f} * (1 + {mo_perc:.2%}) = **{mo_val:.4f}**")
                        
                        pf_perc = item['pf_num']
                        perda = mp_calc * pf_perc
                        st.caption(f"🔥 **Perda:** {mp_calc:.4f} * {pf_perc:.2%} = **{perda:.4f}**")
                        
                        base_fin = mp_calc + mo_val + perda
                        dias = item['numero_dias_num'] if item['numero_dias_num'] > 0 else 30
                        fin = base_fin * (((1+tbf_taxa)**(dias/30)) - 1)
                        st.caption(f"💰 **Financ:** ({base_fin:.2f}) * ((1+{tbf_taxa:.2%})^({dias:.0f}/30)-1) = **{fin:.4f}**")
                        
                        frete_perc_item = item['frete_num']
                        base_frete = base_fin + fin
                        frete = base_frete * frete_perc_item
                        st.caption(f"🚚 **Frete:** ({base_frete:.2f}) * {frete_perc_item:.2%} = **{frete:.4f}**")
                        
                        soma = mp_calc + mo_val + perda + fin + frete
                        merc = item['mercado_perc_num'] if item['mercado_perc_num'] != 0 else 1.0
                        final = soma * merc
                        
                        st.divider()
                        st.success(f"PROJEÇÃO = {soma:.4f} * {merc} = R$ {final:.4f}")

                    elif tipo_calculo == 'indexador':
                        p_ant = item['preco_anterior_num']
                        var = 0.0
                        msg_metodo = ""
                        data_compra_raw = item.get('data_preco_anterior')

                        if 'IGP-M' in str(item['indexador']).upper() or 'IPC' in str(item['indexador']).upper():
                            if pd.notna(data_compra_raw) and not df_pool_hibrido.empty:
                                dt_obj = pd.to_datetime(data_compra_raw, dayfirst=True)
                                var = calcular_inflacao_acumulada(df_pool_hibrido, str(item['indexador']), dt_obj, data_ref_atual)
                                msg_metodo = "Acumulado Real (Inflação Composta)"
                            else:
                                var = get_ind(ind_atual, item['indexador']) / 100 
                                msg_metodo = "Inflação do Mês (Fallback s/ Data)"
                        else:
                            v_base_compra = None
                            if pd.notna(data_compra_raw) and not df_pool_hibrido.empty:
                                try:
                                    dt_obj = pd.to_datetime(data_compra_raw, dayfirst=True)
                                    col_nome = mapa_colunas.get(str(item['indexador']), str(item['indexador']))
                                    v_base_compra = _buscar_valor_historico_local(df_pool_hibrido, col_nome, dt_obj)
                                except: pass
                            
                            v_atual = get_ind(ind_atual, item['indexador'])
                            
                            if v_base_compra is not None and v_base_compra > 0 and v_atual > 0:
                                var = (v_atual / v_base_compra) - 1
                                msg_metodo = f"Dinâmico (Projetado {v_atual:.2f} / Base {v_base_compra:.2f})"
                            else:
                                var = float(ind_atual.get(f"Variação {item['indexador']}", 0.0))
                                msg_metodo = "YTD (Fallback)"

                        st.write(f"**Método Forecast:** {msg_metodo}")
                        st.code(f"Variação Projetada = {var:.4%}")
                        st.success(f"PROJEÇÃO = {p_ant:.4f} * {(1+var):.4f} = R$ {p_ant * (1+var):.4f}")

                    elif tipo_calculo == 'louca':
                        p_ant = item['preco_anterior_num']
                        ipc = get_ind(ind_atual, 'IPC China')
                        if abs(ipc) > 1: ipc /= 100
                        vd_padrao = get_ind(ind_atual, 'Dólar')
                        
                        data_compra = item.get('data_preco_anterior')
                        msg_ipc = "Mês Isolado"
                        msg_dolar = "Não calculado"
                        fator_dolar = 1.0

                        if pd.notna(data_compra) and not df_pool_hibrido.empty:
                            try:
                                dt_obj = pd.to_datetime(data_compra, dayfirst=True)
                                var_ipc_acum = calcular_inflacao_acumulada(df_pool_hibrido, 'IPC China', dt_obj, data_ref_atual)
                                ipc = var_ipc_acum
                                msg_ipc = "Acumulado Real (Juros Compostos)"
                                
                                dolar_base = _buscar_valor_historico_local(df_pool_hibrido, 'Dólar', dt_obj)
                                if dolar_base and dolar_base > 0 and vd_padrao > 0:
                                    fator_dolar = 1 + ((vd_padrao / dolar_base) - 1)
                                    msg_dolar = f"Dinâmico (Dólar Hoje {vd_padrao:.4f} / Base {dolar_base:.4f})"
                            except: pass

                        st.markdown("**Fatores de Correção (Projetado):**")
                        st.code(f"IPC China ({msg_ipc}) = {ipc:.4%} (Fator {1+ipc:.4f})")
                        st.code(f"Dólar ({msg_dolar}) = {fator_dolar-1:.4%} (Fator {fator_dolar:.4f})")
                        final = p_ant * (1 + ipc) * fator_dolar
                        st.markdown("**Cálculo Final:**")
                        st.code(f"{p_ant:.2f} * (1+{ipc:.4f}) * ({fator_dolar:.4f})")
                        st.success(f"PROJEÇÃO = R$ {final:.4f}")

            except Exception as e:
                st.error(f"Erro visualização: {e}")

    # --- CHAMADAS DO AUDITOR ---
    mps = df_work[df_work['principaismp'] != '']['principaismp'].unique()
    if len(mps) > 0:
        st.subheader("🛠️ Auditoria de Commodities")
        for mp in mps:
            ex = df_work[(df_work['principaismp'] == mp) & (df_work['preco_anterior_num'] > 0.01)]
            if not ex.empty: auditar_exemplo(ex.iloc[0], 'commodity')

    idxs = df_work[(df_work['principaismp'] == '') & (df_work['indexador'] != '')]['indexador'].unique()
    if len(idxs) > 0:
        st.subheader("📈 Auditoria de Indexadores (Peças)")
        for idx in idxs:
            ex = df_work[(df_work['indexador'] == idx) & (df_work['principaismp'] == '')]
            if not ex.empty: auditar_exemplo(ex.iloc[0], 'indexador')

    mask_loucas = df_work['codigo'].astype(str).str.startswith('12')
    loucas = df_work[mask_loucas]
    if not loucas.empty:
        st.subheader("🏺 Auditoria de Louças")
        ex = loucas[loucas['preco_anterior_num'] > 0.01]
        if not ex.empty: auditar_exemplo(ex.iloc[0], 'louca')