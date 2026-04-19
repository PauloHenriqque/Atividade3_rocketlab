# 🚀 E-Commerce Analytics Agent

Agente **Text-to-SQL** para análise de dados de e-commerce utilizando **Gemini 2.5 Flash** como LLM.  
Desenvolvido para a atividade GenAI do **Rocket Lab 2026 — Visagio**.

---

## 🗂️ Estrutura do Projeto

```
ecommerce-agent/
├── app/
│   ├── agent.py        # Núcleo do agente Text-to-SQL + guardrails + CLI
│   └── main.py         # API REST com FastAPI
├── notebooks/
│   └── analise_ecommerce.ipynb  # Notebook com todas as análises + gráficos
├── banco.db            # ← Copie o arquivo aqui (não incluído no repo)
├── requirements.txt
├── .env.example
└── README.md
```

---

## ⚙️ Pré-requisitos

- Python 3.10+
- Uma chave de API do Google Gemini ([obter aqui](https://aistudio.google.com/app/apikey))
- O arquivo `banco.db` na raiz do projeto

---

## 🚀 Instalação Passo a Passo

### 1. Clone o repositório

```bash
git clone https://github.com/seu-usuario/ecommerce-agent.git
cd ecommerce-agent
```

### 2. Crie e ative um ambiente virtual

```bash
python -m venv .venv

# Linux / macOS
source .venv/bin/activate

# Windows
.venv\Scripts\activate
```

### 3. Instale as dependências

```bash
pip install -r requirements.txt
```

### 4. Configure as variáveis de ambiente

```bash
cp .env.example .env
```

Edite o arquivo `.env` e preencha com sua chave:

```env
GEMINI_API_KEY=sua_chave_api_aqui
DB_PATH=banco.db
```

### 5. Coloque o banco de dados na raiz do projeto

```bash
# Certifique-se de que banco.db está em ecommerce-agent/banco.db
ls banco.db  # deve existir
```

---

## ▶️ Como Executar

### Opção A — Interface de linha de comando (CLI)

```bash
cd app
python agent.py
```

Digite perguntas em linguagem natural, por exemplo:

```
🔍 Pergunta: Quais são os 10 produtos mais vendidos?
🔍 Pergunta: Qual a receita total por categoria?
🔍 Pergunta: Qual o percentual de entregas no prazo por estado?
🔍 Pergunta: sair
```

---

### Opção B — API REST com FastAPI

```bash
cd app
uvicorn main:app --reload --port 8000
```

Acesse a documentação interativa (Swagger UI):  
👉 [http://localhost:8000/docs](http://localhost:8000/docs)

**Endpoints disponíveis:**

| Método | Endpoint   | Descrição                                   |
|--------|-----------|---------------------------------------------|
| GET    | `/`        | Health check                               |
| POST   | `/query`   | Envia uma pergunta e recebe análise + SQL  |
| GET    | `/exemplos`| Lista perguntas de exemplo                 |

**Exemplo de request:**

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"pergunta": "Quais são os 10 produtos mais vendidos?"}'
```

**Exemplo de resposta:**

```json
{
  "pergunta": "Quais são os 10 produtos mais vendidos?",
  "sql": "SELECT p.nome_produto, COUNT(*) AS total_vendas ...",
  "explicacao_sql": "Conta as ocorrências de cada produto...",
  "resultado": [...],
  "total_linhas": 10,
  "analise": "Os 10 produtos mais vendidos são...",
  "resumo": "Cama mesa e banho lidera com X vendas.",
  "erro": null
}
```

---

### Opção C — Jupyter Notebook (recomendado para análise visual)

```bash
jupyter notebook notebooks/analise_ecommerce.ipynb
```

O notebook cobre todas as categorias de análise:

- 📈 **Vendas e Receita** — Top 10 produtos, receita por categoria, evolução mensal
- 🚚 **Entrega e Logística** — Pedidos por status, % no prazo por estado, atraso médio
- ⭐ **Satisfação** — Distribuição de notas, top 10 vendedores por avaliação
- 👥 **Consumidores** — Volume e ticket médio por estado
- 🏪 **Vendedores e Produtos** — Top produtos por estado, categorias com avaliação negativa
- 💬 **Chat interativo** — Faça qualquer pergunta ao agente

---

## 🔒 Guardrails de Segurança

O agente implementa as seguintes proteções:

- ✅ **Apenas operações de leitura** — Qualquer tentativa de `INSERT`, `UPDATE`, `DELETE`, `DROP`, etc. é bloqueada antes de chegar ao banco.
- ✅ **Validação de primeira palavra** — A query deve obrigatoriamente começar com `SELECT`.
- ✅ **Scan de keywords perigosas** — Regex verifica toda a query em busca de comandos destrutivos.
- ✅ **Retry automático** — Se o SQL gerado falhar, o agente envia o erro ao modelo para que ele corrija.
- ✅ **Limitação de contexto** — Resultados são limitados a 50 linhas enviadas ao modelo (evita estouro de token).

---

## 🏗️ Arquitetura

```
Pergunta (PT-BR)
      │
      ▼
┌─────────────┐   prompt + schema   ┌───────────────────┐
│ EcommerceAgent │ ────────────────► │ Gemini 2.5 Flash  │
│             │ ◄──────────────────  │  (JSON mode)      │
└─────────────┘   { sql, explicacao } └───────────────────┘
      │
      ▼ SQL (somente SELECT)
┌─────────────┐
│  Guardrails │ ← bloqueia DDL/DML
└─────────────┘
      │
      ▼
┌─────────────┐
│  SQLite3 DB │ → rows[]
└─────────────┘
      │
      ▼ resultado JSON
┌─────────────────────┐
│ Gemini 2.5 Flash    │ → análise, resumo, insights
│ (análise dos dados) │
└─────────────────────┘
      │
      ▼
Resposta Final (análise + SQL + dados)
```

---

## 📦 Stack Utilizada

| Componente       | Tecnologia                   |
|-----------------|------------------------------|
| LLM              | Gemini 2.5 Flash             |
| Framework        | `google-generativeai` (SDK)  |
| Banco de Dados   | SQLite3 (embutido no Python) |
| API REST         | FastAPI + Uvicorn            |
| Análise/Gráficos | Pandas + Matplotlib + Seaborn|
| Notebook         | Jupyter                      |
| Linguagem        | Python 3.10+                 |

---

## 💡 Exemplos de Perguntas

```
# Vendas
"Quais são os 10 produtos mais vendidos?"
"Qual é a receita total por categoria de produto?"
"Qual foi a receita mensal ao longo de 2018?"

# Logística
"Qual a quantidade de pedidos por status?"
"Qual o % de pedidos entregues no prazo por estado?"
"Quais estados têm maior atraso médio?"

# Satisfação
"Qual é a média de avaliação geral?"
"Quais são os 10 vendedores com melhor avaliação média?"

# Consumidores
"Quais estados têm maior volume de pedidos e maior ticket médio?"

# Vendedores / Produtos
"Quais produtos são mais vendidos no estado de SP?"
"Quais categorias têm maior taxa de avaliação negativa?"
```

---

## 📝 Licença

Projeto desenvolvido para fins acadêmicos — Rocket Lab 2026 / Visagio.
