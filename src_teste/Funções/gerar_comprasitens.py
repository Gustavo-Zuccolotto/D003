import pandas as pd
import numpy as np
from pathlib import Path

def gerar_arquivo_compras_ponderado_q4(ano_alvo=2024, modo="itens"):
    """
    Gera o arquivo Compras_{ano}.xlsx usando a MÉDIA PONDERADA dos meses 10, 11 e 12.
    Fórmula: Soma(Valor Total) / Soma(Quantidade Total)
    """
    # Define o nome do arquivo de entrada com base no modo
    arquivo_origem = f"Saving_{modo}_{ano_alvo}.xlsx"
    
    print(f"--- Iniciando geração de base PONDERADA para {ano_alvo} (Q4) ---")
    print(f"Lendo arquivo: {arquivo_origem}")
    
    # 1. Carregar
    if not Path(arquivo_origem).exists():
        print(f"Erro: Arquivo {arquivo_origem} não encontrado. Rode o App e salve o histórico primeiro.")
        return

    try:
        df = pd.read_excel(arquivo_origem, sheet_name='historico')
    except Exception as e:
        print(f"Erro ao ler: {e}")
        return

    # 2. Tratamento
    df['data'] = pd.to_datetime(df['data'], errors='coerce')
    
    # Garante numéricos
    cols_num = ['valor_liquido_total', 'quantidade']
    for col in cols_num:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            
    # Normaliza código
    if 'codigo' in df.columns:
        df['codigo'] = df['codigo'].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)

    # 3. Filtros (Apenas Q4 do Ano Alvo)
    meses_q4 = [10, 11, 12]
    mask_periodo = (df['data'].dt.year == ano_alvo) & (df['data'].dt.month.isin(meses_q4))
    
    # Filtra apenas onde houve compra (quantidade > 0) para evitar divisão por zero
    mask_qtd = df['quantidade'] > 0
    
    df_filtrado = df[mask_periodo & mask_qtd].copy()
    
    if df_filtrado.empty:
        print(f"AVISO: Nenhum registro válido encontrado para o Q4 de {ano_alvo}.")
        return

    print(f"Registros encontrados no Q4: {len(df_filtrado)}")

    # 4. Agrupamento e Cálculo Ponderado
    # Agrupamos por código e somamos os valores e as quantidades
    df_agrupado = df_filtrado.groupby('codigo', as_index=False).agg({
        'descricao_item': 'first',         # Mantém a descrição
        'valor_liquido_total': 'sum',      # Soma todo o dinheiro gasto
        'quantidade': 'sum'                # Soma toda a quantidade comprada
    })

    # Aplica a fórmula da Média Ponderada
    df_agrupado['preco_medio_ponderado'] = df_agrupado['valor_liquido_total'] / df_agrupado['quantidade']

    # 5. Formatação Final para o Arquivo de Compras
    df_final = df_agrupado.rename(columns={
        'codigo': 'Código',
        'descricao_item': 'Descrição',
        'preco_medio_ponderado': 'Preço Médio' # Nome exigido pelo sistema
    })

    # Seleciona apenas as colunas necessárias
    df_final = df_final[['Código', 'Descrição', 'Preço Médio']]

    # Arredonda para 4 casas (precisão melhor para saving)
    df_final['Preço Médio'] = df_final['Preço Médio'].round(4)

    # 6. Salvar
    # Gera um nome de arquivo específico para não sobrescrever o antigo sem querer, 
    # ou use f"Compras_{ano_alvo}.xlsx" se quiser o oficial direto.
    nome_arquivo = f"Compras_{ano_alvo}_Ponderado.xlsx" 
    # Se quiser sobrescrever o oficial para uso direto: 
    # nome_arquivo = f"Compras_{ano_alvo}.xlsx"
    
    df_final.to_excel(nome_arquivo, index=False)
    
    print(f"Sucesso! Arquivo '{nome_arquivo}' gerado com {len(df_final)} itens.")
    print("Amostra:")
    print(df_final.head())

# --- CONFIGURAÇÃO ---
if __name__ == "__main__":
    # Gere para ITENS
    gerar_arquivo_compras_ponderado_q4(2024, "itens")
    
    # Se quiser gerar para LOUÇAS também, descomente a linha abaixo:
    # gerar_arquivo_compras_ponderado_q4(2024, "loucas")