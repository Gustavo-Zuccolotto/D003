import pandas as pd
import streamlit as st
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
import datetime
import os
import numpy as np



def ler_aba_como_df(caminho_planilha, nome_aba):
    """
    Lê uma aba do arquivo Excel Local/SharePoint.
    AGORA COM DEBUG DE ABAS DISPONÍVEIS.
    """
    if not os.path.exists(str(caminho_planilha)):
        print(f"❌ [ERRO DE ARQUIVO] O arquivo não foi encontrado no caminho: {caminho_planilha}")
        return pd.DataFrame()

    try:
        # Tenta ler o arquivo Excel (apenas para listar as abas primeiro se der erro)
        wb = load_workbook(caminho_planilha, read_only=True)
        abas_existentes = wb.sheetnames
        wb.close()

        if nome_aba not in abas_existentes:
            print(f"\n⚠️ [ERRO DE ABA] A aba '{nome_aba}' NÃO existe no arquivo!")
            print(f"   📂 Abas encontradas: {abas_existentes}")
            print(f"   👉 Verifique se há acentos (Conversão vs Conversao) ou espaços extras.\n")
            return pd.DataFrame()

        # Se a aba existe, lê os dados
        df = pd.read_excel(
            caminho_planilha, 
            sheet_name=nome_aba, 
            dtype=str, 
            keep_default_na=False,
            engine='openpyxl'
        )
        
        df.columns = df.columns.astype(str).str.strip()
        return df

    except Exception as e:
        print(f"❌ Erro crítico ao ler '{nome_aba}': {str(e)}")
        return pd.DataFrame()

def _formatar_planilha_pos_salvamento(caminho_arquivo: Path, abas_para_formatar: list):
    """
    Aplica formatação visual no Excel (R$ e %).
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
                # Garante que headers sejam tratados como string para o mapa
                header_map = {str(col_name).strip(): i + 1 for i, col_name in enumerate(headers) if col_name}

                for col_name in cols_currency:
                    if col_name in header_map:
                        col_idx = header_map[col_name]
                        col_letter = get_column_letter(col_idx)
                        for row in range(2, worksheet.max_row + 1):
                            worksheet[f"{col_letter}{row}"].number_format = currency_format

                for col_name in cols_percent:
                    if col_name in header_map:
                        col_idx = header_map[col_name]
                        col_letter = get_column_letter(col_idx)
                        for row in range(2, worksheet.max_row + 1):
                            worksheet[f"{col_letter}{row}"].number_format = percent_format

        workbook.save(caminho_arquivo)
        print(f"Formatos aplicados com sucesso em {caminho_arquivo.name}")

    except Exception as e:
        print(f"Aviso: Não foi possível aplicar a formatação pós-salvamento. Erro: {e}")

def carregar_dados(arquivo):
    if arquivo is None: return pd.DataFrame()
    try:
        dados = pd.read_excel(arquivo, dtype={'Material': str}, keep_default_na=False)
        return dados
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo principal: {str(e)}")


def carregar_planilha_conversao(planilha):
    """Lê a aba 'Conversao'."""
    COL_MATERIAL_RAW = "Material"
    COL_UNIDADE_DE_RAW = "Unidade de medida do pedido"
    COL_FATOR_RAW = "Conversão na unidade de medida básica"
    
    COL_MATERIAL_FINAL = "Material"
    COL_UNIDADE_DE_FINAL = "De: Unidade"
    COL_FATOR_FINAL = "Para: Qtd."

    try:
        df_conversao = ler_aba_como_df(planilha, "Conversao")
        
        if df_conversao.empty:
            return {}

        # 1. Tratamento do Material (Remove zeros a esquerda e espaços)
        df_conversao[COL_MATERIAL_FINAL] = (
            df_conversao[COL_MATERIAL_RAW]
            .astype(str)
            .str.extract(r'\((\d+)\)')[0]
            .fillna(df_conversao[COL_MATERIAL_RAW])
            .str.strip()
            .str.lstrip('0')
        )
        
        # 2. Tratamento do Fator
        df_conversao[COL_FATOR_FINAL] = pd.to_numeric(
            df_conversao[COL_FATOR_RAW].astype(str).str.replace(',', '.'), 
            errors='coerce'
        )
        
        # Tenta pegar sigla entre parenteses ex: "Rolo (RL)" -> "RL"
        # Se não tiver parenteses, usa o texto todo ex: "M2" -> "M2"
        df_conversao[COL_UNIDADE_DE_FINAL] = (
            df_conversao[COL_UNIDADE_DE_RAW]
            .astype(str)
            .str.extract(r'\((.*?)\)')[0]  # Pega conteúdo dentro dos parenteses
            .fillna(df_conversao[COL_UNIDADE_DE_RAW]) # Se não achar parenteses, usa o original
            .str.strip()
            .str.upper()
        )

        df_conversao.dropna(subset=[COL_MATERIAL_FINAL, COL_FATOR_FINAL, COL_UNIDADE_DE_FINAL], inplace=True)

        df_final = df_conversao[[COL_MATERIAL_FINAL, COL_UNIDADE_DE_FINAL, COL_FATOR_FINAL]].copy()

        mapa_dicionario = pd.Series(
            df_final[COL_FATOR_FINAL].values,
            index=pd.MultiIndex.from_frame(df_final[[COL_MATERIAL_FINAL, COL_UNIDADE_DE_FINAL]])
        ).to_dict()
            
        print(f"[DEBUG] Mapa de conversão carregado: {len(mapa_dicionario)} regras.")

        # --- 🕵️‍♂️ DEBUG FORENSE ESPECÍFICO PARA O SEU ERRO ---
        item_alvo = "10051652000"
        print(f"\n{'='*40}")
        print(f"🔍 INVESTIGAÇÃO DO ITEM: {item_alvo}")
        print(f"{'='*40}")
        
        encontrou_algum = False
        for (mat, und), fator in mapa_dicionario.items():
            # Verifica se o material está na chave (mesmo que com sujeira)
            if item_alvo in str(mat):
                print(f"✅ REGISTRO ENCONTRADO NA MEMÓRIA:")
                print(f"   • Material (Chave): '{mat}'")
                print(f"   • Unidade  (Chave): '{und}' <--- VERIFIQUE ESPAÇOS AQUI")
                print(f"   • Fator           : {fator}")
                print(f"   • Tamanho Unidade : {len(und)} caracteres")
                encontrou_algum = True
        
        if not encontrou_algum:
            print(f"❌ O item {item_alvo} NÃO existe no dicionário final de conversão.")
            print("   Possíveis causas: Coluna Material está vazia ou não foi lida corretamente.")
        
        print(f"{'='*40}\n")
        # -------------------------------------------------------

        return mapa_dicionario
        
    except Exception as e:
        raise IOError(f"Erro ao processar aba Conversao: {e}")

def carregar_dados_compras_ano_anterior(planilha, ano_anterior):
    """Lê a aba 'Ref_Compras'."""
    nome_aba = "Ref_Compras"
    
    try:
        dados_compras = ler_aba_como_df(planilha, nome_aba)
        dados_compras.columns = dados_compras.columns.astype(str).str.strip()
        
        print(f"\n---> [DIAGNOSTICO] Lendo aba '{nome_aba}'...")
        
        if 'Código' in dados_compras.columns and 'Preço Médio' in dados_compras.columns:
            cols = ['Código', 'Preço Médio']
            col_data = next((c for c in dados_compras.columns if 'data' in c.lower()), None)
            
            if not col_data and len(dados_compras.columns) >= 4:
                col_data = dados_compras.columns[3]
                print(f"---> [AVISO] Nome 'Data' não encontrado. Usando col índice 3: '{col_data}'")

            if col_data:
                cols.append(col_data)
            
            dados_compras = dados_compras[cols].copy()
            dados_compras['Código'] = dados_compras['Código'].astype(str)
            
            dados_compras['Preço Médio'] = pd.to_numeric(
                dados_compras['Preço Médio'].astype(str).str.replace(',', '.'), 
                errors='coerce'
            )
            
            if col_data:
                # --- CORREÇÃO AQUI: dayfirst=False ---
                # Se o Excel manda "11/01/2024" querendo dizer Novembro, então é formato US (Mês Primeiro).
                # dayfirst=False força o Python a ler como Mês/Dia/Ano.
                dados_compras[col_data] = pd.to_datetime(dados_compras[col_data], dayfirst=True, errors='coerce')
                
                dados_compras = dados_compras.rename(columns={col_data: 'data_preco_anterior'})

            dados_compras = dados_compras.dropna(subset=['Código', 'Preço Médio'])
            
            if 'data_preco_anterior' in dados_compras.columns:
                dados_compras = dados_compras.sort_values('data_preco_anterior', ascending=False)
            
            dados_compras = dados_compras.drop_duplicates(subset=['Código'])
            dados_compras = dados_compras.rename(columns={'Preço Médio': 'preco_anterior'})
            
            return dados_compras
        else:
            return pd.DataFrame()
            
    except Exception as e:
        print(f"---> [ERRO FATAL] Falha em carregar_dados_compras_ano_anterior: {e}")
        return pd.DataFrame()


def carregar_inputs_manuais(planilha, ano):
    """
    Lê a aba 'Inputs_Itens' e AGORA TAMBÉM a aba 'Inputs_Anuais'.
    """
    try:
        # 1. Carrega Inputs dos Itens (Lógica Original Mantida)
        inputs_itens = ler_aba_como_df(planilha, "Inputs_Itens")
        inputs_itens.columns = inputs_itens.columns.astype(str).str.strip()
        
        if 'codigo' in inputs_itens.columns:
            inputs_itens['codigo'] = inputs_itens['codigo'].astype(str).str.strip().str.replace(r'\D+', '', regex=True).str.lstrip('0')
        
        cols_novas = ['taxa_internacao', 'mo', 'pf', 'frete', 'premio']
        cols_meses = [c for c in inputs_itens.columns if c.lower() in ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']]
        cols_numericas = ['mercado_perc', 'numero_dias'] + cols_novas + cols_meses
        
        def limpar_numero(valor):
            if pd.isna(valor) or str(valor).strip() == '': return 0.0
            s = str(valor).strip().replace('%', '').replace('R$', '')
            if ',' in s:
                s = s.replace('.', '') # Tira ponto de milhar
                s = s.replace(',', '.') # Troca vírgula decimal por ponto
            try:
                return float(s)
            except:
                return 0.0

        for col in cols_numericas:
            if col in inputs_itens.columns:
                inputs_itens[col] = inputs_itens[col].apply(limpar_numero)

        # -----------------------------------------------------------
        # 2. MUDANÇA AQUI: Carrega 'Inputs_Anuais' para pegar o PIS/COFINS
        # -----------------------------------------------------------
        inputs_fixos = pd.DataFrame()
        try:
            df_anuais = ler_aba_como_df(planilha, "Inputs_Anuais")
            if not df_anuais.empty and 'ano' in df_anuais.columns:
                # Converte o ano para garantir o filtro
                df_anuais['ano'] = pd.to_numeric(df_anuais['ano'], errors='coerce').fillna(0).astype(int)
                
                # Filtra apenas o ano selecionado
                inputs_fixos = df_anuais[df_anuais['ano'] == int(ano)].copy()
                
                # Limpa a coluna de conversão se ela existir
                if 'Conversao_pis_cofins' in inputs_fixos.columns:
                    inputs_fixos['Conversao_pis_cofins'] = inputs_fixos['Conversao_pis_cofins'].apply(limpar_numero)
            
            print(f"[DEBUG] Inputs Anuais carregados para o ano {ano}. Linhas: {len(inputs_fixos)}")

        except Exception as e:
            print(f"Erro ao ler Inputs_Anuais dentro da função: {e}")
            # Se der erro, segue com dataframe vazio para não quebrar
            inputs_fixos = pd.DataFrame() 

        # -----------------------------------------------------------
        
        return inputs_fixos, inputs_itens

    except Exception as e:
        raise IOError(f"Erro ao ler Inputs Manuais: {str(e)}")

def carregar_referencia_itens(planilha):
    """Lê a aba 'Ref_Itens'."""
    try:
        referencia = ler_aba_como_df(planilha, "Ref_Itens")
        # CORREÇÃO: Assegura string nos cabeçalhos
        referencia.columns = referencia.columns.astype(str).str.strip().str.lower().str.replace(r'[^a-z0-9_]', '', regex=True)
        return referencia
    except Exception as e:
        raise IOError(f"Erro ao ler Ref_Itens: {str(e)}")

def carregar_historico_indicadores(caminho_arquivo: Path):
    if not caminho_arquivo.exists(): return pd.DataFrame()
    try:
        with pd.ExcelFile(caminho_arquivo) as xls:
            if "indicadores" in xls.sheet_names:
                return pd.read_excel(xls, sheet_name="indicadores")
            return pd.DataFrame()
    except Exception:
        return pd.DataFrame()

def salvar_relatorio_excel_completo(
    caminho_arquivo: Path, 
    df_resultado_mes: pd.DataFrame, 
    nome_aba_mes: str,
    df_historico_indicadores: pd.DataFrame
):
    """Salva o relatório final."""
    try:
        dados_existentes = {}
        if caminho_arquivo.exists():
            with pd.ExcelFile(caminho_arquivo) as xls:
                for sheet_name in xls.sheet_names:
                    dados_existentes[sheet_name] = pd.read_excel(xls, sheet_name=sheet_name)
        
        df_historico_saving = dados_existentes.get('historico', pd.DataFrame())
        
        if not df_historico_saving.empty:
            cols_to_numeric = ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']
            for col in cols_to_numeric:
                if col in df_historico_saving.columns:
                    df_historico_saving[col] = pd.to_numeric(df_historico_saving[col], errors='coerce')

        df_resultado_mes_clean = df_resultado_mes.copy()
        for col in ['valor_liquido_total', 'preco_sem_imposto', 'ref_merc', 'preco_anterior', 'saving', 'saving_perc']:
             if col in df_resultado_mes_clean.columns:
                 df_resultado_mes_clean[col] = pd.to_numeric(df_resultado_mes_clean[col], errors='coerce')
        
        if not df_resultado_mes_clean.empty:
            periodo_atual = pd.to_datetime(df_resultado_mes_clean['data']).iloc[0].to_period('M')
            if not df_historico_saving.empty and 'data' in df_historico_saving.columns:
                df_historico_saving = df_historico_saving.dropna(subset=['data'])
                df_historico_saving['data'] = pd.to_datetime(df_historico_saving['data'])
                df_historico_saving = df_historico_saving[df_historico_saving['data'].dt.to_period('M') != periodo_atual]

        df_historico_final = pd.concat([df_historico_saving, df_resultado_mes_clean], ignore_index=True)
        
        if not df_historico_final.empty and 'data' in df_historico_final.columns:
            df_historico_final['data'] = pd.to_datetime(df_historico_final['data'], errors='coerce')
            df_historico_final.dropna(subset=['data'], inplace=True)
            df_historico_final = df_historico_final.sort_values(by='data', ascending=True)

        dados_existentes[nome_aba_mes] = df_resultado_mes_clean
        dados_existentes['historico'] = df_historico_final
        dados_existentes['indicadores'] = df_historico_indicadores

        with pd.ExcelWriter(caminho_arquivo, engine='openpyxl', datetime_format='YYYY-MM-DD') as writer:
            for sheet_name, df_sheet in dados_existentes.items():
                df_sheet.to_excel(writer, sheet_name=sheet_name, index=False)
        
        abas_a_formatar = list(dados_existentes.keys())
        _formatar_planilha_pos_salvamento(caminho_arquivo, abas_a_formatar)

        return df_historico_final
        
    except Exception as e:
        raise IOError(f"Erro ao salvar o relatório completo: {e}")

def atualizar_historico_global(df_novo_mes: pd.DataFrame, modo: str):
    """Salva no histórico global (arquivo separado)."""
    nome_arquivo = f"Historico_Global_{modo.replace('ç', 'c').capitalize()}.xlsx"
    caminho_arquivo = Path(nome_arquivo)
    df_historico_global = pd.DataFrame()

    if caminho_arquivo.exists():
        try:
            df_historico_global = pd.read_excel(caminho_arquivo)
            if 'data' in df_historico_global.columns:
                df_historico_global['data'] = pd.to_datetime(df_historico_global['data'], errors='coerce')
        except Exception as e:
            print(f"Erro ao ler histórico global: {e}")
            df_historico_global = pd.DataFrame()

    df_novo_limpo = df_novo_mes.copy()
    if 'data' in df_novo_limpo.columns:
        df_novo_limpo['data'] = pd.to_datetime(df_novo_limpo['data'], errors='coerce')

    if not df_novo_limpo.empty and not df_historico_global.empty:
        periodo_atual = df_novo_limpo['data'].iloc[0].to_period('M')
        df_historico_global = df_historico_global[df_historico_global['data'].dt.to_period('M') != periodo_atual]

    df_final = pd.concat([df_historico_global, df_novo_limpo], ignore_index=True)
    
    if not df_final.empty:
        df_final = df_final.sort_values(by='data', ascending=True)

    try:
        df_final.to_excel(caminho_arquivo, index=False)
        print(f"Histórico Global atualizado: {caminho_arquivo}")
    except Exception as e:
        raise IOError(f"Erro ao salvar Histórico Global: {e}")

    return df_final

def gerar_base_compras_novo_ano(df_historico_completo: pd.DataFrame):
    """
    Gera Ref_Compras com lógica estatística (Média Saneada / Desvio Padrão).
    MUDANÇA: Agora utiliza a coluna 'preco_sem_imposto' como base do cálculo,
    refletindo os ajustes de PIS/COFINS e Despesas de Importação.
    """
    print("--- Gerando Base de Compras (Base: Preço Sem Imposto) ---")
    
    if df_historico_completo.empty: return pd.DataFrame()

    df_calc = df_historico_completo.copy()
    # Normaliza colunas para minúsculo e sem espaços
    df_calc.columns = df_calc.columns.astype(str).str.strip().str.lower()
    
    if 'material' in df_calc.columns: 
        df_calc = df_calc.rename(columns={'material': 'codigo'})
    
    if 'data' not in df_calc.columns or 'codigo' not in df_calc.columns:
        return pd.DataFrame()

    df_calc['data'] = pd.to_datetime(df_calc['data'], errors='coerce')
    
    # Função auxiliar de limpeza numérica
    def limpar_valor(v):
        try: 
            s = str(v).replace('R$', '').replace(' ', '').strip()
            if ',' in s and '.' in s: s = s.replace('.', '').replace(',', '.') # 1.000,00 -> 1000.00
            elif ',' in s: s = s.replace(',', '.') # 2,5 -> 2.5
            return float(s)
        except: return 0.0
        
    # Garante que as colunas numéricas existam e sejam float
    for col in ['valor_liquido_total', 'quantidade', 'preco_sem_imposto']:
        if col in df_calc.columns:
            df_calc[col] = df_calc[col].apply(limpar_valor)
        else:
            df_calc[col] = 0.0

    # ==========================================================================
    # MUDANÇA PRINCIPAL: DEFINIÇÃO DO PREÇO UNITÁRIO BASE
    # ==========================================================================
    # Tenta usar 'preco_sem_imposto' primeiro.
    # Se for 0 ou nulo (dados legados), usa o cálculo tradicional (Liq / Qtd).
    
    df_calc['preco_unit'] = df_calc['preco_sem_imposto']
    
    # Fallback: Onde não tem preco_sem_imposto, calcula na hora
    mask_sem_preco = (df_calc['preco_unit'] <= 0) | (df_calc['preco_unit'].isna())
    
    df_calc.loc[mask_sem_preco, 'preco_unit'] = np.where(
        df_calc.loc[mask_sem_preco, 'quantidade'] > 0,
        df_calc.loc[mask_sem_preco, 'valor_liquido_total'] / df_calc.loc[mask_sem_preco, 'quantidade'],
        0
    )
    # ==========================================================================

    # Filtra apenas preços válidos para a estatística
    df_calc = df_calc[df_calc['preco_unit'] > 0].copy()

    hoje = datetime.datetime.now()
    data_12m = hoje - pd.DateOffset(months=12)
    data_24m = hoje - pd.DateOffset(months=24)

    # Filtro inicial de 24 meses para otimizar
    df_24m = df_calc[df_calc['data'] >= data_24m].copy()
    resultados = []
    
    grupos = df_24m.groupby('codigo')
    print(f"Processando estatística para {len(grupos)} itens...")

    for codigo, grupo in grupos:
        try:
            descricao = grupo['descricao_item'].iloc[0] if 'descricao_item' in grupo.columns else "Item"
            preco_selecionado = None
            data_selecionada = None
            
            # Tenta pegar dados dos últimos 12 meses
            grupo_12m = grupo[grupo['data'] >= data_12m].sort_values('data', ascending=False)
            
            if not grupo_12m.empty:
                if len(grupo_12m) == 1:
                    preco_selecionado = grupo_12m['preco_unit'].iloc[0]
                    data_selecionada = grupo_12m['data'].iloc[0]
                else:
                    # Lógica Estatística: Média e Desvio Padrão
                    media = grupo_12m['preco_unit'].mean()
                    desvio = grupo_12m['preco_unit'].std(ddof=0)
                    
                    if desvio == 0:
                        # Se não tem variação, pega o mais recente
                        preco_selecionado = grupo_12m['preco_unit'].iloc[0]
                        data_selecionada = grupo_12m['data'].iloc[0]
                    else:
                        # Filtra Outliers (Média +/- 2 Desvios)
                        limite_sup = media + (2 * desvio)
                        limite_inf = media - (2 * desvio)
                        
                        # Procura o preço mais recente DENTRO do intervalo aceitável
                        for idx, row in grupo_12m.iterrows():
                            preco = row['preco_unit']
                            if limite_inf <= preco <= limite_sup:
                                preco_selecionado = preco
                                data_selecionada = row['data']
                                break
            
            # Fallback: Se não achou nada válido em 12m (ou tudo era outlier), pega o último de 24m
            if preco_selecionado is None:
                grupo_24m_ord = grupo.sort_values('data', ascending=False)
                if not grupo_24m_ord.empty:
                    preco_selecionado = grupo_24m_ord['preco_unit'].iloc[0]
                    data_selecionada = grupo_24m_ord['data'].iloc[0]
            
            if preco_selecionado is not None:
                resultados.append({
                    'Código': codigo,
                    'Descrição': descricao,
                    'Preço Médio': preco_selecionado, # Aqui vai o preço ajustado (Sem Imposto)
                    'Data': data_selecionada.strftime('%d/%m/%Y')
                })
        except: continue

    df_final = pd.DataFrame(resultados)
    
    if not df_final.empty:
        df_final['Preço Médio'] = df_final['Preço Médio'].round(4)
        df_final = df_final[['Código', 'Descrição', 'Preço Médio', 'Data']]
        df_final.sort_values(by='Código', inplace=True)

    print(f"Base gerada: {len(df_final)} itens com preço ajustado.")
    return df_final

def carregar_ref_compradores(planilha):
    """Lê a aba 'Ref_Compradores'."""
    try:
        df = ler_aba_como_df(planilha, "Ref_Compradores")
        if df.empty:
            return pd.DataFrame(columns=["Material", "Categoria", "Comprador"])
            
        if 'Material' in df.columns:
            df['Material'] = (
                df['Material']
                .astype(str)
                .str.strip()
                .str.replace(r'\D+', '', regex=True)
                .str.lstrip('0')
            )
        return df
    except Exception:
        return pd.DataFrame(columns=["Material", "Categoria", "Comprador"])


def carregar_mo_tm(planilha):
    """
    Lê a aba 'MO TM'.
    CORREÇÃO: Limpeza de número inteligente (para não transformar 2.79 em 279).
    """
    try:
        df = ler_aba_como_df(planilha, "MO TM")
        if df.empty:
            return pd.DataFrame(columns=['codigo', 'mo_base_tm'])
        
        # Lógica de cabeçalho na linha 5 (índice 4)
        if len(df) > 5:
            # Ajusta o cabeçalho
            df.columns = df.iloc[4].astype(str).str.strip()
            df = df[5:].copy()
            
            # Pega as colunas pelo índice (3=Material, 7=MO)
            # Certifique-se que no Excel a MO está na coluna H (índice 7)
            df = df.iloc[:, [3, 7]] 
            df.columns = ['codigo', 'mo_base_tm']
            
            # Limpeza do Código
            df['codigo'] = (
                df['codigo']
                .astype(str)
                .str.strip()
                .str.replace(r'\D+', '', regex=True)
                .str.lstrip('0')
            )
            
            # --- LIMPEZA INTELIGENTE DO VALOR MO (Igual ao inputs) ---
            def limpar_mo(val):
                if pd.isna(val) or str(val).strip() == '': return 0.0
                s = str(val).strip().replace('R$', '').replace(' ', '')
                
                # Se tem vírgula, é BR (1.000,00 ou 2,79) -> Tira ponto milhar, troca vírgula
                if ',' in s:
                    s = s.replace('.', '').replace(',', '.')
                
                # Se NÃO tem vírgula (2.79), mantém o ponto!
                try:
                    return float(s)
                except:
                    return 0.0
            # ---------------------------------------------------------

            df['mo_base_tm'] = df['mo_base_tm'].apply(limpar_mo)
            
            return df.drop_duplicates(subset=['codigo'])
            
        return pd.DataFrame(columns=['codigo', 'mo_base_tm'])
        
    except Exception as e:
        print(f"Aviso MO TM: {e}")
        return pd.DataFrame(columns=['codigo', 'mo_base_tm'])