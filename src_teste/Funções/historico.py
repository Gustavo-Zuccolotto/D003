import pandas as pd
from pathlib import Path

def carregar_historico_saving(caminho_arquivo: Path) -> pd.DataFrame:
    """
    Lê a aba 'historico' do arquivo Excel salvo e normaliza colunas básicas.
    - Converte 'data' para datetime
    - Converte 'saving' para numérico (coerce)
    - Garante a existência de uma coluna de identificação do item 'item_id'
    """
    if not caminho_arquivo or not Path(caminho_arquivo).exists():
        return pd.DataFrame()

    try:
        with pd.ExcelFile(caminho_arquivo) as xls:
            if 'historico' not in xls.sheet_names:
                return pd.DataFrame()
            df = pd.read_excel(xls, sheet_name='historico')
    except Exception:
        return pd.DataFrame()

    # Normalizações
    if 'data' in df.columns:
        df['data'] = pd.to_datetime(df['data'], errors='coerce')
    else:
        return pd.DataFrame()

    if 'saving' in df.columns:
        df['saving'] = pd.to_numeric(df['saving'], errors='coerce')

    if 'codigo' in df.columns:
        df['item_id'] = df['codigo'].astype(str)
    elif 'Material' in df.columns:
        df['item_id'] = df['Material'].astype(str)
    elif 'descricao_item' in df.columns:
        df['item_id'] = df['descricao_item'].astype(str)
    else:
        df['item_id'] = ''

    return df

def ultimo_periodo(df: pd.DataFrame) -> pd.Timestamp | None:
    if df.empty or 'data' not in df.columns:
        return None
    return pd.to_datetime(df['data']).dropna().max()


def carregar_historico_consolidado(ano_atual: int, modo: str) -> pd.DataFrame:
    """
    Carrega o histórico do ano atual e do ano anterior e os consolida em um único DataFrame.
    Isso permite a comparação ano a ano, mesmo no início de um novo ano fiscal.

    Args:
        ano_atual (int): O ano selecionado pelo usuário na interface.
        modo (str): O tipo de saving ('itens' ou 'louças') para construir o nome do arquivo.

    Returns:
        pd.DataFrame: Um DataFrame contendo os dados históricos combinados.
    """
    # Constrói os nomes dos arquivos para o ano atual e o anterior
    nome_base = f"Saving_{modo.replace('ç', 'c')}"
    caminho_arquivo_atual = Path(f"{nome_base}_{ano_atual}.xlsx")
    caminho_arquivo_anterior = Path(f"{nome_base}_{ano_atual - 1}.xlsx")

    print(f"--- DEBUG: Carregando histórico de: {caminho_arquivo_atual.name} ---")
    df_historico_atual = carregar_historico_saving(caminho_arquivo_atual)
    
    print(f"--- DEBUG: Carregando histórico de: {caminho_arquivo_anterior.name} ---")
    df_historico_anterior = carregar_historico_saving(caminho_arquivo_anterior)

    # Concatena os DataFrames. A função concat lida bem com DataFrames vazios.
    df_consolidado = pd.concat([df_historico_anterior, df_historico_atual], ignore_index=True)

    # Garante a ordenação e remove duplicatas para manter a integridade dos dados
    if not df_consolidado.empty and 'data' in df_consolidado.columns:
        df_consolidado.sort_values(by='data', inplace=True)
        # Se um mesmo item na mesma data existir em ambos os arquivos, mantém o mais recente
        df_consolidado.drop_duplicates(subset=['data', 'item_id'], keep='last', inplace=True)

    print(f"--- DEBUG: Histórico consolidado carregado. Shape: {df_consolidado.shape} ---")
    return df_consolidado