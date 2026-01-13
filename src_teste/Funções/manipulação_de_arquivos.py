import pandas as pd
import streamlit as st
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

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
def carregar_planilha_conversao(arquivo_upload):
    """
    Carrega o arquivo de conversão de unidades (Excel ou CSV) e o normaliza.
    Retorna um DICIONÁRIO (mapa) para consulta rápida.
    """
    if arquivo_upload is None: return {} # Retorna um dicionário vazio
    
    # --- Mapeamento das colunas REAIS do arquivo ---
    COL_MATERIAL_RAW = "Material"
    
    # --- CORREÇÃO BASEADA NA SUA ÚLTIMA MUDANÇA ---
    # Agora que você renomeou a coluna no Excel, lemos a que não tem ".1"
    COL_UNIDADE_DE_RAW = "Unidade de medida do pedido" 
    # --- FIM DA CORREÇÃO ---
    
    COL_FATOR_RAW = "Conversão na unidade de medida básica" 
    
    # --- Nomes FINAIS que o resto do app espera ---
    COL_MATERIAL_FINAL = "Material"
    COL_UNIDADE_DE_FINAL = "De: Unidade"
    COL_FATOR_FINAL = "Para: Qtd."

    try:
        # Verifica a extensão do arquivo
        nome_arquivo = arquivo_upload.name
        if nome_arquivo.endswith('.csv'):
            df_conversao = pd.read_csv(
                arquivo_upload,
                dtype={COL_MATERIAL_RAW: str},
                decimal=',', sep=';', keep_default_na=False
            )
        elif nome_arquivo.endswith(('.xls', '.xlsx')):
            df_conversao = pd.read_excel(
                arquivo_upload,
                dtype={COL_MATERIAL_RAW: str},
                keep_default_na=False
            )
        else:
            raise IOError("Formato de arquivo de conversão não suportado. Use .csv ou .xlsx.")

        # Validação das colunas REAIS
        colunas_necessarias = [COL_MATERIAL_RAW, COL_UNIDADE_DE_RAW, COL_FATOR_RAW]
        if not all(col in df_conversao.columns for col in colunas_necessarias):
            raise IOError(f"O arquivo de conversão não contém as colunas esperadas: {colunas_necessarias}. Colunas encontradas: {df_conversao.columns.tolist()}")
            
        # --- ETAPA DE TRANSFORMAÇÃO ---
        
        # 1. Extrai o código do material (ex: 10051652000) de "(10051652000)"
        df_conversao[COL_MATERIAL_FINAL] = (
            df_conversao[COL_MATERIAL_RAW]
            .astype(str)
            .str.extract(r'\((\d+)\)')[0] # Pega "10051652000" e ignora "0.05", "602" etc.
            .str.lstrip('0')               # Limpa zeros à esquerda por segurança
        )
        
        # 2. Converte a coluna de fator para numérico
        df_conversao[COL_FATOR_FINAL] = pd.to_numeric(
            df_conversao[COL_FATOR_RAW], errors='coerce'
        )
        
        # 3. Pega a coluna de unidade (ex: 'RL', 'CX')
        df_conversao[COL_UNIDADE_DE_FINAL] = (
            df_conversao[COL_UNIDADE_DE_RAW]
            .astype(str)
            .str.strip()
            .str.upper() # Normaliza para maiúscula
        )

        # 4. Remove linhas onde a extração ou conversão falhou
        df_conversao.dropna(subset=[COL_MATERIAL_FINAL, COL_FATOR_FINAL, COL_UNIDADE_DE_FINAL], inplace=True)

        # 5. CRIA O DICIONÁRIO (A MUDANÇA PRINCIPAL)
        # Cria um DataFrame limpo
        df_final = df_conversao[[COL_MATERIAL_FINAL, COL_UNIDADE_DE_FINAL, COL_FATOR_FINAL]].copy()

        # Cria o mapa de (Material, Unidade) -> Fator
        # Isso transforma o DataFrame em um dicionário Python limpo
        mapa_dicionario = pd.Series(
            df_final[COL_FATOR_FINAL].values,
            index=pd.MultiIndex.from_frame(df_final[[COL_MATERIAL_FINAL, COL_UNIDADE_DE_FINAL]])
        ).to_dict()
            
        print(f"[DEBUG] Mapa de conversão (dicionário) criado com {len(mapa_dicionario)} regras.")
        return mapa_dicionario
        
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de conversão: {e}")


# @st.cache_data
def carregar_inputs_manuais(ano: int):
    base_path = Path("./Inputs_Manuais")
    file_path = base_path / f"Inputs_Manuais_{ano}.xlsx"
    if not file_path.exists(): raise FileNotFoundError(f"Arquivo de inputs manuais não encontrado: {file_path}")
    try:
        xls = pd.ExcelFile(file_path)
        inputs_itens = pd.read_excel(xls, sheet_name="Itens")
        inputs_itens.columns = inputs_itens.columns.str.strip()
        inputs_itens['codigo'] = inputs_itens['codigo'].astype(str)
        inputs_fixos = pd.read_excel(xls, sheet_name='Fixos')
        return inputs_fixos, inputs_itens
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de inputs manuais '{file_path.name}': {str(e)}")


# @st.cache_data
def carregar_referencia_itens(ref_file_path: Path):
    if not ref_file_path or not ref_file_path.exists(): raise FileNotFoundError(f"Arquivo de referência de Itens não encontrado: {ref_file_path}")
    try:
        referencia = pd.read_excel(ref_file_path, dtype=str)
        referencia.columns = referencia.columns.str.strip().str.lower().str.replace('[^a-z0-9_]', '', regex=True)
        return referencia
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de referência de Itens: {str(e)}")


# @st.cache_data
def carregar_dados_compras_ano_anterior(ano_anterior: int):
    base_path = Path("./Compras")
    file_path = base_path / f"Compras_{ano_anterior}.xlsx"
    if not file_path.exists(): raise FileNotFoundError(f"Arquivo de compras do ano anterior não encontrado: {file_path}")
    try:
        xls = pd.ExcelFile(file_path)
        dados_compras = pd.read_excel(file_path, sheet_name=xls.sheet_names[0], dtype={'Código': str}, decimal=',')
        dados_compras.columns = dados_compras.columns.str.strip()
        dados_compras = dados_compras[['Código', 'Preço Médio']].copy().dropna().drop_duplicates(subset=['Código'])
        dados_compras = dados_compras.rename(columns={'Preço Médio': 'preco_anterior'})
        return dados_compras
    except Exception as e:
        raise IOError(f"Erro ao ler o arquivo de compras '{file_path.name}': {str(e)}")
    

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

def gerar_base_compras_novo_ano(df_historico_ano: pd.DataFrame):
    """
    Gera a base de Compras para o próximo ano (ex: Compras_2026),
    usando a MÉDIA PONDERADA de TODOS os meses do ano atual.
    
    Fórmula: Soma(Valor Líquido Total do Ano) / Soma(Quantidade Total do Ano)
    """
    print("--- Gerando Base de Compras (Ano Completo) para o próximo ciclo ---")
    
    if df_historico_ano.empty:
        print("Erro: Histórico vazio.")
        return pd.DataFrame()

    # 1. Filtra apenas linhas com quantidade válida (evita divisão por zero)
    # Não filtramos mais por mês (usamos o ano todo que vier no df_historico_ano)
    df_valido = df_historico_ano[df_historico_ano['quantidade'] > 0].copy()
    
    if df_valido.empty:
        print("Aviso: Nenhum dado com quantidade > 0 encontrado no ano.")
        return pd.DataFrame()

    # 2. Garante que as colunas de cálculo são números
    cols_calc = ['valor_liquido_total', 'quantidade']
    for col in cols_calc:
        df_valido[col] = pd.to_numeric(df_valido[col], errors='coerce').fillna(0)

    # 3. Agrupamento (Média Ponderada Anual)
    # Agrupa por Código e pega a primeira descrição que encontrar
    df_agrupado = df_valido.groupby('codigo', as_index=False).agg({
        'descricao_item': 'first',
        'valor_liquido_total': 'sum',
        'quantidade': 'sum'
    })

    # Cálculo Ponderado: (Total Gasto no Ano) / (Total Comprado no Ano)
    df_agrupado['preco_medio'] = df_agrupado['valor_liquido_total'] / df_agrupado['quantidade']
    
    # 4. Formatação Final (Padrão para a aba Ref_Compras)
    df_final = df_agrupado.rename(columns={
        'codigo': 'Código',
        'descricao_item': 'Descrição',
        'preco_medio': 'Preço Médio'
    })
    
    # Seleciona apenas as colunas padrão e arredonda
    df_final = df_final[['Código', 'Descrição', 'Preço Médio']]
    df_final['Preço Médio'] = df_final['Preço Médio'].round(4)
    
    # Ordena pelo código para ficar organizado
    df_final.sort_values(by='Código', inplace=True)
    
    print(f"Base de compras gerada com {len(df_final)} itens (Média Anual).")
    return df_final