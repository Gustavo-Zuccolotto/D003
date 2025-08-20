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
    Salva tanto o resultado do mês quanto o histórico de indicadores no mesmo arquivo Excel.
    Abordagem simples: lê o arquivo existente, adiciona novos dados, salva tudo de volta.
    """
    print(f"=== SALVANDO RELATÓRIO ===")
    print(f"Arquivo: {caminho_arquivo}")
    print(f"Resultado mês: {len(df_resultado_mes)} linhas")
    print(f"Indicadores: {len(df_historico_indicadores)} linhas")
    
    try:
        # 1. Lê o arquivo existente se ele existir
        dados_existentes = {}
        if caminho_arquivo.exists():
            print("Lendo arquivo existente...")
            with pd.ExcelFile(caminho_arquivo) as xls:
                for sheet_name in xls.sheet_names:
                    dados_existentes[sheet_name] = pd.read_excel(xls, sheet_name=sheet_name)
            print(f"Abas encontradas: {list(dados_existentes.keys())}")
        
        # 2. Adiciona/atualiza os novos dados
        dados_existentes[nome_aba_mes] = df_resultado_mes
        dados_existentes['indicadores'] = df_historico_indicadores
        
        # 3. Salva tudo de volta
        print("Salvando arquivo...")
        with pd.ExcelWriter(caminho_arquivo, engine='openpyxl') as writer:
            for sheet_name, df in dados_existentes.items():
                print(f"Salvando aba '{sheet_name}' com {len(df)} linhas")
                df.to_excel(writer, sheet_name=sheet_name, index=False)
        
        print("✅ Arquivo salvo com sucesso!")
        
    except Exception as e:
        print(f"❌ ERRO: {e}")
        raise IOError(f"Erro ao salvar: {e}")
