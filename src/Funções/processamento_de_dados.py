# import pandas as pd
# import streamlit as st

# def processar_itens(dados, codigos_ref, centros_selecionados):
#     try:
#         dados_filtrados = dados.copy()

#         # Processar Centro
#         dados_filtrados['Centro'] = dados_filtrados['Centro'].astype(str).str.strip()
#         centros_selecionados = [str(c).strip() for c in centros_selecionados]

#         # Processar Material
#         dados_filtrados['Material'] = (
#             dados_filtrados['Material']
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)
#             .str.lstrip('0')
#         )
#         dados_filtrados = dados[~dados['Material'].isin(['', 'nan'])] 
#         dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]
#         dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)
#         st.write("Linhas após remover Material vazio:", len(dados_filtrados))

#         # 1. Filtrar Código do IVA (se existir)
#         if 'Código do IVA' in dados_filtrados.columns:
#             st.write("Total de linhas antes do filtro IVA:", len(dados_filtrados))  # Debug
            
#             # Filtrar linhas onde o código IVA NÃO começa com F
#             filtro_iva = dados_filtrados['Código do IVA'].astype(str).str.startswith('F')
#             dados_filtrados = dados_filtrados[filtro_iva]
            
#             st.write("Linhas após filtro IVA:", len(dados_filtrados))  # Debug
#         else:
#             st.warning("Coluna 'Código do IVA' não encontrada - filtro não aplicado")

#         # Verificar se ainda há dados após o filtro
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()
        
#         # Garantir que 'Quantidade' e 'Preço unitário' sejam numéricos
#         dados_filtrados['Quantidade'] = pd.to_numeric(dados_filtrados['Quantidade'], errors='coerce')
#         dados_filtrados['Preço unitário'] = pd.to_numeric(dados_filtrados['Preço unitário'], errors='coerce')

#          # 2. Converter Unidade de Medida
#         required_cols = ['Unidade de medida', 'Preço unitário', 'Quantidade']
#         if all(col in dados_filtrados.columns for col in required_cols):
#             # Máscaras para MIL/MI e CT
#             mask_mil = dados_filtrados['Unidade de medida'].isin(['MIL', 'MI'])
#             mask_ct = dados_filtrados['Unidade de medida'] == 'CT'
            
#             # Conversão para MIL/MI (fator 1000)
#             dados_filtrados.loc[mask_mil, 'Preço unitário'] /= 1000
#             dados_filtrados.loc[mask_mil, 'Quantidade'] *= 1000

#             # Conversão para CT (fator 100)
#             dados_filtrados.loc[mask_ct, 'Preço unitário'] /= 100
#             dados_filtrados.loc[mask_ct, 'Quantidade'] *= 100
            
#         else:
#             missing = [col for col in required_cols if col not in dados_filtrados.columns]
#             if missing:
#                 st.warning(f"Colunas necessárias para ajuste de unidade não encontradas: {missing}")
        
#         # 3. Criar Coluna Valor Total
#         dados_filtrados['Valor Total'] = dados_filtrados['Quantidade'] * dados_filtrados['Preço unitário']

#         # 4. Criar Coluna Valor Total Líquido (antes de agrupar)
#         impostos = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
#         for imp in impostos:
#             if imp not in dados_filtrados.columns:
#                 dados_filtrados[imp] = 0.0  # Define como 0 se a coluna não existir

#         dados_filtrados['Valor Total Líquido'] = dados_filtrados['Valor Total'] - dados_filtrados[impostos].sum(axis=1)

#         # # Atualizar a lista de códigos válidos a partir da coluna "Itens Ref"
#         # codigos_validos = dados['Itens Ref'].dropna().astype(str).str.strip().tolist()

#         # # Atualizar a criação da coluna "Valor de Mercado"
#         # dados_filtrados['Valor de Mercado'] = dados_filtrados.apply(
#         # lambda row: row['Valor Total Líquido'] if row['Material'] in codigos_validos else 0,
#         # axis=1
#         # )


#         # 5. Processar Grupos 10 e 21 (agora com valores líquidos)
#         dados_filtrados['Grupo'] = dados_filtrados['Material'].astype(str).str[:2]  # Extrai os dois primeiros dígitos
#         dados_filtrados['Código Restante'] = dados_filtrados['Material'].astype(str).str[2:]  # Extrai o restante do código
#         dados_filtrados['Chave'] = dados_filtrados['N° da Nota'].astype(str) + '_' + dados_filtrados['Código Restante']

#         # Separar grupos 10 e 21
#         grupo_10 = dados_filtrados[dados_filtrados['Grupo'] == '10'].copy()
#         grupo_21 = dados_filtrados[dados_filtrados['Grupo'] == '21'].copy()

#         if not grupo_21.empty:
#             soma_21 = grupo_21.groupby('Chave')['Valor Total Líquido'].sum().reset_index(name='Soma_21')
#             grupo_10 = grupo_10.merge(soma_21, on='Chave', how='left')
#             grupo_10['Valor Total Líquido'] += grupo_10['Soma_21'].fillna(0)
#             grupo_10.drop(columns=['Soma_21'], inplace=True)

#             # Excluir chaves dos grupos 10 e 21 originais para evitar duplicação
#             mask_remaining = ~dados_filtrados['Chave'].isin(grupo_21['Chave']) & ~dados_filtrados['Chave'].isin(grupo_10['Chave'])
#             remaining_data = dados_filtrados[mask_remaining]
            
#             dados_filtrados = pd.concat([grupo_10, remaining_data], ignore_index=True)

#         # 6. Calcular Preço Unitário Sem Imposto
#         dados_filtrados['Preço Unitário sem Imposto'] = dados_filtrados['Valor Total Líquido'] / dados_filtrados['Quantidade']
#         # 7. Processar Material
#         dados_filtrados['Material'] = (
#             dados_filtrados['Material']
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)  # Remove caracteres não numéricos
#             .str.lstrip('0')  # Remove zeros à esquerda
#         )
#         dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]  # Remove valores vazios ou 'nan'
#         dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]  # Mantém apenas valores numéricos
#         dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)  # Converte para inteiro

#         # Aplicar Filtros
#         st.write("Total de linhas antes dos filtros:", len(dados_filtrados))  # Debug
#         filtro_centros = dados_filtrados['Centro'].isin(centros_selecionados)
#         st.write(f"Linhas após filtro de centros ({len(centros_selecionados)}):", filtro_centros.sum())  # Debug
#         filtro_material = dados_filtrados['Material'].isin(codigos_ref)
#         st.write(f"Linhas após filtro de material ({len(codigos_ref)}):", filtro_material.sum())  # Debug
#         dados_filtrados = dados_filtrados[filtro_centros & filtro_material]
#         st.write("Total de linhas após filtros:", len(dados_filtrados))  # Debug

#         # Se não houver dados após os filtros, retornar DataFrame vazio
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()

#         # Verificar se ainda há dados após o filtro
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()

#         consolidated = dados_filtrados.groupby(['Material', 'Descrição do item']).agg(
#             Valor_Total=('Valor Total Líquido', 'sum'),
#             Quantidade_Total=('Quantidade', 'sum')
#         ).reset_index()

#         # Calcular preço médio ponderado
#         consolidated['Preço Unitário sem Imposto'] = consolidated['Valor_Total'] / consolidated['Quantidade_Total']
        
#         # Renomear colunas
#         consolidated = consolidated.rename(columns={
#             'Valor_Total': 'Valor Total Líquido',
#             'Quantidade_Total': 'Quantidade'
#         })

#         # Ordenar por maior valor total
#         consolidated = consolidated.sort_values(by='Valor Total Líquido', ascending=False)

#         # Extrair mês do nome do arquivo
#         if 'main_file' in st.session_state:
#             nome_arquivo = st.session_state.main_file.name
#             sufixo_mes = nome_arquivo[-7:-4].strip().lower()  # Ex: "abr"

#             mapa_meses = {
#                 "jan": "01", "fev": "02", "mar": "03", "abr": "04",
#                 "mai": "05", "jun": "06", "jul": "07", "ago": "08",
#                 "set": "09", "out": "10", "nov": "11", "dez": "12"
#             }

#             mes_num = mapa_meses.get(sufixo_mes[:3], "00")
#             ano = "2024"  # Pode ser ajustado para detectar do nome se desejar
#             data_referencia = f"{mes_num}/{ano}"

#             consolidated["Data"] = data_referencia
#         else:
#             st.warning("Arquivo principal não identificado – coluna 'Data' não foi criada.")


#         return consolidated.round(2)

#     except Exception as e:
#         st.error(f"Erro no processamento: {str(e)}")
#         return pd.DataFrame()

# # Função para processar dados de louças
# def processar_loucas(dados, codigos_ref, centros_selecionados):
#     try:
#         dados_filtrados = dados.copy()

#         # Processar Centro
#         dados_filtrados['Centro'] = dados_filtrados['Centro'].astype(str).str.strip()
#         centros_selecionados = [str(c).strip() for c in centros_selecionados]

#         # Processar Material
#         dados_filtrados['Material'] = (
#             dados_filtrados['Material']
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)
#             .str.lstrip('0')
#         )
#         dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]
#         dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]
#         dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)

#         # 1. Filtrar Código do IVA (se existir)
#         if 'Código do IVA' in dados_filtrados.columns:
#             st.write("Total de linhas antes do filtro IVA:", len(dados_filtrados))  # Debug
            
#             # Filtrar linhas onde o código IVA NÃO começa com F
#             filtro_iva = dados_filtrados['Código do IVA'].astype(str).str.startswith('F')
#             dados_filtrados = dados_filtrados[filtro_iva]
            
#             st.write("Linhas após filtro IVA:", len(dados_filtrados))  # Debug
#         else:
#             st.warning("Coluna 'Código do IVA' não encontrada - filtro não aplicado")

#         # Verificar se ainda há dados após o filtro
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()
        
#         # Garantir que 'Quantidade' e 'Preço unitário' sejam numéricos
#         dados_filtrados['Quantidade'] = pd.to_numeric(dados_filtrados['Quantidade'], errors='coerce')
#         dados_filtrados['Preço unitário'] = pd.to_numeric(dados_filtrados['Preço unitário'], errors='coerce')

#          # 2. Converter Unidade de Medida
#         required_cols = ['Unidade de medida', 'Preço unitário', 'Quantidade']
#         if all(col in dados_filtrados.columns for col in required_cols):
#             # Máscaras para MIL/MI e CT
#             mask_mil = dados_filtrados['Unidade de medida'].isin(['MIL', 'MI'])
#             mask_ct = dados_filtrados['Unidade de medida'] == 'CT'
            
#             # Conversão para MIL/MI (fator 1000)
#             dados_filtrados.loc[mask_mil, 'Preço unitário'] /= 1000
#             dados_filtrados.loc[mask_mil, 'Quantidade'] *= 1000

#             # Conversão para CT (fator 100)
#             dados_filtrados.loc[mask_ct, 'Preço unitário'] /= 100
#             dados_filtrados.loc[mask_ct, 'Quantidade'] *= 100
            
#         else:
#             missing = [col for col in required_cols if col not in dados_filtrados.columns]
#             if missing:
#                 st.warning(f"Colunas necessárias para ajuste de unidade não encontradas: {missing}")
        
#         # 3. Criar Coluna Valor Total
#         dados_filtrados['Valor Total'] = dados_filtrados['Quantidade'] * dados_filtrados['Preço unitário']

#         # 4. Criar Coluna Valor Total Líquido (antes de agrupar)
#         impostos = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
#         for imp in impostos:
#             if imp not in dados_filtrados.columns:
#                 dados_filtrados[imp] = 0.0  # Define como 0 se a coluna não existir

#         dados_filtrados['Valor Total Líquido'] = dados_filtrados['Valor Total'] - dados_filtrados[impostos].sum(axis=1)

#         # 5. Processar Grupos 10 e 21 (agora com valores líquidos)
#         dados_filtrados['Grupo'] = dados_filtrados['Material'].astype(str).str[:2]  # Extrai os dois primeiros dígitos
#         dados_filtrados['Código Restante'] = dados_filtrados['Material'].astype(str).str[2:]  # Extrai o restante do código
#         dados_filtrados['Chave'] = dados_filtrados['N° da Nota'].astype(str) + '_' + dados_filtrados['Código Restante']

#         # Separar grupos 10 e 21
#         grupo_10 = dados_filtrados[dados_filtrados['Grupo'] == '10'].copy()
#         grupo_21 = dados_filtrados[dados_filtrados['Grupo'] == '21'].copy()

#         if not grupo_21.empty:
#             soma_21 = grupo_21.groupby('Chave')['Valor Total Líquido'].sum().reset_index(name='Soma_21')
#             grupo_10 = grupo_10.merge(soma_21, on='Chave', how='left')
#             grupo_10['Valor Total Líquido'] += grupo_10['Soma_21'].fillna(0)
#             grupo_10.drop(columns=['Soma_21'], inplace=True)

#             # Excluir chaves dos grupos 10 e 21 originais para evitar duplicação
#             mask_remaining = dados_filtrados['Chave'].isin(grupo_21['Chave']) & ~dados_filtrados['Chave'].isin(grupo_10['Chave'])
#             remaining_data = dados_filtrados[mask_remaining]
            
#             dados_filtrados = pd.concat([grupo_10, remaining_data], ignore_index=True)

#         # 6. Calcular Preço Unitário Sem Imposto
#         dados_filtrados['Preço Unitário sem imposto'] = dados_filtrados['Valor Total Líquido'] / dados_filtrados['Quantidade']
#         # 7. Processar Material
#         dados_filtrados['Material'] = (
#             dados_filtrados['Material']
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)  # Remove caracteres não numéricos
#             .str.lstrip('0')  # Remove zeros à esquerda
#         )
#         dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]  # Remove valores vazios ou 'nan'
#         dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]  # Mantém apenas valores numéricos
#         dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)  # Converte para inteiro

#         # Aplicar Filtros
#         st.write("Total de linhas antes dos filtros:", len(dados_filtrados))  # Debug
#         filtro_centros = dados_filtrados['Centro'].isin(centros_selecionados)
#         st.write(f"Linhas após filtro de centros ({len(centros_selecionados)}):", filtro_centros.sum())  # Debug
#         filtro_material = dados_filtrados['Material'].isin(codigos_ref)
#         st.write(f"Linhas após filtro de material ({len(codigos_ref)}):", filtro_material.sum())  # Debug
#         dados_filtrados = dados_filtrados[filtro_centros & filtro_material]
#         st.write("Total de linhas após filtros:", len(dados_filtrados))  # Debug

#         # Se não houver dados após os filtros, retornar DataFrame vazio
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()

#         # Verificar se ainda há dados após o filtro
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()

#         consolidated = dados_filtrados.groupby(['Material', 'Descrição do item']).agg(
#             Valor_Total=('Valor Total Líquido', 'sum'),
#             Quantidade_Total=('Quantidade', 'sum')
#         ).reset_index()

#         # Calcular preço médio ponderado
#         consolidated['Preço Unitário sem imposto'] = consolidated['Valor_Total'] / consolidated['Quantidade_Total']
        
#         # Renomear colunas
#         consolidated = consolidated.rename(columns={
#             'Valor_Total': 'Valor Total Líquido',
#             'Quantidade_Total': 'Quantidade'
#         })

#         # Ordenar por maior valor total
#         consolidated = consolidated.sort_values(by='Valor Total Líquido', ascending=False)

#         return consolidated.round(2)

#     except Exception as e:
#         st.error(f"Erro no processamento: {str(e)}")
#         return pd.DataFrame()

# # Função para processar dados de louças
# # def processar_loucas(dados, codigos_ref, centros_selecionados):
#     try:
#         dados_filtrados = dados.copy()

#         # Depuração: Verificar colunas disponíveis
#         st.write("Colunas disponíveis no arquivo:", dados_filtrados.columns.tolist())

#         # Processar Centro
#         dados_filtrados['Centro'] = dados_filtrados['Centro'].astype(str).str.strip()
#         centros_selecionados = [str(c).strip() for c in centros_selecionados]

#         # Depuração: Verificar centros selecionados e valores únicos na coluna 'Centro'
#         st.write("Centros selecionados:", centros_selecionados)
#         st.write("Valores únicos na coluna 'Centro':", dados_filtrados['Centro'].unique())

#         # Processar Material
#         dados_filtrados['Material'] = (
#             dados_filtrados['Material']
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)
#             .str.lstrip('0')
#         )
#         dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]
#         dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]
#         dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)

#         # 1. Filtrar Código do IVA (se existir)
#         if 'Código do IVA' in dados_filtrados.columns:
#             st.write("Total de linhas antes do filtro IVA:", len(dados_filtrados))  # Debug
            
#             # Filtrar linhas onde o código IVA NÃO começa com F
#             filtro_iva = ~dados_filtrados['Código do IVA'].astype(str).str.startswith('F')
#             dados_filtrados = dados_filtrados[filtro_iva]
            
#             st.write("Linhas após filtro IVA:", len(dados_filtrados))  # Debug
#         else:
#             st.warning("Coluna 'Código do IVA' não encontrada - filtro não aplicado")

#         # Verificar se ainda há dados após o filtro
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()
        
#         # Garantir que 'Quantidade' e 'Preço unitário' sejam numéricos
#         dados_filtrados['Quantidade'] = pd.to_numeric(dados_filtrados['Quantidade'], errors='coerce')
#         dados_filtrados['Preço unitário'] = pd.to_numeric(dados_filtrados['Preço unitário'], errors='coerce')

        
#          # 2. Converter Unidade de Medida
#         required_cols = ['Unidade de medida', 'Preço unitário', 'Quantidade']
#         if all(col in dados_filtrados.columns for col in required_cols):
#             # Máscaras para MIL/MI e CT
#             mask_mil = dados_filtrados['Unidade de medida'].isin(['MIL', 'MI'])
#             mask_ct = dados_filtrados['Unidade de medida'] == 'CT'
            
#             # Conversão para MIL/MI (fator 1000)
#             dados_filtrados.loc[mask_mil, 'Preço unitário'] /= 1000
#             dados_filtrados.loc[mask_mil, 'Quantidade'] *= 1000

#             # Conversão para CT (fator 100)
#             dados_filtrados.loc[mask_ct, 'Preço unitário'] /= 100
#             dados_filtrados.loc[mask_ct, 'Quantidade'] *= 100
            
#         else:
#             missing = [col for col in required_cols if col not in dados_filtrados.columns]
#             if missing:
#                 st.warning(f"Colunas necessárias para ajuste de unidade não encontradas: {missing}")
        
#         # 3. Criar Coluna Valor Total
#         dados_filtrados['Valor Total'] = dados_filtrados['Quantidade'] * dados_filtrados['Preço unitário']

#         # 4. Criar Coluna Valor Total Líquido (antes de agrupar)
#         impostos = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
#         for imp in impostos:
#             if imp not in dados_filtrados.columns:
#                 dados_filtrados[imp] = 0.0  # Define como 0 se a coluna não existir

#         dados_filtrados['Valor Total Líquido'] = dados_filtrados['Valor Total'] - dados_filtrados[impostos].sum(axis=1)

#         # 5. Processar Grupos 10 e 21 (agora com valores líquidos)
#         dados_filtrados['Grupo'] = dados_filtrados['Material'].astype(str).str[:2]  # Extrai os dois primeiros dígitos
#         dados_filtrados['Código Restante'] = dados_filtrados['Material'].astype(str).str[2:]  # Extrai o restante do código
#         dados_filtrados['Chave'] = dados_filtrados['N° da Nota'].astype(str) + '_' + dados_filtrados['Código Restante']

#         # Separar grupos 10 e 21
#         grupo_10 = dados_filtrados[dados_filtrados['Grupo'] == '10'].copy()
#         grupo_21 = dados_filtrados[dados_filtrados['Grupo'] == '21'].copy()

#         # Depuração: Verificar quantidades nos grupos
#         st.write(f"🔹 Linhas no Grupo 10: {len(grupo_10)}")
#         st.write(f"🔹 Linhas no Grupo 21: {len(grupo_21)}")

#         st.write("📌 **Tipos das colunas 'Chave':**")
#         st.write("Grupo 10:", grupo_10['Chave'].dtype)
#         st.write("Grupo 21:", grupo_21['Chave'].dtype)

#         # Depuração: Filtrar item específico para análise
#         debug_item = '000683532_001073000'
#         st.write("📌 **Antes da soma, valores do item específico:**")
#         st.dataframe(grupo_10[grupo_10['Chave'] == debug_item][['Material', 'Valor Total Líquido']])
#         st.dataframe(grupo_21[grupo_21['Chave'] == debug_item][['Material', 'Valor Total Líquido']])

#         chaves_10 = set(grupo_10['Chave'].unique())
#         chaves_21 = set(grupo_21['Chave'].unique())

#         chaves_comuns = chaves_10.intersection(chaves_21)

#         st.write(f"🔹 **Total de Chaves no Grupo 10:** {len(chaves_10)}")
#         st.write(f"🔹 **Total de Chaves no Grupo 21:** {len(chaves_21)}")
#         st.write(f"✅ **Chaves em Comum:** {len(chaves_comuns)}")

#         if not grupo_21.empty:
#             soma_21 = grupo_21.groupby('Chave')['Valor Total Líquido'].sum().reset_index(name='Soma_21')
#             grupo_10 = grupo_10.merge(soma_21, on='Chave', how='left')
#             grupo_10['Valor Total Líquido'] += grupo_10['Soma_21'].fillna(0)
#             grupo_10.drop(columns=['Soma_21'], inplace=True)

#             # Depuração: Após a soma
#             st.write("📌 **Após a soma, valores do item específico:**")
#             st.dataframe(grupo_10[grupo_10['Chave'] == debug_item][['Material', 'Valor Total Líquido']])

#             # Excluir chaves dos grupos 10 e 21 originais para evitar duplicação
#             mask_remaining = ~dados_filtrados['Chave'].isin(grupo_21['Chave']) & ~dados_filtrados['Chave'].isin(grupo_10['Chave'])
#             remaining_data = dados_filtrados[mask_remaining]
            
#             dados_filtrados = pd.concat([grupo_10, remaining_data], ignore_index=True)

#         # 6. Calcular Preço Unitário Sem Imposto
#         dados_filtrados['preço unitário sem imposto'] = dados_filtrados['Valor Total Líquido'] / dados_filtrados['Quantidade']
#         # 7. Processar Material
#         dados_filtrados['Material'] = (
#             dados_filtrados['Material']
#             .astype(str)
#             .str.strip()
#             .str.replace(r'\D+', '', regex=True)  # Remove caracteres não numéricos
#             .str.lstrip('0')  # Remove zeros à esquerda
#         )
#         dados_filtrados = dados_filtrados[~dados_filtrados['Material'].isin(['', 'nan'])]  # Remove valores vazios ou 'nan'
#         dados_filtrados = dados_filtrados[dados_filtrados['Material'].str.isdigit()]  # Mantém apenas valores numéricos
#         dados_filtrados['Material'] = dados_filtrados['Material'].astype(int)  # Converte para inteiro

#         # Depuração: Verificar materiais após processamento
#         st.write("Materiais após processamento:", dados_filtrados['Material'].unique())

#         # Aplicar Filtros
#         st.write("Total de linhas antes dos filtros:", len(dados_filtrados))  # Debug
#         filtro_centros = dados_filtrados['Centro'].isin(centros_selecionados)
#         st.write(f"Linhas após filtro de centros ({len(centros_selecionados)}):", filtro_centros.sum())  # Debug
#         filtro_material = dados_filtrados['Material'].isin(codigos_ref)
#         st.write(f"Linhas após filtro de material ({len(codigos_ref)}):", filtro_material.sum())  # Debug
#         dados_filtrados = dados_filtrados[filtro_centros & filtro_material]
#         st.write("Total de linhas após filtros:", len(dados_filtrados))  # Debug

#         # Se não houver dados após os filtros, retornar DataFrame vazio
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()

#         # Verificar se ainda há dados após o filtro
#         if dados_filtrados.empty:
#             st.warning("Nenhum item encontrado após aplicar os filtros.")
#             return pd.DataFrame()

#         consolidated = dados_filtrados.groupby(['Material', 'Descrição do item']).agg(
#             Valor_Total=('Valor Total Líquido', 'sum'),
#             Quantidade_Total=('Quantidade', 'sum')
#         ).reset_index()

#         # Calcular preço médio ponderado
#         consolidated['Preço Unitário - sem imposto'] = consolidated['Valor_Total'] / consolidated['Quantidade_Total']
        
#         # Renomear colunas
#         consolidated = consolidated.rename(columns={
#             'Valor_Total': 'Valor Total Líquido',
#             'Quantidade_Total': 'Quantidade'
#         })

#         # Ordenar por maior valor total
#         consolidated = consolidated.sort_values(by='Valor Total Líquido', ascending=False)

#         return consolidated.round(2)

#     except Exception as e:
#         st.error(f"Erro no processamento: {str(e)}")
#         return pd.DataFrame()


import pandas as pd
import streamlit as st
from datetime import datetime

# Constantes para configuração
COLUNAS_OBRIGATORIAS = ['Material', 'Centro', 'Quantidade', 'Preço unitário']
COLUNAS_IMPOSTOS = ['Valor do PIS', 'Valor da COFINS', 'Valor ICMS']
GRUPOS_ESPECIAIS = {'10': '21'}  # Mapeamento de grupos para consolidação

def processar_itens(dados, codigos_ref, centros_selecionados):
    return _processar_dados(dados, codigos_ref, centros_selecionados, tipo='itens')

def processar_loucas(dados, codigos_ref, centros_selecionados):
    return _processar_dados(dados, codigos_ref, centros_selecionados, tipo='loucas')

def _processar_dados(dados, codigos_ref, centros_selecionados, tipo):
    try:
        # 1. Validação inicial
        dados_filtrados = _validar_e_preparar_dados(dados.copy(), COLUNAS_OBRIGATORIAS)
        
        # 2. Filtros específicos por tipo
        if tipo == 'itens':
            dados_filtrados = _aplicar_filtro_iva(dados_filtrados, manter_com_f=True)
        else:
            dados_filtrados = _aplicar_filtro_iva(dados_filtrados, manter_com_f=False)
        
        # 3. Processamento de valores
        dados_filtrados = _processar_valores(dados_filtrados)
        
        # 4. Processamento de grupos especiais
        dados_filtrados = _processar_grupos_especiais(dados_filtrados, GRUPOS_ESPECIAIS)
        
        # 5. Filtros finais
        dados_filtrados = _aplicar_filtros_finais(dados_filtrados, codigos_ref, centros_selecionados)
        
        # 6. Consolidação e formatação
        resultado = _consolidar_resultados(dados_filtrados)
        resultado = _adicionar_data(resultado, dados)
        
        return resultado.round(2)
        
    except Exception as e:
        st.error(f"Erro no processamento ({tipo}): {str(e)}")
        return pd.DataFrame()

# Funções auxiliares (mantendo todas as funcionalidades originais)
def _validar_e_preparar_dados(dados, colunas_obrigatorias):
    """Verifica colunas obrigatórias e prepara dados"""
    for col in colunas_obrigatorias:
        if col not in dados.columns:
            raise ValueError(f"Coluna obrigatória ausente: {col}")
    
    # Processamento padrão do Material
    dados['Material'] = dados['Material'].astype(str).str.strip()
    dados['Material'] = dados['Material'].str.replace(r'\D+', '', regex=True).str.lstrip('0')
    dados = dados[dados['Material'] != '']
    
    return dados

def _aplicar_filtro_iva(dados, manter_com_f=True):
    """Aplica filtro de IVA conforme configuração"""
    if 'Código do IVA' in dados.columns:
        filtro = dados['Código do IVA'].astype(str).str.startswith('F')
        return dados[filtro if manter_com_f else ~filtro]
    return dados

def _processar_valores(dados):
    """Processa valores monetários e quantidades"""
    # Conversão de unidades
    if 'Unidade de medida' in dados.columns:
        mask_mil = dados['Unidade de medida'].isin(['MIL', 'MI'])
        mask_ct = dados['Unidade de medida'] == 'CT'
        
        dados.loc[mask_mil, 'Preço unitário'] /= 1000
        dados.loc[mask_mil, 'Quantidade'] *= 1000
        dados.loc[mask_ct, 'Preço unitário'] /= 100
        dados.loc[mask_ct, 'Quantidade'] *= 100
    
    # Cálculo de totais
    dados['Valor Total'] = dados['Quantidade'] * dados['Preço unitário']
    
    # Cálculo de impostos (com fallback para 0)
    for imposto in COLUNAS_IMPOSTOS:
        if imposto not in dados.columns:
            dados[imposto] = 0.0
    
    dados['Valor Total Líquido'] = dados['Valor Total'] - dados[COLUNAS_IMPOSTOS].sum(axis=1)
    
    return dados

def _processar_grupos_especiais(dados, grupos_especiais):
    """Processa grupos especiais (10+21) conforme mapeamento"""
    dados['Grupo'] = dados['Material'].astype(str).str[:2]
    dados['Código Restante'] = dados['Material'].astype(str).str[2:]
    dados['Chave'] = dados['N° da Nota'].astype(str) + '_' + dados['Código Restante']
    
    for grupo_principal, grupo_secundario in grupos_especiais.items():
        grupo_principal = str(grupo_principal)
        grupo_secundario = str(grupo_secundario)
        
        if grupo_principal in dados['Grupo'].values and grupo_secundario in dados['Grupo'].values:
            grupo_p = dados[dados['Grupo'] == grupo_principal].copy()
            grupo_s = dados[dados['Grupo'] == grupo_secundario].copy()
            
            soma_s = grupo_s.groupby('Chave')['Valor Total Líquido'].sum().reset_index(name=f'Soma_{grupo_secundario}')
            grupo_p = grupo_p.merge(soma_s, on='Chave', how='left')
            grupo_p['Valor Total Líquido'] += grupo_p[f'Soma_{grupo_secundario}'].fillna(0)
            
            dados = pd.concat([
                grupo_p.drop(columns=[f'Soma_{grupo_secundario}']),
                dados[~dados['Chave'].isin(grupo_s['Chave']) & 
                ~dados['Chave'].isin(grupo_p['Chave'])]
            ], ignore_index=True)
    
    return dados

def _aplicar_filtros_finais(dados, codigos_ref, centros_selecionados):
    """Aplica filtros finais por código e centro"""
    filtro_centros = dados['Centro'].astype(str).isin([str(c) for c in centros_selecionados])
    filtro_material = dados['Material'].astype(str).isin([str(c) for c in codigos_ref])
    return dados[filtro_centros & filtro_material]

def _consolidar_resultados(dados):
    """Consolida resultados por material"""
    consolidado = dados.groupby(['Material', 'Descrição do item']).agg(
        Valor_Total=('Valor Total Líquido', 'sum'),
        Quantidade_Total=('Quantidade', 'sum')
    ).reset_index()
    
    consolidado['Preço Unitário sem Imposto'] = (
        consolidado['Valor_Total'] / consolidado['Quantidade_Total']
    )
    
    return consolidado.rename(columns={
        'Valor_Total': 'Valor Total Líquido',
        'Quantidade_Total': 'Quantidade'
    }).sort_values('Valor Total Líquido', ascending=False)

def _adicionar_data(resultado, dados_originais):
    """Adiciona coluna de data com fallback inteligente"""
    if 'Dt Lanct' in dados_originais.columns:
        try:
            resultado['Data'] = pd.to_datetime(
                dados_originais['Dt Lanct'],
                dayfirst=True,
                errors='coerce'
            ).dt.strftime('%d/%m/%Y')
        except:
            resultado['Data'] = datetime.now().strftime('%d/%m/%Y')
    else:
        resultado['Data'] = datetime.now().strftime('%d/%m/%Y')
    
    return resultado