import pandas as pd
import streamlit as st
from pathlib import Path

@st.cache_data
def carregar_dados(arquivo):
    """Carrega dados de um arquivo Excel carregado pelo usuário."""
    if arquivo is None: return pd.DataFrame()
    try:
        dados = pd.read_excel(arquivo, dtype={'Material': str}, keep_default_na=False)
        for col in ['Material', 'Centro', 'Valor líquido', 'Quantidade']:
            if col not in dados.columns:
                raise ValueError(f"Coluna obrigatória não encontrada no arquivo principal: '{col}'")
        return dados
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo principal: {str(e)}")

@st.cache_data
def carregar_inputs_manuais(ano: int):
    """Carrega os inputs manuais de uma pasta específica baseada no ano."""
    base_path = Path("./Inputs_Manuais")
    file_path = base_path / f"Inputs_Manuais_{ano}.xlsx"

    if not file_path.exists():
        raise FileNotFoundError(f"Arquivo de inputs manuais não encontrado: {file_path}")
    try:
        xls = pd.ExcelFile(file_path)
        if "Itens" not in xls.sheet_names: raise ValueError(f"Aba 'Itens' não encontrada em {file_path.name}.")
        inputs_itens = pd.read_excel(xls, sheet_name="Itens")
        inputs_itens.columns = inputs_itens.columns.str.strip()
        inputs_itens['codigo'] = inputs_itens['codigo'].astype(str)
        if "Fixos" not in xls.sheet_names: raise ValueError(f"Aba 'Fixos' não encontrada em {file_path.name}.")
        inputs_fixos = pd.read_excel(xls, sheet_name='Fixos')
        return inputs_fixos, inputs_itens
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de inputs manuais '{file_path.name}': {str(e)}")

@st.cache_data
def carregar_referencia_itens(ref_file_path: Path):
    """Carrega e prepara o arquivo de referência para Itens."""
    if not ref_file_path or not ref_file_path.exists():
        raise FileNotFoundError(f"Arquivo de referência de Itens não encontrado: {ref_file_path}")
    try:
        referencia = pd.read_excel(ref_file_path, dtype=str)
        referencia.columns = referencia.columns.str.strip().str.lower().str.replace('[^a-z0-9_]', '', regex=True)
        if 'codigo' not in referencia.columns:
            raise ValueError("Coluna 'codigo' não encontrada no arquivo de referência de Itens.")
        return referencia
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de referência de Itens: {str(e)}")

@st.cache_data
def carregar_dados_compras_ano_anterior(ano_anterior: int):
    """
    Carrega e prepara o arquivo de compras do ano anterior de forma robusta.
    """
    base_path = Path("./Compras")
    file_path = base_path / f"Compras_{ano_anterior}.xlsx"

    if not file_path.exists():
        raise FileNotFoundError(f"Arquivo de compras do ano anterior não encontrado: {file_path}")
    try:
        xls = pd.ExcelFile(file_path)
        if not xls.sheet_names:
            raise ValueError(f"Nenhuma aba encontrada no arquivo '{file_path.name}'.")
        
        # --- CORREÇÃO 1: LER A COLUNA 'CÓDIGO' COMO TEXTO ---
        # O parâmetro dtype={'Código': str} força a leitura correta.
        dados_compras = pd.read_excel(
            file_path, 
            sheet_name=xls.sheet_names[0], 
            dtype={'Código': str},
            decimal=','
        )

        # --- CORREÇÃO 2: REMOVER ESPAÇOS INVISÍVEIS DOS NOMES DAS COLUNAS ---
        # O comando .str.strip() remove espaços em branco do início e do fim.
        dados_compras.columns = dados_compras.columns.str.strip()
        
        # Agora a verificação de segurança vai funcionar corretamente
        if 'Código' not in dados_compras.columns or 'Preço Médio' not in dados_compras.columns:
            raise ValueError(f"Colunas 'Código' ou 'Preço Médio' não encontradas em '{file_path.name}' após a limpeza. Verifique o arquivo.")
        
        # O resto da função continua, selecionando e renomeando as colunas limpas
        dados_compras = dados_compras[['Código', 'Preço Médio']].copy().dropna().drop_duplicates(subset=['Código'])
        dados_compras = dados_compras.rename(columns={'Preço Médio': 'preco_anterior'})
        
        return dados_compras
        
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de compras '{file_path.name}': {str(e)}")

    
# Funções/manipulacao_de_arquivos.py

@st.cache_data
def carregar_historico_indicadores(caminho_arquivo: Path):
    """
    Carrega o histórico de indicadores da aba 'indicadores' de um arquivo Excel.
    Retorna DataFrame vazio se não existir.
    """
    if not caminho_arquivo.exists():
        print("Arquivo não existe, retornando DataFrame vazio")
        return pd.DataFrame()
    
    try:
        with pd.ExcelFile(caminho_arquivo) as xls:
            if "indicadores" in xls.sheet_names:
                df = pd.read_excel(xls, sheet_name="indicadores")
                print(f"Caminho do arquivo: {caminho_arquivo}")
                print("Print do histórico de indicadores")
                print(df)
                print(f"Histórico carregado: {len(df)} registros")
                return df
            else:
                print("Aba 'indicadores' não encontrada")
                return pd.DataFrame()
    except Exception as e:
        print(f"Erro ao ler histórico: {e}")
        return pd.DataFrame()

def salvar_relatorio_excel_completo(
    caminho_arquivo: Path, 
    df_resultado_mes: pd.DataFrame, 
    nome_aba_mes: str,
    df_historico_indicadores: pd.DataFrame
):
    """
    Salva o relatório completo em Excel, gerenciando a aba do mês, 
    a aba de indicadores e uma nova aba 'historico' com os resultados de saving consolidados.
    """
    print("=== INICIANDO SALVAMENTO COM HISTÓRICO ===")
    
    try:
        # 1. LÊ O ARQUIVO EXISTENTE PARA PRESERVAR OUTRAS ABAS
        dados_existentes = {}
        if caminho_arquivo.exists():
            print(f"Lendo arquivo existente: {caminho_arquivo}")
            with pd.ExcelFile(caminho_arquivo) as xls:
                for sheet_name in xls.sheet_names:
                    # Evita erro de parsing se a data já estiver formatada
                    try:
                        dados_existentes[sheet_name] = pd.read_excel(xls, sheet_name=sheet_name)
                    except ValueError:
                        dados_existentes[sheet_name] = pd.read_excel(xls, sheet_name=sheet_name, engine='openpyxl')
        
        # 2. ATUALIZA A ABA ESPECÍFICA DO MÊS (COMPORTAMENTO PADRÃO)
        dados_existentes[nome_aba_mes] = df_resultado_mes
        
        # 3. ATUALIZA A ABA DE INDICADORES (COMPORTAMENTO PADRÃO)
        dados_existentes['indicadores'] = df_historico_indicadores
        
        # --- 4. LÓGICA NOVA: CRIAR E ATUALIZAR A ABA 'historico' ---
        print("Atualizando a aba 'historico' de saving...")
        
        # Pega o histórico de saving que já existe ou cria um DataFrame vazio
        df_historico_saving = dados_existentes.get('historico', pd.DataFrame())
        
        # Garante que as colunas de data sejam do tipo datetime para comparação
        df_resultado_mes_copy = df_resultado_mes.copy()
        df_resultado_mes_copy['data'] = pd.to_datetime(df_resultado_mes_copy['data'])
        if not df_historico_saving.empty and 'data' in df_historico_saving.columns:
            df_historico_saving['data'] = pd.to_datetime(df_historico_saving['data'], errors='coerce')
            df_historico_saving.dropna(subset=['data'], inplace=True) # Remove linhas onde a data é inválida

        # Identifica o período (Ano-Mês) dos novos dados a serem adicionados
        if not df_resultado_mes_copy.empty:
            periodo_atual = df_resultado_mes_copy['data'].iloc[0].to_period('M')
            print(f"Período atual a ser atualizado: {periodo_atual}")

            # REMOVE os dados do mesmo período do histórico antigo para evitar duplicatas
            if not df_historico_saving.empty:
                registros_antigos = len(df_historico_saving)
                df_historico_saving = df_historico_saving[df_historico_saving['data'].dt.to_period('M') != periodo_atual]
                print(f"Removidos {registros_antigos - len(df_historico_saving)} registros antigos do período {periodo_atual}.")
        
        # COMBINA o histórico antigo (já limpo) com os novos dados do mês
        df_historico_final = pd.concat([df_historico_saving, df_resultado_mes_copy], ignore_index=True)
        
        # ORDENA o DataFrame final pela coluna 'data' em ordem cronológica
        df_historico_final = df_historico_final.sort_values(by='data', ascending=True)
        print(f"Histórico de saving finalizado com {len(df_historico_final)} registros.")

        # Coloca o histórico de saving atualizado de volta no dicionário para salvar
        dados_existentes['historico'] = df_historico_final
        
        # 5. SALVA TODAS AS ABAS DE VOLTA NO ARQUIVO EXCEL
        print("Salvando todas as abas no arquivo Excel...")
        with pd.ExcelWriter(caminho_arquivo, engine='openpyxl', datetime_format='YYYY-MM-DD') as writer:
            for sheet_name, df_sheet in dados_existentes.items():
                df_sheet.to_excel(writer, sheet_name=sheet_name, index=False)
        
        print("✅ Arquivo salvo com sucesso!")
        
    except Exception as e:
        print(f"❌ ERRO ao salvar relatório com histórico: {e}")
        raise IOError(f"Erro ao salvar o relatório completo: {e}")
