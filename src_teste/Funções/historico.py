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


