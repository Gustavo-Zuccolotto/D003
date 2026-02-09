# 1. Atualizado para Python 3.10 para suportar a sintaxe 'float | None'
FROM python:3.10-slim

# 2. Define o fuso horário para o Brasil
ENV TZ=America/Sao_Paulo
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# 3. Instala dependências do sistema e CONFIGURA O LOCALE (Português Brasil)
# Isso resolve o erro 'locale.setlocale' que travou o app
RUN apt-get update && apt-get install -y \
    build-essential \
    locales \
    && sed -i -e 's/# pt_BR.UTF-8 UTF-8/pt_BR.UTF-8 UTF-8/' /etc/locale.gen \
    && locale-gen \
    && rm -rf /var/lib/apt/lists/*

# 4. Define variáveis de ambiente para o Linux usar o idioma PT-BR
ENV LANG pt_BR.UTF-8
ENV LANGUAGE pt_BR:pt
ENV LC_ALL pt_BR.UTF-8

# 5. Define a pasta de trabalho
WORKDIR /app

# 6. Copia os requisitos e instala
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 7. Copia todo o código do projeto
COPY . .

# 8. Expõe a porta interna do Streamlit
EXPOSE 8501

# 9. Configurações de ambiente para o SharePoint
ENV PASTA_DADOS=/app/dados_sharepoint
# O VOLUME no Dockerfile é informativo, o mapeamento real ocorre no docker-compose.yml
VOLUME /app/dados_sharepoint

# 10. Comando para iniciar (usando o app.py conforme seu log anterior)
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
