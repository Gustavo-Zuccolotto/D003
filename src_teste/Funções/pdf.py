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

# Tenta configurar a localização para o formato brasileiro
try:
    locale.setlocale(locale.LC_ALL, 'pt_BR.UTF-8')
except:
    locale.setlocale(locale.LC_ALL, 'Portuguese_Brazil.1252')

# --- CENTRAL DE CONFIGURAÇÕES ---
# Todas as URLs e configurações de layout ficam aqui para fácil manutenção.
URLS = {
    "LOGO_DOCOL": "https://docol65anos.com.br/temp/logo-docol.png",
    "LOGO_NEO": "https://i.postimg.cc/bwbpYm6d/logo-removebg-preview.png"
}
LAYOUT_CONFIG = {
    "Y_POS_KPI": 35,
    "Y_POS_CHART": 23,
    "Y_POS_TABLES_TOP": 95,
    "Y_POS_TABLE_BOTTOM": 161,
    "TABLE_WIDTH_SMALL": 85,
    "TABLE_MARGIN": 10,
    "TABLE_FULL_WIDTH": 277,
    "LOGO_WIDTH": 25,
}

@st.cache_data
def carregar_logo(url: str) -> Optional[BytesIO]:
    """Baixa uma imagem e a mantém em cache para otimizar a performance."""
    try:
        response = requests.get(url)
        response.raise_for_status()
        return BytesIO(response.content)
    except requests.exceptions.RequestException as e:
        print(f"Erro ao carregar a logo da URL: {url}\n{e}")
        return None

class PDF(FPDF):
    def header(self):
        logo_docol = carregar_logo(URLS["LOGO_DOCOL"])
        if logo_docol:
            self.image(logo_docol, x=10, y=8, w=LAYOUT_CONFIG["LOGO_WIDTH"])
        
        logo_neo = carregar_logo(URLS["LOGO_NEO"])
        if logo_neo:
            self.image(logo_neo, x=40, y=8, w=LAYOUT_CONFIG["LOGO_WIDTH"])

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

def grafico_tendencia(serie: pd.Series) -> BytesIO:
    """Cria o gráfico de linhas com as tendências."""
    fig, ax = plt.subplots(figsize=(9, 3.5)) 
    ax.plot(serie.index, serie.values, marker='o', linestyle='-', label='Saving Mensal', markersize=4)
    
    if len(serie) >= 2:
        x, y = np.arange(len(serie)), serie.values
        coeffs = np.polyfit(x, y, 1)
        ax.plot(serie.index, np.poly1d(coeffs)(x), "r--", label='Linha de Tendência')
        avg = serie.mean()
        ax.axhline(avg, color='grey', linestyle=':', label=f'Média ({locale.format_string("%.2f", avg, grouping=True)})')
    
    ax.grid(True, linestyle='--', alpha=0.5)
    ax.tick_params(axis='x', rotation=15, labelsize=8)
    ax.tick_params(axis='y', labelsize=8)
    ax.set_ylabel("Valor do Saving (%)", fontsize=9)
    ax.legend(fontsize=8)
    plt.tight_layout()
    
    buf = BytesIO()
    fig.savefig(buf, format='png', dpi=150)
    plt.close(fig)
    return buf

def desenhar_tabela(pdf: FPDF, df: pd.DataFrame, title: str, x_start: float, y_start: float, width: float):
    """Desenha uma tabela, com uma mensagem customizada caso esteja vazia."""
    pdf.set_xy(x_start, y_start)
    pdf.set_font('Arial', 'B', 8)
    pdf.cell(width, 7, title, 0, 1, 'C')
    
    if df.empty:
        pdf.set_font('Arial', 'I', 8)
        pdf.cell(width, 10, "Nenhum dado disponível.", 1, 1, 'C')
        return

    pdf.set_font('Arial', 'B', 7)
    pdf.set_fill_color(220, 220, 220)
    
    num_cols = len(df.columns)
    col_width = width / num_cols if num_cols > 0 else width
    
    pdf.set_x(x_start)
    for col in df.columns:
        pdf.cell(col_width, 6, str(col), 1, 0, 'C', fill=True)
    pdf.ln()

    pdf.set_font('Arial', '', 7)
    pdf.set_fill_color(245, 245, 245)
    alternar_cor = True
    for _, row in df.iterrows():
        pdf.set_x(x_start)
        for item in row:
            pdf.cell(col_width, 5, str(item), 1, 0, 'L', fill=alternar_cor)
        pdf.ln()
        alternar_cor = not alternar_cor

def desenhar_kpis(pdf: FPDF, x: float, y: float, label: str, value: str) -> float:
    """Desenha um KPI (indicador) com seu rótulo e valor."""
    line_height = 4.5
    pdf.set_xy(x, y)
    pdf.set_font('Arial', '', 9)
    pdf.multi_cell(50, line_height, label, 0, 'L')
    pdf.set_xy(x + 50, y)
    pdf.set_font('Arial', 'B', 9)
    pdf.multi_cell(35, line_height, value, 0, 'R')
    return y + line_height + 1.5

def gerar_pdf_dashboard(
    kpis: dict, 
    serie_grafico: pd.Series, 
    df_top_maiores: pd.DataFrame, 
    df_top_menores: pd.DataFrame, 
    df_variacao: pd.DataFrame, 
    df_metricas_centro: pd.DataFrame, 
    report_date: Optional[str] = None
) -> bytes:
    """Função principal que monta o PDF completo com todos os elementos."""
    pdf = PDF(orientation='L', unit='mm', format='A4')
    pdf.report_date = report_date
    pdf.add_page()
    
    y_pos_left = LAYOUT_CONFIG["Y_POS_KPI"]
    kpi_items = [
        ("V. Total Consolidado", f"R$ {locale.format_string('%.2f', kpis['valor_total_consolidado'], grouping=True)}"),
        ("Qtd. Total Consolidada", locale.format_string('%d', kpis['quantidade_total'], grouping=True)),
        ("Preço Médio Global", f"R$ {locale.format_string('%.2f', kpis['preco_medio_global'], grouping=True)}"),
        ("V. Total de Saving", f"R$ {locale.format_string('%.2f', kpis['valor_total_saving'], grouping=True)}"),
        ("Saving Médio %", f"{locale.format_string('%.2f', kpis['media_saving_perc'], grouping=True)}%"),
        ("Índice Confiabilidade", f"{locale.format_string('%.1f', kpis['indice_confiabilidade'], grouping=True)}%"),
        ("Itens com Saving", str(kpis.get('itens_com_saving', 'N/A'))),
        ("Itens sem Saving", str(kpis.get('itens_sem_saving', 'N/A')))
    ]
    for label, value in kpi_items:
        y_pos_left = desenhar_kpis(pdf, 10, y_pos_left, label, value)

    chart_buf = grafico_tendencia(serie_grafico)
    pdf.image(chart_buf, x=100, y=LAYOUT_CONFIG["Y_POS_CHART"], w=185)

    table_width = LAYOUT_CONFIG["TABLE_WIDTH_SMALL"]
    margin = LAYOUT_CONFIG["TABLE_MARGIN"]
    y_pos_tables = LAYOUT_CONFIG["Y_POS_TABLES_TOP"]
    
    desenhar_tabela(pdf, df_top_maiores, "Top 10 Maiores Saving %", 10, y_pos_tables, table_width)
    desenhar_tabela(pdf, df_top_menores, "Top 10 Menores Saving %", 10 + table_width + margin, y_pos_tables, table_width)
    desenhar_tabela(pdf, df_variacao, "Variação Indicadores", 10 + 2 * (table_width + margin), y_pos_tables, table_width)

    desenhar_tabela(pdf, df_metricas_centro, "Métricas por Centro", 10, LAYOUT_CONFIG["Y_POS_TABLE_BOTTOM"], LAYOUT_CONFIG["TABLE_FULL_WIDTH"])

    return bytes(pdf.output())