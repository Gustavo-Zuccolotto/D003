import pandas as pd
import numpy as np
from pathlib import Path

def gerar_compras_loucas(ano_alvo=2024):
    """
    Gera o arquivo de Compras APENAS para LOUÇAS, 
    usando a MÉDIA PONDERADA dos meses 10, 11 e 12 (Q4).
    """
    # Nome do arquivo de origem (Histórico de Louças)
    arquivo_origem = f"Saving_loucas_{ano_alvo}.xlsx"
    # Nome do arquivo de saída (Para você identificar fácil)
    arquivo_saida = f"Compras_{ano_alvo}_Loucas.xlsx"
    
    print(f"--- Gerando base PONDERADA para LOUÇAS | Ano: {ano_alvo} (Q4) ---")
    
    # 1. Carregar Arquivo
    if not Path(arquivo_origem).exists():
        print(f"❌ Erro: Arquivo '{arquivo_origem}' não encontrado.")
        print("Certifique-se de ter processado e salvado o Saving de Louças no App primeiro.")
        return

    try:
        # Lê a aba 'historico'
        df = pd.read_excel(arquivo_origem, sheet_name='historico')
    except Exception as e:
        print(f"❌ Erro ao ler o Excel: {e}")
        return

    # 2. Tratamento de Dados
    if 'data' not in df.columns:
        print("❌ Erro: Coluna 'data' não encontrada.")
        return

    df['data'] = pd.to_datetime(df['data'], errors='coerce')
    
    # Garante que as colunas de cálculo são números
    cols_num = ['valor_liquido_total', 'quantidade']
    for col in cols_num:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        else:
            print(f"❌ Erro: Coluna '{col}' não encontrada.")
            return

    # Normaliza código (remove .0 se houver)
    if 'codigo' in df.columns:
        df['codigo'] = df['codigo'].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)

    # 3. Filtros (Apenas Q4: Outubro, Novembro, Dezembro)
    meses_q4 = [10, 11, 12]
    mask_periodo = (df['data'].dt.year == ano_alvo) & (df['data'].dt.month.isin(meses_q4))
    mask_qtd = df['quantidade'] > 0 # Evita divisão por zero
    
    df_filtrado = df[mask_periodo & mask_qtd].copy()
    
    if df_filtrado.empty:
        print(f"⚠️ AVISO: Nenhum registro de compra de louças encontrado no Q4 de {ano_alvo}.")
        return

    print(f"✅ Registros de louças no Q4: {len(df_filtrado)}")

    # 4. Cálculo da Média Ponderada
    # Agrupa por código e soma os totais
    df_agrupado = df_filtrado.groupby('codigo', as_index=False).agg({
        'descricao_item': 'first',      # Pega a primeira descrição
        'valor_liquido_total': 'sum',   # Soma todo o valor gasto no trimestre
        'quantidade': 'sum'             # Soma toda a quantidade comprada no trimestre
    })

    # Fórmula: Preço Médio = Total Gasto / Total Comprado
    df_agrupado['Preço Médio'] = df_agrupado['valor_liquido_total'] / df_agrupado['quantidade']

    # 5. Formatação Final
    df_final = df_agrupado.rename(columns={
        'codigo': 'Código',
        'descricao_item': 'Descrição'
    })

    # Seleciona apenas as colunas padrão do arquivo de Compras
    df_final = df_final[['Código', 'Descrição', 'Preço Médio']]

    # Arredonda para 4 casas decimais
    df_final['Preço Médio'] = df_final['Preço Médio'].round(4)

    # 6. Salvar
    df_final.to_excel(arquivo_saida, index=False)
    
    print(f"🚀 Sucesso! Arquivo gerado: '{arquivo_saida}'")
    print(f"   - Total de Itens: {len(df_final)}")

# --- EXECUÇÃO ---
if __name__ == "__main__":
    # Gera apenas para o ano desejado
    gerar_compras_loucas(2024)