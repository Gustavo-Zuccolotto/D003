import pandas as pd
from fpdf import FPDF
from io import BytesIO
import requests
import locale
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime
import streamlit as st
from typing import Optional
import tempfile  # <-- Pegamos do Código 1 (para o gráfico)
import os        # <-- Pegamos do Código 1 (para o gráfico)

# --- CONFIGURAÇÃO INICIAL (COMUM A AMBOS) ---
try:
    locale.setlocale(locale.LC_ALL, 'pt_BR.UTF-8')
except:
    locale.setlocale(locale.LC_ALL, 'Portuguese_Brazil.1252')

URLS = {
    "LOGO_DOCOL": "https://i.postimg.cc/8kXpy7rM/logo-docol.png",
    "LOGO_NEO": "https://i.postimg.cc/jjqqgPv6/logo-neo.png"
}
LAYOUT_CONFIG = {
    "Y_POS_KPI": 28,
    "Y_POS_CHART": 23,
    "Y_POS_TABLES_TOP": 95,
    "Y_POS_TABLE_BOTTOM": 161,
    "TABLE_WIDTH_SMALL": 85,
    "TABLE_MARGIN": 10,
    "TABLE_FULL_WIDTH": 277,
    "LOGO_WIDTH": 25,
}

# --- FUNÇÕES DO CÓDIGO 2 (AS "BONITAS") ---

@st.cache_data
def carregar_logo(url: str) -> Optional[BytesIO]:
    """Baixa uma imagem e a mantém em cache para otimizar a performance."""
    try:
        response = requests.get(url, timeout=5) # Adicionado timeout (boa prática)
        response.raise_for_status()
        return BytesIO(response.content)
    except requests.exceptions.RequestException as e:
        print(f"Erro ao carregar a logo da URL: {url}\n{e}")
        return None

class PDF(FPDF):
    """
    Versão do CÓDIGO 2: Header e Footer mais completos.
    """
    def header(self):
        # Usamos o método do Código 1 (string/URL) que é mais simples
        # e evita erros com BytesIO na classe FPDF base.
        self.image(URLS["LOGO_DOCOL"], x=10, y=8, w=LAYOUT_CONFIG["LOGO_WIDTH"])
        self.image(URLS["LOGO_NEO"], x=40, y=8, w=LAYOUT_CONFIG["LOGO_WIDTH"])

        if hasattr(self, 'report_date') and self.report_date:
            self.set_font('Arial', 'B', 12)
            self.set_xy(200, 15); self.cell(80, 10, self.report_date, 0, 0, 'R')

        self.set_font('Arial', 'B', 14)
        self.set_y(16); self.cell(0, 8, 'Relatório de Saving', 0, 0, 'C')

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        timestamp = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        self.cell(0, 10, f"Gerado em: {timestamp}", 0, 0, 'L')
        self.cell(0, 10, f'Página {self.page_no()}', 0, 0, 'R')

def grafico_tendencia(serie_atual: pd.Series) -> BytesIO:
    """
    Versão do CÓDIGO 2: Gráfico bonito com linha de tendência.
    """
    fig, ax = plt.subplots(figsize=(9, 3.5))
    cor_ano_atual = 'deepskyblue'
    cor_tendencia = 'red'

    if not serie_atual.empty:
        ax.plot(serie_atual.index.month, serie_atual.values,
                marker='o',
                linestyle='-',
                label='Saving Ano Atual',
                markersize=4,
                color=cor_ano_atual)

    if len(serie_atual) >= 2:
        x_months = serie_atual.index.month
        y_values = serie_atual.values
        
        coeffs = np.polyfit(x_months, y_values, 1)
        trend_line = np.poly1d(coeffs)
        
        ax.plot(x_months, trend_line(x_months),
                linestyle="--",
                color=cor_tendencia,
                label='Linha de Tendência')

    ax.grid(True, linestyle='--', alpha=0.5)
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez'],
                       rotation=0, ha="center", fontsize=8)
    ax.set_xlim(0.5, 12.5)
    ax.tick_params(axis='y', labelsize=8)
    ax.set_ylabel("Valor do Saving", fontsize=9)
    ax.legend(fontsize=8)
    
    plt.tight_layout()
    
    buf = BytesIO()
    fig.savefig(buf, format='png', dpi=150)
    plt.close(fig)
    return buf

def desenhar_tabela(pdf: FPDF, df: pd.DataFrame, title: str, x_start: float, y_start: float, width: float):
    """
    Versão do CÓDIGO 2: Tabela bonita que formata moeda e percentual.
    """
    pdf.set_xy(x_start, y_start)
    pdf.set_font('Arial', 'B', 8)
    pdf.cell(width, 7, title, 0, 1, 'C')
    
    if df.empty:
        pdf.set_font('Arial', 'I', 8)
        pdf.cell(width, 10, "Nenhum dado disponível.", 1, 1, 'C')
        return

    pdf.set_font('Arial', 'B', 7)
    pdf.set_fill_color(220, 220, 220)
    
    # --- CORREÇÃO DE LÓGICA DAS COLUNAS (do Código 1) ---
    # O Código 2 estava dividindo o espaço igualmente, o que fica feio.
    # Vamos usar a lógica de divisão de colunas do Código 1, que é melhor.
    col_widths = []
    if len(df.columns) == 3: # Top 10
        col_widths = [width * 0.20, width * 0.55, width * 0.25]
    elif len(df.columns) == 2: # Variação
        col_widths = [width * 0.70, width * 0.30]
    elif len(df.columns) == 5: # Métricas Centro
        col_widths = [width * 0.15, width * 0.20, width * 0.25, width * 0.25, width * 0.15]
    else: # Fallback
        col_widths = [width / len(df.columns)] * len(df.columns)
    # --- FIM DA CORREÇÃO ---

    pdf.set_x(x_start)
    for i, col in enumerate(df.columns):
        pdf.cell(col_widths[i], 6, str(col), 1, 0, 'C', fill=True)
    pdf.ln()

    pdf.set_font('Arial', '', 7)
    pdf.set_fill_color(245, 245, 245)
    alternar_cor = True
    for _, row in df.iterrows():
        pdf.set_x(x_start)
        for i, (col_name, item) in enumerate(row.items()):
            
            texto_final = str(item)
            alinhamento = 'L'

            if col_name in ['Saving Total', 'Valor Consolidado', 'Saving', 'Valor']:
                try:
                    texto_final = f"R$ {locale.format_string('%.2f', float(item), grouping=True)}"
                    alinhamento = 'R'
                except (ValueError, TypeError):
                    pass
            elif col_name == 'saving_perc' or '%' in col_name:
                try:
                    texto_final = f"{float(item):.3f}%"
                    alinhamento = 'R'
                except (ValueError, TypeError):
                    pass
            elif col_name == 'Variação':
                alinhamento = 'R'
            elif pd.api.types.is_numeric_dtype(df[col_name]):
                alinhamento = 'R'
                
            # Truncar texto longo (do Código 1)
            if 'Desc' in col_name and len(texto_final) > 40:
                texto_final = texto_final[:38] + '...'

            pdf.cell(col_widths[i], 5, texto_final, 1, 0, alinhamento, fill=alternar_cor)

        pdf.ln()
        alternar_cor = not alternar_cor


def desenhar_kpis(pdf: FPDF, x: float, y: float, label: str, value: str, variacao: Optional[float] = None) -> float:
    """
    Versão do CÓDIGO 2: Estética de KPI limpa, sem caixas.
    """
    line_height = 4.5
    pdf.set_xy(x, y)
    pdf.set_font('Arial', '', 9)
    pdf.multi_cell(50, line_height, label, 0, 'L')
    pdf.set_xy(x + 50, y)
    pdf.set_font('Arial', 'B', 9)
    pdf.multi_cell(35, line_height, value, 0, 'R')
    
    y_final = y + (line_height * 1.5) # Posição Y se não houver variação

    if variacao is not None:
        try:
            variacao_float = float(variacao)
            if variacao_float >= 0:
                pdf.set_text_color(0, 100, 0) # Verde escuro
                texto_variacao = f"(+{variacao_float:.2f}%)"
            else:
                pdf.set_text_color(220, 20, 60) # Vermelho carmesim
                texto_variacao = f"({variacao_float:.2f}%)"
            
            valor_width = pdf.get_string_width(value)
            # Posição ajustada para alinhar à direita
            pdf.set_xy(x + 50, y + line_height + 0.5) 
            pdf.set_font('Arial', 'I', 7)
            pdf.cell(35, line_height, texto_variacao, 0, 0, 'R')
            
            y_final = y + (line_height * 2.5) # Posição Y com variação
        except (ValueError, TypeError):
            pass # Ignora se a variação não for um número

        pdf.set_text_color(0, 0, 0) # Reseta a cor

    return y_final # Retorna o Y ajustado

# --- FUNÇÃO PRINCIPAL UNIFICADA ---

def gerar_pdf_dashboard(
    kpis: dict,
    serie_grafico: pd.Series,
    df_top_maiores: pd.DataFrame,
    df_top_menores: pd.DataFrame,
    df_variacao: pd.DataFrame,
    df_metricas_centro: pd.DataFrame,
    report_date: Optional[str] = None
) -> bytes:
    """
    Função principal que monta o PDF.
    - Usa a ESTRUTURA e ESTÉTICA do Código 2.
    - Usa as CORREÇÕES de robustez (tempfile, .get) do Código 1.
    """
    pdf = PDF(orientation='L', unit='mm', format='A4')
    pdf.report_date = report_date
    pdf.add_page()
    
    y_pos_left = LAYOUT_CONFIG["Y_POS_KPI"]
    
    # --- CORREÇÃO DE ROBUSTEZ (DO CÓDIGO 1) ---
    # Usamos .get() para evitar o erro de 'KeyError' (que fazia o Código 2 travar).
    # Se a chave não existir, ele usa '0' (para números) ou 'N/A' (para texto).
    # Isso explica por que o Código 1 mostrava 'N/A'. Seus dados não tinham as chaves!
    
    kpi_items = [
        ("V. Total Consolidado", f"R$ {locale.format_string('%.2f', kpis.get('valor_total_consolidado', 0), grouping=True)}"),
        ("Qtd. Total Consolidada", locale.format_string('%d', kpis.get('quantidade_total', 0), grouping=True)),
        ("Preço Médio Global", f"R$ {locale.format_string('%.2f', kpis.get('preco_medio_global', 0), grouping=True)}"),
        # Chave do Código 2 ('valor_total_saving') vs Chave do Código 1 ('saving_mes_str')
        # Vamos aceitar ambas, priorizando a do Código 2:
        ("Saving Mensal", f"R$ {locale.format_string('%.2f', kpis.get('valor_total_saving', kpis.get('saving_mes_str', 0)), grouping=True)}"),
        ("Saving Acumulado", f"R$ {locale.format_string('%.2f', kpis.get('saving_ytd_atual', kpis.get('saving_ytd_str', 0)), grouping=True)}"),
        ("Saving Acumulado (Ano Ant.)", f"R$ {locale.format_string('%.2f', kpis.get('saving_ytd_anterior', 0), grouping=True)}"),
        ("Saving Médio %", f"{locale.format_string('%.2f', kpis.get('media_saving_perc', 0), grouping=True)}%"),
        ("Índice Confiabilidade", f"{locale.format_string('%.1f', kpis.get('indice_confiabilidade', 0), grouping=True)}%"),
        ("Itens com Saving", str(kpis.get('itens_com_saving', 'N/A'))),
        ("Itens Totais", str(kpis.get('itens_total', 'N/A'))),
    ]

    # Loop para desenhar cada KPI
    for label, value in kpi_items:
        variacao = None # Reset
        if label == "Saving Acumulado":
            # Usamos .get() aqui também para segurança
            variacao = kpis.get('variacao_saving_ytd') 

        y_pos_left = desenhar_kpis(
            pdf, 10, y_pos_left, label, value, variacao=variacao
        )
        
    # --- CORREÇÃO DO GRÁFICO (DO CÓDIGO 1) ---
    # O Código 2 passava 'chart_buf' (BytesIO) direto, o que quebra o FPDF.
    # O Código 1 usa 'tempfile' para salvar em disco e passar o NOME do arquivo.
    chart_buf = grafico_tendencia(serie_grafico)
    
    temp_file = None
    try:
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
        temp_file.write(chart_buf.getvalue())
        temp_file.close() 

        # Passa o NOME (string), não o objeto BytesIO
        pdf.image(temp_file.name, x=100, y=LAYOUT_CONFIG["Y_POS_CHART"], w=185) 
        
    finally:
        if temp_file and os.path.exists(temp_file.name):
            os.remove(temp_file.name) # Limpa o arquivo
    # --- FIM DA CORREÇÃO DO GRÁFICO ---

    # Desenho das tabelas (usando a função "bonita" do Código 2)
    table_width = LAYOUT_CONFIG["TABLE_WIDTH_SMALL"]
    margin = LAYOUT_CONFIG["TABLE_MARGIN"]
    y_pos_tables = LAYOUT_CONFIG["Y_POS_TABLES_TOP"]
    
    desenhar_tabela(pdf, df_top_maiores, "Top 10 Maiores Saving %", 10, y_pos_tables, table_width)
    desenhar_tabela(pdf, df_top_menores, "Top 10 Menores Saving %", 10 + table_width + margin, y_pos_tables, table_width)
    desenhar_tabela(pdf, df_variacao, f"Variação Indicadores ({report_date})", 10 + 2 * (table_width + margin), y_pos_tables, table_width)

    desenhar_tabela(pdf, df_metricas_centro, f"Métricas por Centro ({report_date})", 10, LAYOUT_CONFIG["Y_POS_TABLE_BOTTOM"], LAYOUT_CONFIG["TABLE_FULL_WIDTH"])

    # Usamos o método de output do Código 1, que é o correto para bytes
    return pdf.output(dest='S').encode('latin-1')