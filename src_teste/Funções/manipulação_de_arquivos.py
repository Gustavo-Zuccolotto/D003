import pandas as pd
import streamlit as st
from pathlib import Path
import gspread
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from Funções.processamento_de_dados import calcular_mp_vetorizado
import datetime

def ler_aba_como_df(planilha, nome_aba):
    """
    Lê uma aba do Google Sheets e retorna um DataFrame,
    garantindo que tudo seja lido como string inicialmente para preservar zeros.
    """
    try:
        worksheet = planilha.worksheet(nome_aba)
        # Pega todos os valores como lista de listas (preserva '001' como string se formatado como texto)
        dados = worksheet.get_all_values()
        
        if not dados:
            return pd.DataFrame()

        # A primeira linha é o cabeçalho
        headers = dados[0]
        linhas = dados[1:]

        df = pd.DataFrame(linhas, columns=headers)
        return df
    except gspread.exceptions.WorksheetNotFound:
        st.error(f"Aba '{nome_aba}' não encontrada no Google Sheets.")
        raise
    except Exception as e:
        raise IOError(f"Erro ao ler a aba '{nome_aba}': {str(e)}")

def _formatar_planilha_pos_salvamento(caminho_arquivo: Path, abas_para_formatar: list):
    """
    Abre um arquivo Excel existente e aplica a formatação de moeda e percentual
    nas abas e colunas especificadas. Esta é a Fase 2 do salvamento.
    """
    try:
        workbook = load_workbook(caminho_arquivo)
        
        currency_format = 'R$ #,##0.00'
        percent_format = '0.00%'

        cols_currency = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving']
        cols_percent = ['saving_perc']

        for sheet_name in abas_para_formatar:
            if sheet_name in workbook.sheetnames:
                worksheet = workbook[sheet_name]
                
                headers = [cell.value for cell in worksheet[1]]
                header_map = {col_name: i + 1 for i, col_name in enumerate(headers)}

                for col_name in cols_currency:
                    if col_name in header_map:
                        col_letter = get_column_letter(header_map[col_name])
                        worksheet.column_dimensions[col_letter].number_format = currency_format

                for col_name in cols_percent:
                    if col_name in header_map:
                        col_letter = get_column_letter(header_map[col_name])
                        worksheet.column_dimensions[col_letter].number_format = percent_format

        workbook.save(caminho_arquivo)
        print(f"Formatos aplicados com sucesso em {caminho_arquivo.name}")

    except Exception as e:
        print(f"Aviso: Não foi possível aplicar a formatação pós-salvamento. Erro: {e}")


# @st.cache_data
def carregar_dados(arquivo):
    if arquivo is None: return pd.DataFrame()
    try:
        dados = pd.read_excel(arquivo, dtype={'Material': str}, keep_default_na=False)
        return dados
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo principal: {str(e)}")


# --- FUNÇÃO MODIFICADA ---
# @st.cache_data
# Em: Funções/manipulação_de_arquivos.py

# @st.cache_data # Mantenha comentado por enquanto
# @st.cache_data
def carregar_planilha_conversao(planilha):
    """
    Lê a aba 'Conversao' do Google Sheets.
    Mantém a lógica de extração de código (Regex) caso os dados tenham sido colados brutos.
    """
    # Nomes das colunas esperadas (ajuste se no Sheets estiver diferente)
    COL_MATERIAL_RAW = "Material"
    COL_UNIDADE_DE_RAW = "Unidade de medida do pedido"
    COL_FATOR_RAW = "Conversão na unidade de medida básica"
    
    # Nomes finais
    COL_MATERIAL_FINAL = "Material"
    COL_UNIDADE_DE_FINAL = "De: Unidade"
    COL_FATOR_FINAL = "Para: Qtd."

    try:
        df_conversao = ler_aba_como_df(planilha, "Conversao")
        
        # Validação simples
        if df_conversao.empty:
            return {}

        # 1. Extração e Limpeza (Mantendo sua lógica original de Regex)
        # Garante que tratamos como string antes do regex
        df_conversao[COL_MATERIAL_FINAL] = (
            df_conversao[COL_MATERIAL_RAW]
            .astype(str)
            .str.extract(r'\((\d+)\)')[0]
            .fillna(df_conversao[COL_MATERIAL_RAW]) # Fallback: se não tiver parenteses, usa o valor direto
            .str.strip()
            .str.lstrip('0')
        )
        
        # 2. Converte fator para numérico (substitui vírgula por ponto se necessário)
        df_conversao[COL_FATOR_FINAL] = pd.to_numeric(
            df_conversao[COL_FATOR_RAW].astype(str).str.replace(',', '.'), 
            errors='coerce'
        )
        
        # 3. Unidade
        df_conversao[COL_UNIDADE_DE_FINAL] = (
            df_conversao[COL_UNIDADE_DE_RAW]
            .astype(str)
            .str.strip()
            .str.upper()
        )

        df_conversao.dropna(subset=[COL_MATERIAL_FINAL, COL_FATOR_FINAL, COL_UNIDADE_DE_FINAL], inplace=True)

        df_final = df_conversao[[COL_MATERIAL_FINAL, COL_UNIDADE_DE_FINAL, COL_FATOR_FINAL]].copy()

        mapa_dicionario = pd.Series(
            df_final[COL_FATOR_FINAL].values,
            index=pd.MultiIndex.from_frame(df_final[[COL_MATERIAL_FINAL, COL_UNIDADE_DE_FINAL]])
        ).to_dict()
            
        print(f"[DEBUG] Mapa de conversão carregado do Sheets: {len(mapa_dicionario)} regras.")
        return mapa_dicionario
        
    except Exception as e:
        raise IOError(f"Erro ao processar aba Conversao: {e}")
    
def carregar_dados_compras_ano_anterior(planilha, ano_anterior):
    """
    Lê a aba 'Ref_Compras'.
    Se você costuma ter uma aba por ano (ex: Compras_2024), mude o nome da aba abaixo 
    ou renomeie sua aba no Sheets para apenas 'Ref_Compras'.
    """
    nome_aba = "Ref_Compras" # Ou f"Compras_{ano_anterior}" se preferir dinâmico
    
    try:
        dados_compras = ler_aba_como_df(planilha, nome_aba)
        dados_compras.columns = dados_compras.columns.str.strip()
        
        # Seleção e renomeação igual ao original
        if 'Código' in dados_compras.columns and 'Preço Médio' in dados_compras.columns:
            dados_compras = dados_compras[['Código', 'Preço Médio']].copy()
            dados_compras['Código'] = dados_compras['Código'].astype(str)
            
            # Converter preço para float
            dados_compras['Preço Médio'] = pd.to_numeric(
                dados_compras['Preço Médio'].astype(str).str.replace(',', '.'), 
                errors='coerce'
            )
            
            dados_compras = dados_compras.dropna().drop_duplicates(subset=['Código'])
            dados_compras = dados_compras.rename(columns={'Preço Médio': 'preco_anterior'})
            return dados_compras
        else:
            raise ValueError(f"As colunas 'Código' e 'Preço Médio' não foram encontradas na aba {nome_aba}")
            
    except Exception as e:
        raise IOError(f"Erro ao ler Compras do Sheets: {str(e)}")


# @st.cache_data
# @st.cache_data
def carregar_inputs_manuais(planilha, ano):
    """
    Lê as abas 'Inputs_Fixos' e 'Inputs_Itens' do Sheets.
    O argumento 'ano' é mantido para compatibilidade, mas os dados vêm das abas fixas.
    """
    try:
        # Carrega aba de Itens
        inputs_itens = ler_aba_como_df(planilha, "Inputs_Itens")
        inputs_itens.columns = inputs_itens.columns.str.strip()
        
        # Garante que codigo é string
        if 'codigo' in inputs_itens.columns:
            inputs_itens['codigo'] = inputs_itens['codigo'].astype(str)
        
        # Converte as colunas de valores mensais (jan, fev...) para numérico
        cols_numericas = ['mercado_perc', 'numero_dias'] + [c for c in inputs_itens.columns if c.lower() in ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']]
        for col in cols_numericas:
            if col in inputs_itens.columns:
                inputs_itens[col] = pd.to_numeric(inputs_itens[col].astype(str).str.replace(',', '.'), errors='coerce')

        # Carrega aba de Fixos
        inputs_fixos = ler_aba_como_df(planilha, "Inputs_Fixos")
        # Converte valores dos fixos para float
        for col in inputs_fixos.columns:
            inputs_fixos[col] = pd.to_numeric(inputs_fixos[col].astype(str).str.replace(',', '.'), errors='coerce')

        return inputs_fixos, inputs_itens
    except Exception as e:
        raise IOError(f"Erro ao ler Inputs Manuais do Sheets: {str(e)}")


# @st.cache_data
# @st.cache_data
def carregar_referencia_itens(planilha):
    """
    Lê a aba 'Ref_Itens'.
    """
    try:
        referencia = ler_aba_como_df(planilha, "Ref_Itens")
        # Normaliza nomes das colunas para bater com a lógica antiga (remove caracteres especiais e lower)
        referencia.columns = referencia.columns.str.strip().str.lower().str.replace(r'[^a-z0-9_]', '', regex=True)
        return referencia
    except Exception as e:
        raise IOError(f"Erro ao ler Ref_Itens do Sheets: {str(e)}")
    

def carregar_historico_indicadores(caminho_arquivo: Path):
    if not caminho_arquivo.exists(): return pd.DataFrame()
    try:
        with pd.ExcelFile(caminho_arquivo) as xls:
            if "indicadores" in xls.sheet_names:
                return pd.read_excel(xls, sheet_name="indicadores")
            return pd.DataFrame()
    except Exception:
        return pd.DataFrame()

# Em manipulação_de_arquivos.py

def salvar_relatorio_excel_completo(
    caminho_arquivo: Path, 
    df_resultado_mes: pd.DataFrame, 
    nome_aba_mes: str,
    df_historico_indicadores: pd.DataFrame
):
    """
    Salva o relatório em duas fases: primeiro os dados, depois a formatação.
    Versão corrigida para evitar divisão repetida e lidar melhor com tipos.
    """
    try:
        dados_existentes = {}
        if caminho_arquivo.exists():
            with pd.ExcelFile(caminho_arquivo) as xls:
                for sheet_name in xls.sheet_names:
                    # Lê o histórico garantindo que os dados numéricos sejam preservados
                    dados_existentes[sheet_name] = pd.read_excel(xls, sheet_name=sheet_name)
        
        df_historico_saving = dados_existentes.get('historico', pd.DataFrame())
        
        # Garante que as colunas numéricas no histórico antigo sejam do tipo correto
        if not df_historico_saving.empty:
            cols_to_numeric = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']
            for col in cols_to_numeric:
                if col in df_historico_saving.columns:
                    df_historico_saving[col] = pd.to_numeric(df_historico_saving[col], errors='coerce')

        # Garante que o resultado do mês atual também tenha tipos numéricos corretos
        df_resultado_mes_clean = df_resultado_mes.copy()
        for col in ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']:
             if col in df_resultado_mes_clean.columns:
                 df_resultado_mes_clean[col] = pd.to_numeric(df_resultado_mes_clean[col], errors='coerce')
        
        # Lógica para remover o mês atual do histórico se ele já existir (prevenindo duplicatas)
        if not df_resultado_mes_clean.empty:
            periodo_atual = pd.to_datetime(df_resultado_mes_clean['data']).iloc[0].to_period('M')
            if not df_historico_saving.empty and 'data' in df_historico_saving.columns:
                df_historico_saving = df_historico_saving.dropna(subset=['data'])
                df_historico_saving['data'] = pd.to_datetime(df_historico_saving['data'])
                df_historico_saving = df_historico_saving[df_historico_saving['data'].dt.to_period('M') != periodo_atual]

        # Concatena o histórico limpo com o novo resultado
        df_historico_final = pd.concat([df_historico_saving, df_resultado_mes_clean], ignore_index=True)
        
        # Ordena e limpa o histórico final
        if not df_historico_final.empty and 'data' in df_historico_final.columns:
            df_historico_final['data'] = pd.to_datetime(df_historico_final['data'], errors='coerce')
            df_historico_final.dropna(subset=['data'], inplace=True)
            df_historico_final = df_historico_final.sort_values(by='data', ascending=True)

        # *** AS LINHAS DE DIVISÃO FORAM REMOVIDAS DAQUI ***
        # A formatação de percentual será feita pela função _formatar_planilha_pos_salvamento

        dados_existentes[nome_aba_mes] = df_resultado_mes_clean
        dados_existentes['historico'] = df_historico_final
        dados_existentes['indicadores'] = df_historico_indicadores

        with pd.ExcelWriter(caminho_arquivo, engine='openpyxl', datetime_format='YYYY-MM-DD') as writer:
            for sheet_name, df_sheet in dados_existentes.items():
                df_sheet.to_excel(writer, sheet_name=sheet_name, index=False)
        
        # A formatação visual será aplicada aqui, sem alterar os dados subjacentes novamente
        abas_a_formatar = list(dados_existentes.keys())
        _formatar_planilha_pos_salvamento(caminho_arquivo, abas_a_formatar)

        return df_historico_final # Retorna os dados completos para o PDF
        
    except Exception as e:
        raise IOError(f"Erro ao salvar o relatório completo: {e}")
    
def atualizar_historico_global(df_novo_mes: pd.DataFrame, modo: str):
    nome_arquivo = f"Historico_Global_{modo.replace('ç', 'c').capitalize()}.xlsx"
    caminho_arquivo = Path(nome_arquivo)
    df_historico_global = pd.DataFrame()

    # 1. Tenta carregar o histórico existente
    if caminho_arquivo.exists():
        try:
            df_historico_global = pd.read_excel(caminho_arquivo)
            # Garante tipagem de data
            if 'data' in df_historico_global.columns:
                df_historico_global['data'] = pd.to_datetime(df_historico_global['data'], errors='coerce')
        except Exception as e:
            print(f"Erro ao ler histórico global existente: {e}")
            df_historico_global = pd.DataFrame()

    # 2. Prepara o novo dataframe (garante tipos numéricos)
    df_novo_limpo = df_novo_mes.copy()
    cols_numeric = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']
    for col in cols_numeric:
        if col in df_novo_limpo.columns:
            df_novo_limpo[col] = pd.to_numeric(df_novo_limpo[col], errors='coerce')
    
    if 'data' in df_novo_limpo.columns:
        df_novo_limpo['data'] = pd.to_datetime(df_novo_limpo['data'], errors='coerce')

    if not df_novo_limpo.empty and not df_historico_global.empty:
        periodo_atual = df_novo_limpo['data'].iloc[0].to_period('M')
        # Filtra mantendo apenas o que for DIFERENTE do mês atual
        df_historico_global = df_historico_global[df_historico_global['data'].dt.to_period('M') != periodo_atual]

    # 4. Concatena e Ordena
    df_final = pd.concat([df_historico_global, df_novo_limpo], ignore_index=True)
    
    if not df_final.empty:
        df_final = df_final.sort_values(by='data', ascending=True)

    # 5. Salva o arquivo Global
    try:
        # Salva apenas os dados brutos, sem formatação visual complexa para ser rápido
        df_final.to_excel(caminho_arquivo, index=False)
        print(f"Histórico Global atualizado em: {caminho_arquivo}")
    except Exception as e:
        raise IOError(f"Erro ao salvar Histórico Global: {e}")

    return df_final

# --- Adicione no final do arquivo: Funções/manipulação_de_arquivos.py ---

# Em Funções/manipulação_de_arquivos.py
from datetime import datetime # Certifique-se que está importado no topo

# Em Funções/manipulação_de_arquivos.py
from datetime import datetime
import pandas as pd
import numpy as np

# ... (outras funções) ...

def gerar_base_compras_novo_ano(df_historico_completo: pd.DataFrame):
    """
    Gera a base de Compras usando uma janela móvel dos ÚLTIMOS 24 MESES
    baseada no Historico_Saving_Consolidado.
    A Data será a ÚLTIMA data de compra registrada para aquele item.
    """
    print("--- Gerando Base de Compras (Janela 24 Meses - Última Data) ---")
    
    if df_historico_completo.empty:
        print("Erro: Histórico vazio.")
        return pd.DataFrame()

    df_calc = df_historico_completo.copy()
    
    # 1. Normaliza nomes das colunas
    df_calc.columns = df_calc.columns.str.strip().str.lower()

    # Correção de nome de coluna (Material -> codigo)
    if 'material' in df_calc.columns:
        df_calc = df_calc.rename(columns={'material': 'codigo'})
    
    if 'codigo' not in df_calc.columns:
        print(f"Erro Crítico: Coluna 'codigo' não encontrada. Colunas: {list(df_calc.columns)}")
        return pd.DataFrame()

    # 2. Tratamento de Data e Filtro de 24 Meses
    if 'data' in df_calc.columns:
        df_calc['data'] = pd.to_datetime(df_calc['data'], errors='coerce')
        # Filtra últimos 24 meses
        data_corte = datetime.now() - pd.DateOffset(months=24)
        df_calc = df_calc[df_calc['data'] >= data_corte]
    else:
        print("Erro: Coluna 'Data' não encontrada.")
        return pd.DataFrame()

    # Função de limpeza de valores (R$ 1.200,00 -> 1200.00)
    def limpar_valor_ptbr(valor):
        if pd.isna(valor): return 0.0
        s = str(valor).strip()
        s = s.replace('R$', '').replace(' ', '')
        if ',' in s and '.' in s: s = s.replace('.', '').replace(',', '.')
        elif ',' in s: s = s.replace(',', '.')
        try: return float(s)
        except: return 0.0

    cols_calc = ['valor_liquido_total', 'quantidade']
    for col in cols_calc:
        if col in df_calc.columns:
            df_calc[col] = df_calc[col].apply(limpar_valor_ptbr)

    # Remove itens sem quantidade ou inválidos
    df_valido = df_calc[df_calc['quantidade'] > 0].copy()
    
    if df_valido.empty:
        print("Aviso: Nenhum dado válido encontrado.")
        return pd.DataFrame()

    # 3. Agrupamento (Média Ponderada + Última Data)
    # AQUI ESTÁ A MÁGICA: 'data': 'max' pega a data mais recente do grupo
    df_agrupado = df_valido.groupby('codigo', as_index=False).agg({
        'descricao_item': 'first',
        'valor_liquido_total': 'sum',
        'quantidade': 'sum',
        'data': 'max' 
    })

    # 4. Cálculo do Preço Médio
    df_agrupado['preco_medio'] = df_agrupado['valor_liquido_total'] / df_agrupado['quantidade']
    
    # 5. Formatação Final
    df_final = df_agrupado.rename(columns={
        'codigo': 'Código',
        'descricao_item': 'Descrição',
        'preco_medio': 'Preço Médio',
        'data': 'Data'
    })
    
    # Formata a data para string PT-BR (dd/mm/aaaa) para ficar bonito no Excel
    if 'Data' in df_final.columns:
        df_final['Data'] = df_final['Data'].dt.strftime('%d/%m/%Y')
    
    # Seleciona e Arredonda
    cols_finais = ['Código', 'Descrição', 'Preço Médio', 'Data']
    
    # Garante que só colunas existentes sejam selecionadas
    cols_existentes = [c for c in cols_finais if c in df_final.columns]
    df_final = df_final[cols_existentes]
    
    if 'Preço Médio' in df_final.columns:
        df_final['Preço Médio'] = df_final['Preço Médio'].round(4)
    
    df_final.sort_values(by='Código', inplace=True)
    
    print(f"Base gerada com sucesso: {len(df_final)} itens.")
    return df_final

# @st.cache_data
def carregar_ref_compradores(planilha):
    """
    Lê a aba 'Ref_Compradores' do Google Sheets.
    Esperado: Colunas [Material, Categoria, Comprador]
    """
    try:
        df = ler_aba_como_df(planilha, "Ref_Compradores")
        
        # Se a aba não existir ou estiver vazia, cria um padrão para teste com a NOVA ESTRUTURA
        if df.empty:
            dados_teste = {
                "Material": ["10001001000", "10001002000", "10001011000"],
                "Categoria": ["05-POLYMERS", "05-POLYMERS", "01-COMMODITIES"],
                "Comprador": ["DM2", "DM2", "DM1"]
            }
            df = pd.DataFrame(dados_teste)
            
        # Normalização CRÍTICA para bater com o processamento principal:
        # 1. Garante string
        # 2. Remove espaços
        # 3. Remove caracteres não numéricos
        # 4. Remove zeros à esquerda (lstrip '0')
        if 'Material' in df.columns:
            df['Material'] = (
                df['Material']
                .astype(str)
                .str.strip()
                .str.replace(r'\D+', '', regex=True)
                .str.lstrip('0')
            )
            
        return df
    except Exception as e:
        # Retorna dataframe vazio com as colunas certas para não quebrar o código
        return pd.DataFrame(columns=["Material", "Categoria", "Comprador"])
    

def calcular_ref_mercado_vetorizado(df: pd.DataFrame, ind_atual: pd.Series, ind_anterior: pd.Series, inputs_fixos: pd.DataFrame) -> pd.DataFrame:
    try:
        pct_frete_aquisicao = inputs_fixos['frete_aquisicao_perc'].iloc[0]
        pct_perda_fusao = inputs_fixos['perda_fusao_perc'].iloc[0]
        premio_metal = inputs_fixos['premio_metal'].iloc[0]
        acrescimo_mo_fixo = inputs_fixos['mo'].iloc[0] # O % que vai em cima da MO da tabela

        tbf_estimada = ind_atual.get('TBF Estimada', 0.0)
        df['preco_anterior'] = df['preco_anterior'].fillna(0)
        df['mercado_perc'] = df['mercado_perc'].fillna(1.0) # Agora vindo dos meses como multiplicador
        df['numero_dias'] = df['numero_dias'].fillna(30)
        
        condicao_tem_mp = df['principaismp'].notna() & (df['principaismp'] != "")
        
        # 1. Cálculos de MP
        mp_atual = calcular_mp_vetorizado(df, ind_atual, premio_metal)
        mp_anterior = calcular_mp_vetorizado(df, ind_anterior, premio_metal) 
        
        # 2. NOVA LÓGICA MDO: (Valor da Tabela MO TM) * (1 + % Fixos)
        df['mo_base_tm'] = df['mo_base_tm'].fillna(0.0)
        mdo_final = df['mo_base_tm'] * (1 + acrescimo_mo_fixo)
        
        # 3. Outros componentes
        frete = mp_anterior * pct_frete_aquisicao 
        perda_fusao_valor = mp_anterior * pct_perda_fusao
        
        tbf_decimal = tbf_estimada / 100 if pd.notna(tbf_estimada) else 0.0
        fator_tempo = df['numero_dias'] / 30.0
        taxa_composta = (1 + tbf_decimal) ** fator_tempo - 1
        taxa_financeira_valor = (mp_anterior + perda_fusao_valor + mdo_final) * taxa_composta
        
        # 4. Ref Merc Final
        ref_merc_com_mp = (mp_atual + frete + taxa_financeira_valor + mdo_final + perda_fusao_valor) * df['mercado_perc']
        
        # --- DEBUG VISUAL PARA O ITEM ESPECÍFICO ---
        item_debug = '10001024000'
        if item_debug in df['codigo'].values:
            idx = df[df['codigo'] == item_debug].index[0]
            with st.expander(f"🔍 DEBUG DETALHADO: Cálculo Ref. Merc - Item {item_debug}", expanded=True):
                col_a, col_b = st.columns(2)
                with col_a:
                    st.write("**Composição do Custo (R$/kg):**")
                    st.write(f"- MP Atual (LME): R$ {mp_atual[idx]:.4f}")
                    st.write(f"- Frete ({pct_frete_aquisicao*100:.2f}%): R$ {frete[idx]:.4f}")
                    st.write(f"- Perda Fusão ({pct_perda_fusao*100:.2f}%): R$ {perda_fusao_valor[idx]:.4f}")
                    st.write(f"- MDO Final: R$ {mdo_final[idx]:.4f} *(Base {df['mo_base_tm'][idx]:.2f} + {acrescimo_mo_fixo*100:.1f}%)*")
                    st.write(f"- Taxa Financ. ({tbf_estimada}%): R$ {taxa_financeira_valor[idx]:.4f}")
                with col_b:
                    st.write("**Ajuste e Resultado:**")
                    st.write(f"- Soma das Parcelas: R$ {(mp_atual[idx] + frete[idx] + taxa_financeira_valor[idx] + mdo_final[idx] + perda_fusao_valor[idx]):.4f}")
                    st.write(f"- Multiplicador Mercado: {df['mercado_perc'][idx]:.4f}")
                    st.info(f"**REF. MERCADO FINAL: R$ {ref_merc_com_mp[idx]:.4f}**")

        # Fallback para itens sem MP
        variacao_map = {idx.replace('Variação ', ''): val for idx, val in ind_atual.items() if isinstance(idx, str) and idx.startswith('Variação ') and pd.notna(val)} 
        variacao_aplicada = df['indexador'].map(variacao_map).fillna(0)
        ref_merc_sem_mp = df['preco_anterior'] * (1 + variacao_aplicada)

        df['ref_merc'] = np.where(condicao_tem_mp, ref_merc_com_mp, ref_merc_sem_mp)
        return df
    except Exception as e:
        raise e
    
# @st.cache_data
def carregar_mo_tm(planilha):
    """
    Lê a aba 'MO TM' e extrai o Material (coluna 4) e a MO (coluna 8).
    """
    try:
        df = ler_aba_como_df(planilha, "MO TM")
        if df.empty:
            return pd.DataFrame(columns=['codigo', 'mo_base_tm'])
        
        # Localiza o cabeçalho real (geralmente linha 5)
        # Vamos assumir que os dados começam após a palavra 'Item' na primeira coluna
        df.columns = df.iloc[4] # Seta cabeçalho pela linha 5
        df = df[5:].copy() # Dados começam da linha 6 em diante
        
        # Filtra apenas as colunas Material e MO
        # Usamos o índice das colunas caso os nomes variem: Material(3), MO(7) - base 0
        df = df.iloc[:, [3, 7]] 
        df.columns = ['codigo', 'mo_base_tm']
        
        # Limpeza Crítica
        df['codigo'] = df['codigo'].astype(str).str.strip().str.replace(r'\D+', '', regex=True).str.lstrip('0')
        
        # Limpa o valor da MO (tira R$, troca vírgula por ponto)
        df['mo_base_tm'] = df['mo_base_tm'].astype(str).str.replace('R$', '', regex=False).str.replace('.', '', regex=False).str.replace(',', '.', regex=False).str.strip()
        df['mo_base_tm'] = pd.to_numeric(df['mo_base_tm'], errors='coerce').fillna(0.0)
        
        return df.drop_duplicates(subset=['codigo'])
    except Exception as e:
        print(f"Aviso: Não foi possível processar MO TM ({e}). Usando MDO zero.")
        return pd.DataFrame(columns=['codigo', 'mo_base_tm'])