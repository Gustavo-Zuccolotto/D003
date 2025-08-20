import streamlit as st
import locale

# É uma boa prática definir o locale no início do script
try:
    locale.setlocale(locale.LC_ALL, 'pt_BR.UTF-8')
except locale.Error:
    locale.setlocale(locale.LC_ALL, 'Portuguese_Brazil.1252')

# --- CSS Customizado com blocos menores ---
st.markdown("""
<style>
.kpi {
    background-color: #f0f2f6;
    border-radius: 10px;
    padding: 10px;
    text-align: center;
    box-shadow: 0 4px 8px rgba(0,0,0,0.1);
    height: 100%; /* Garante que todos os KPIs tenham a mesma altura */
}
.kpi h3 {
    font-size: 12px;
    color: #555;
    margin-bottom: 5px;
}
.kpi p {
    font-size: 18px;
    font-weight: bold;
    color: #007bff;
    margin: 0;
}
</style>
""", unsafe_allow_html=True)


def exibir_kpis(total_valor, total_quantidade, total_saving, media_preco, indice_confiabilidade):
    # Use o parâmetro 'gap' para controlar o espaço ENTRE as colunas
    col1, col2, col3, col4, col5 = st.columns(5, gap="medium")
    
    with col1:
        st.markdown(f"""
            <div class="kpi">
                <h3>Valor Total Consolidado</h3>
                <p>R$ {locale.format_string('%.2f', total_valor, grouping=True)}</p>
            </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown(f"""
            <div class="kpi">
                <h3>Quantidade Total</h3>
                <p>{locale.format_string('%d', total_quantidade, grouping=True)}</p>
            </div>
        """, unsafe_allow_html=True)

    with col3:
        st.markdown(f"""
            <div class="kpi">
                <h3>Valor Total Saving</h3>
                <p>R$ {locale.format_string('%.2f', total_saving, grouping=True)}</p>
            </div>
        """, unsafe_allow_html=True)

    with col4:
        st.markdown(f"""
            <div class="kpi">
                <h3>Preço Médio Global</h3>
                <p>R$ {locale.format_string('%.2f', media_preco, grouping=True)}</p>
            </div>
        """, unsafe_allow_html=True)

    with col5:
        st.markdown(f"""
            <div class="kpi">
                <h3>Índice de Confiabilidade</h3>
                <p>{locale.format_string('%.2f', indice_confiabilidade, grouping=True)}%</p>
            </div>
        """, unsafe_allow_html=True)