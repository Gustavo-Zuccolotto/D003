import streamlit as st
import locale

def exibir_kpis(total_valor, total_quantidade, preco_medio_global):
    col1, col2, col3 = st.columns(3)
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
                <h3>Preço Médio Global</h3>
                <p>R$ {locale.format_string('%.2f', preco_medio_global, grouping=True)}</p>
            </div>
        """, unsafe_allow_html=True)