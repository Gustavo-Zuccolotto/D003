# import streamlit as st

# # Estilos CSS personalizados
# CSS = """
# body {
#     background-color: #ffffff;
# }
# .header {
#     display: flex;
#     align-items: center;
#     justify-content: space-between;
#     padding: 5px;
#     border-bottom: 2px solid #01a9e0;
#     margin-bottom: 20px;
# }
# .header img {
#     height: 60px;
# }
# .header h1 {
#     color: #01a9e0;
#     font-family: Arial, sans-serif;
#     margin: 0;
# }
# .kpi {
#     text-align: center;
#     padding: 20px;
#     margin: 10px;
#     border-radius: 10px;
#     background-color: #f9f9f9;
#     border: 1px solid #ddd;
# }
# .kpi h3 {
#     color: #01a9e0;
#     font-size: 30px;
#     margin-bottom: 10px;
# }
# .kpi p {
#     font-size: 26px;
#     color: #626366;
#     font-weight: bold;
# }
# .section-title {
#     margin-top: 40px;
#     font-size: 28px;
#     color: #626366;
#     font-weight: bold;
# }
# .separator {
#     border: 1px solid #ddd;
#     margin: 20px 0;
# }
# div.stButton > button:first-child {
#     padding: 25px;
#     font-size: 28px !important;
#     width: 100%;
#     height: 100px;
#     margin: 10px 0;
#     border: 2px solid #01a9e0;
#     border-radius: 15px;
#     background: white;
#     color: #01a9e0;
#     transition: all 0.3s;
# }
# div.stButton > button:first-child:hover {
#     background: #01a9e0;
#     color: white !important;
#     transform: scale(1.05);
#     font-size: 28px !important;
# }
# div.stDownloadButton > button {
#     font-size: 28px !important;
#     padding: 25px !important;
#     border: 2px solid #01a9e0 !important;
#     border-radius: 15px !important;
#     background: white !important;
#     color: #01a9e0 !important;
#     transition: all 0.3s !important;
# }
# div.stDownloadButton > button:hover {
#     background: #01a9e0 !important;
#     color: white !important;
#     transform: scale(1.05);
# }
# div.stDownloadButton button div p {
#     font-size: 34px !important;
#     margin-bottom: 8px !important;
# }

# .stButton>button {
#     font-size: 18px !important;
#     padding: 12px 24px !important;
#     border-radius: 8px !important;
#     margin: 8px 0 !important;
#     transition: all 0.3s !important;
# }

# .stDownloadButton>button {
#     background-color: #01a9e0 !important;
#     color: white !important;
#     border: none !important;
# }
# """

# def carregar_estilos():
#     """
#     Carrega os estilos CSS personalizados na aplicação.
#     """
#     st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


import streamlit as st

# Estilos CSS personalizados com suporte total a tema claro/escuro
CSS = """
@media (prefers-color-scheme: dark) {
    body {
        background-color: #0e1117;
        color: #ffffff;
    }
    .header {
        border-bottom: 2px solid #01a9e0;
    }
    .header h1 {
        color: #01a9e0;
    }
    .kpi {
        background-color: #1e1e1e;
        border: 1px solid #444;
    }
    .kpi h3 {
        color: #01a9e0;
    }
    .kpi p {
        color: #ffffff;
    }
    .section-title {
        color: #ffffff;
    }
    .separator {
        border: 1px solid #444;
    }
    div.stButton > button:first-child {
        background: #0e1117;
        color: #01a9e0 !important;
        border: 2px solid #01a9e0;
    }
    div.stButton > button:first-child:hover {
        background: #01a9e0;
        color: #ffffff !important;
    }
    div.stDownloadButton > button {
        background: #0e1117 !important;
        color: #01a9e0 !important;
        border: 2px solid #01a9e0 !important;
    }
    div.stDownloadButton > button:hover {
        background: #01a9e0 !important;
        color: #ffffff !important;
    }
    div.stDownloadButton button div p {
        color: #ffffff !important;
    }
    .stButton>button {
        background-color: #0e1117 !important;
        color: #01a9e0 !important;
        border: 2px solid #01a9e0 !important;
    }
    .stButton>button:hover {
        background-color: #01a9e0 !important;
        color: #ffffff !important;
    }
    .stDownloadButton>button {
        background-color: #0e1117 !important;
        color: #01a9e0 !important;
        border: 2px solid #01a9e0 !important;
    }
    .stDownloadButton>button:hover {
        background-color: #01a9e0 !important;
        color: #ffffff !important;
    }
}

@media (prefers-color-scheme: light) {
    body {
        background-color: #ffffff;
        color: #000000;
    }
}

.header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 5px;
    border-bottom: 2px solid #01a9e0;
    margin-bottom: 20px;
}
.header img {
    height: 60px;
}
.header h1 {
    color: #01a9e0;
    font-family: Arial, sans-serif;
    margin: 0;
}
.kpi {
    text-align: center;
    padding: 20px;
    margin: 10px;
    border-radius: 10px;
    background-color: #f9f9f9;
    border: 1px solid #ddd;
}
.kpi h3 {
    color: #01a9e0;
    font-size: 30px;
    margin-bottom: 10px;
}
.kpi p {
    font-size: 26px;
    color: #626366;
    font-weight: bold;
}
.section-title {
    margin-top: 40px;
    font-size: 28px;
    color: #626366;
    font-weight: bold;
}
.separator {
    border: 1px solid #ddd;
    margin: 20px 0;
}
div.stButton > button:first-child {
    padding: 25px;
    font-size: 28px !important;
    width: 100%;
    height: 100px;
    margin: 10px 0;
    border: 2px solid #01a9e0;
    border-radius: 15px;
    background: white;
    color: #01a9e0;
    transition: all 0.3s;
}
div.stButton > button:first-child:hover {
    background: #01a9e0;
    color: white !important;
    transform: scale(1.05);
    font-size: 28px !important;
}
div.stDownloadButton > button {
    font-size: 28px !important;
    padding: 25px !important;
    border: 2px solid #01a9e0 !important;
    border-radius: 15px !important;
    background: white !important;
    color: #01a9e0 !important;
    transition: all 0.3s !important;
}
div.stDownloadButton > button:hover {
    background: #01a9e0 !important;
    color: white !important;
    transform: scale(1.05);
}
div.stDownloadButton button div p {
    font-size: 34px !important;
    margin-bottom: 8px !important;
}
.stButton>button {
    font-size: 18px !important;
    padding: 12px 24px !important;
    border-radius: 8px !important;
    margin: 8px 0 !important;
    transition: all 0.3s !important;
}
.stDownloadButton>button {
    background-color: #01a9e0 !important;
    color: white !important;
    border: none !important;
}
"""

def carregar_estilos():
    """
    Carrega os estilos CSS personalizados na aplicação.
    """
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)



