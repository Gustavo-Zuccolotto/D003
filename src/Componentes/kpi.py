import streamlit as st
import locale

try:
    locale.setlocale(locale.LC_ALL, 'pt_BR.UTF-8')
except locale.Error:
    locale.setlocale(locale.LC_ALL, 'Portuguese_Brazil.1252')

def exibir_kpis(total_valor, total_quantidade, total_saving, media_preco, indice_confiabilidade):
    valor_f = locale.format_string('%.2f', total_valor, grouping=True)
    qtd_f = locale.format_string('%d', total_quantidade, grouping=True)
    saving_f = locale.format_string('%.2f', total_saving, grouping=True)
    media_f = locale.format_string('%.2f', media_preco, grouping=True)
    conf_f = locale.format_string('%.2f', indice_confiabilidade, grouping=True)

    # Use Streamlit's native columns for reliable layout
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.markdown("""
        <div style="
            background-color: #0E1117;
            border: 1px solid #262730;
            border-radius: 10px;
            padding: 20px 10px;
            text-align: center;
            box-shadow: 0 4px 8px rgba(0,0,0,0.1);
            margin: 5px 0;
        ">
            <h3 style="
                color: #FAFAFA;
                font-size: 0.9rem;
                margin: 0 0 10px 0;
                font-weight: 500;
            ">Valor Total Consolidado</h3>
            <p style="
                color: #00B8F1;
                font-size: 1.2rem;
                font-weight: bold;
                margin: 0;
            ">R$ """ + valor_f + """</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div style="
            background-color: #0E1117;
            border: 1px solid #262730;
            border-radius: 10px;
            padding: 20px 10px;
            text-align: center;
            box-shadow: 0 4px 8px rgba(0,0,0,0.1);
            margin: 5px 0;
        ">
            <h3 style="
                color: #FAFAFA;
                font-size: 0.9rem;
                margin: 0 0 10px 0;
                font-weight: 500;
            ">Quantidade Total</h3>
            <p style="
                color: #00B8F1;
                font-size: 1.2rem;
                font-weight: bold;
                margin: 0;
            ">""" + qtd_f + """</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown("""
        <div style="
            background-color: #0E1117;
            border: 1px solid #262730;
            border-radius: 10px;
            padding: 20px 10px;
            text-align: center;
            box-shadow: 0 4px 8px rgba(0,0,0,0.1);
            margin: 5px 0;
        ">
            <h3 style="
                color: #FAFAFA;
                font-size: 0.9rem;
                margin: 0 0 10px 0;
                font-weight: 500;
            ">Valor Total Saving</h3>
            <p style="
                color: #00B8F1;
                font-size: 1.2rem;
                font-weight: bold;
                margin: 0;
            ">R$ """ + saving_f + """</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.markdown("""
        <div style="
            background-color: #0E1117;
            border: 1px solid #262730;
            border-radius: 10px;
            padding: 20px 10px;
            text-align: center;
            box-shadow: 0 4px 8px rgba(0,0,0,0.1);
            margin: 5px 0;
        ">
            <h3 style="
                color: #FAFAFA;
                font-size: 0.9rem;
                margin: 0 0 10px 0;
                font-weight: 500;
            ">Preço Médio Global</h3>
            <p style="
                color: #00B8F1;
                font-size: 1.2rem;
                font-weight: bold;
                margin: 0;
            ">R$ """ + media_f + """</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col5:
        st.markdown("""
        <div style="
            background-color: #0E1117;
            border: 1px solid #262730;
            border-radius: 10px;
            padding: 20px 10px;
            text-align: center;
            box-shadow: 0 4px 8px rgba(0,0,0,0.1);
            margin: 5px 0;
        ">
            <h3 style="
                color: #FAFAFA;
                font-size: 0.9rem;
                margin: 0 0 10px 0;
                font-weight: 500;
            ">Índice de Confiabilidade</h3>
            <p style="
                color: #00B8F1;
                font-size: 1.2rem;
                font-weight: bold;
                margin: 0;
            ">""" + conf_f + """%</p>
        </div>
        """, unsafe_allow_html=True)
