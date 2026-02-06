import sqlite3
import pandas as pd
import os

# Nome do seu arquivo de banco de dados
db_file = 'dados_logística_cte (1).db' 

if not os.path.exists(db_file):
    print("ERRO: Arquivo não encontrado.")
else:
    conn = sqlite3.connect(db_file)
    print("Conectado ao banco. Lendo chaves...")

    # 1. Pegar todas as chaves de nota da tabela de Fretes (CTEs)
    # A coluna lá chama 'Chave_NF'
    df_ctes = pd.read_sql("SELECT DISTINCT Chave_NF FROM fato_ctes", conn)
    df_ctes.rename(columns={'Chave_NF': 'CHAVE_UNICA'}, inplace=True)

    # 2. Pegar todas as chaves de nota da tabela Financeira (SAP)
    # A coluna lá chama 'Chave_NFe'
    df_sap = pd.read_sql("SELECT DISTINCT Chave_NFe FROM fato_sap", conn)
    df_sap.rename(columns={'Chave_NFe': 'CHAVE_UNICA'}, inplace=True)

    # 3. Juntar as duas listas (uma embaixo da outra)
    df_dim_notas = pd.concat([df_ctes, df_sap], ignore_index=True)

    # 4. REMOVER DUPLICATAS (O passo mais importante)
    # Agora teremos uma lista onde cada nota aparece só uma vez
    df_dim_notas = df_dim_notas.drop_duplicates().dropna()
    
    # Filtrar chaves vazias ou inválidas (opcional, mas bom pra limpeza)
    df_dim_notas = df_dim_notas[df_dim_notas['CHAVE_UNICA'].str.len() > 10]

    print(f"Total de Notas Únicas encontradas: {len(df_dim_notas)}")

    # 5. Salvar como uma nova tabela 'dim_notas' no banco
    df_dim_notas.to_sql('dim_notas', conn, if_exists='replace', index=False)

    print("SUCESSO! Tabela 'dim_notas' criada.")
    conn.close()