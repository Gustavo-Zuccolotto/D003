# Smart Saving Docol

## 1. Introdução

Este projeto foi desenvolvido pela NEO para automatizar o processo de cálculo de *saving* da Docol, substituindo um fluxo de trabalho anteriormente manual, exaustivo e suscetível a erros. A metodologia de cálculo era dividida em duas frentes, **Itens** e **Louças**, cada uma com peculiaridades e dependências de múltiplos indicadores econômicos que eram coletados manualmente.

A aplicação **Smart Saving** centraliza e automatiza todo o processo:
1.  Coleta indicadores econômicos atualizados via web scraping.
2.  Executa os cálculos de *saving* com base nas regras de negócio específicas para Itens e Louças.
3.  Consolida os resultados em relatórios Excel e Google Sheets, facilitando a análise e a tomada de decisão.

## 2. Funcionalidades Principais

* **Cálculo de Saving Bimodal:** Módulos de cálculo distintos e especializados para as categorias "Itens" e "Louças", respeitando suas diferentes metodologias.
* **Coleta Automatizada de Indicadores:** Utiliza técnicas de web scraping (`Selenium`, `BeautifulSoup`) para obter em tempo real cotações de metais (LME), taxas de câmbio (PTAX), índices de inflação (IGP-M, IPC China) e outros.
* **Relatórios Consolidados em Excel:** Gera arquivos `.xlsx` completos com abas dedicadas para:
    * O resultado detalhado do mês atual.
    * Um histórico cronológico de todos os savings calculados (`historico`).
    * Um histórico dos indicadores econômicos utilizados (`indicadores`).
* **Integração com Google Sheets:** Sincroniza e faz o backup automático dos resultados e indicadores em uma planilha compartilhada, garantindo a persistência e o acesso colaborativo aos dados.
* **Dashboard Interativo de Histórico:** Após a geração do relatório local, a aplicação exibe um dashboard com a análise do histórico de *saving*, apresentando KPIs, gráficos de evolução, rankings de produtos e métricas por centro de custo.

## 3. Pré-requisitos e Configuração

Para executar a aplicação corretamente, o ambiente a seguir é necessário.

#### 3.1. Estrutura de Diretórios
O projeto deve seguir a estrutura de pastas abaixo:

```
- Smart_Saving_Docol/
  |- app_teste.py
  |- requirements.txt
  |- .streamlit/
  |  |- config.toml
  |- Funções/
  |  |- __init__.py
  |  |- indicadores_economicos.py
  |  |- manipulação_de_arquivos.py
  |  |- ...
  |- Componentes/
  |  |- ...
  |- Compras/
  |  |- Compras_2024.xlsx
  |- Inputs_Manuais/
  |  |- Inputs_Manuais_2025.xlsx
  |- Referencias/
  |  |- Ref_Itens.xlsx
  |- Integração API Google Sheets/
     |- seu_arquivo_de_credenciais.json
```

#### 3.2. Credenciais do Google Sheets
A integração com o Google Sheets requer um arquivo de credenciais de Conta de Serviço (`.json`).

1.  Coloque o arquivo `.json` dentro da pasta `Integração API Google Sheets/`.
2.  Abra a Planilha no Google Sheets que será usada como banco de dados.
3.  Compartilhe a planilha com o endereço de e-mail do cliente que está dentro do seu arquivo `.json` (geralmente no formato `...@...gserviceaccount.com`).

#### 3.3. Dependências do Python
A aplicação requer Python 3.10+ e bibliotecas externas. É **altamente recomendável** usar um ambiente virtual (`venv`) para isolar as dependências do projeto.

1.  **Crie um Ambiente Virtual:** Na pasta raiz do projeto, execute o comando:
    ```bash
    python -m venv .venv
    ```

2.  **Ative o Ambiente Virtual:**
    * **No Windows:**
        ```bash
        .\.venv\Scripts\activate
        ```
    * **No Linux ou macOS:**
        ```bash
        source .venv/bin/activate
        ```

3.  **Instale as Dependências:** Com o ambiente virtual ativado, instale todas as bibliotecas necessárias a partir do arquivo `requirements.txt`:
    ```bash
    pip install -r requirements.txt
    ```

#### 3.4. Dependências do Sistema
* O `Google Chrome` deve estar instalado para que o `Selenium` funcione corretamente. A biblioteca `webdriver-manager` cuidará da instalação e gerenciamento do driver correspondente.

## 4. Metodologia de Cálculo

A lógica central do projeto baseia-se na seguinte premissa:

`Saving = (Preço de Referência de Mercado) - (Preço Efetivamente Pago)`

O cálculo do **Preço de Referência de Mercado** varia conforme a categoria do produto:

* **Saving de Louças:** Utiliza um cálculo mais direto, aplicando variações de indicadores sobre o preço de compra do ano anterior. Os principais indexadores são o **IPC da China** e a **Variação do Dólar**.

* **Saving de Itens:** Emprega um modelo mais complexo de custo, que considera a composição de ligas metálicas, cotações de matérias-primas na LME (Cobre, Zinco, etc.), custos de mão de obra (MDO), custos financeiros (TBF) e outros parâmetros fixos.

## 5. Manual de Uso da Aplicação

1.  **Preparação:** Garanta que todos os pré-requisitos da seção 3 foram atendidos, com os arquivos de input (`Compras`, `Inputs_Manuais`, etc.) corretamente posicionados e formatados.

2.  **Execução:** Abra um terminal na pasta raiz do projeto e execute o comando:
    ```bash
    streamlit run app_teste.py
    ```

3.  **Seleção:** Na tela inicial, selecione o modo de cálculo: **"Saving de Itens"** ou **"Saving de Louças"**.

4.  **Parâmetros:** Escolha o **mês** e o **ano** da análise e carregue o relatório mensal de compras no campo de upload de arquivo.

5.  **Processamento:** Clique no botão **"▶️ Processar Saving"** para iniciar a coleta de indicadores e os cálculos.

6.  **Análise e Exportação:** Após o processamento, os resultados serão exibidos em uma tabela interativa e em KPIs. Utilize os botões **"Salvar Local"** ou **"Salvar no Sheets"** para exportar os dados.

7.  **Dashboard:** Ao salvar o relatório localmente, o **Dashboard Histórico** será exibido na parte inferior da página, permitindo uma análise mais aprofundada dos resultados acumulados.

## 6. Pontos de Atenção

* **Dependência de Web Scraping:** A coleta de indicadores é vulnerável a mudanças na estrutura dos sites-alvo (ex: `ptax.bcb.gov.br`, `shockmetais.com.br`). Tais mudanças exigirão manutenção no código para ajustar os "scrapers".
* **Dependência de Histórico de Compras:** O cálculo de *saving* para um item requer um preço de referência do ano anterior. Itens novos, que não foram comprados no ano anterior, não terão seu *saving* calculado, pois não há base de comparação.
* **Formato dos Arquivos de Input:** A aplicação espera que os arquivos Excel de entrada (`Compras`, `Inputs_Manuais`, etc.) sigam uma estrutura e nomes de colunas pré-definidos. Desvios neste formato podem causar erros durante a execução.
* **Credenciais de API:** O arquivo de credenciais do Google (`.json`) contém informações sensíveis e não deve ser exposto em repositórios públicos. Adicione-o ao seu arquivo `.gitignore`.
* **Conexão com a Internet:** Uma conexão ativa com a internet é indispensável para a coleta de indicadores econômicos e para a sincronização com o Google Sheets.