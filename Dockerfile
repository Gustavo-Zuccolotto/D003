# Usa uma imagem leve do Python
FROM python:3.9-slim

# Define o fuso horário para o Brasil (Importante para os logs de 'Agora')
ENV TZ=America/Sao_Paulo
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# Define a pasta de trabalho dentro do container
WORKDIR /app

# Instala dependências do sistema
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copia os requisitos e instala
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia todo o código do projeto para dentro do container
COPY . .

# Expõe a porta do Streamlit
EXPOSE 8501

# Cria o ponto de montagem (onde o SharePoint será conectado)
# O código Python vai procurar /app/dados_sharepoint
VOLUME /app/dados_sharepoint

# Define a variável de ambiente para o código Python saber onde salvar
ENV PASTA_DADOS=/app/dados_sharepoint

# Comando para iniciar
CMD ["streamlit", "run", "src_teste/app_teste.py", "--server.port=8501", "--server.address=0.0.0.0"]