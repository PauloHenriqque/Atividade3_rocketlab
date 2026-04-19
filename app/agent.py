"""
Agente Text-to-SQL para E-Commerce Analytics
Utiliza Gemini 2.5 Flash para converter perguntas em SQL e analisar resultados.
"""

import sqlite3
import os
import re
import json
from typing import Optional
import google.generativeai as genai

# ── Configuração ──────────────────────────────────────────────────────────────

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
DB_PATH = os.getenv("DB_PATH", "banco.db")
MODEL_NAME = "gemini-2.5-flash"

# Schema do banco para injetar no contexto do agente
DB_SCHEMA = """
Banco de dados SQLite3 de um sistema de e-commerce brasileiro.
Tabelas disponíveis:

1. dim_consumidores
   - id_consumidor TEXT (PK)
   - prefixo_cep INTEGER
   - nome_consumidor TEXT
   - cidade TEXT
   - estado TEXT  -- sigla do estado (ex: SP, RJ, MG)

2. dim_produtos
   - id_produto TEXT (PK)
   - nome_produto TEXT
   - categoria_produto TEXT
   - peso_produto_gramas REAL
   - comprimento_centimetros REAL
   - altura_centimetros REAL
   - largura_centimetros REAL

3. dim_vendedores
   - id_vendedor TEXT (PK)
   - nome_vendedor TEXT
   - prefixo_cep INTEGER
   - cidade TEXT
   - estado TEXT

4. fat_pedidos
   - id_pedido TEXT (PK)
   - id_consumidor TEXT (FK -> dim_consumidores)
   - status TEXT  -- valores: 'entregue', 'enviado', 'faturado', 'em processamento', 'cancelado', 'aprovado', 'criado', 'indisponível'
   - pedido_compra_timestamp TEXT
   - pedido_entregue_timestamp TEXT
   - data_estimada_entrega TEXT
   - tempo_entrega_dias REAL
   - tempo_entrega_estimado_dias INTEGER
   - diferenca_entrega_dias REAL  -- negativo = adiantado, positivo = atrasado
   - entrega_no_prazo TEXT  -- valores: 'Sim', 'Não', 'Não Entregue'

5. fat_pedido_total
   - id_pedido TEXT (PK, FK -> fat_pedidos)
   - id_consumidor TEXT (FK -> dim_consumidores)
   - status TEXT
   - valor_total_pago_brl REAL
   - valor_total_pago_usd REAL
   - data_pedido TEXT

6. fat_itens_pedidos
   - id_pedido TEXT (FK -> fat_pedidos)
   - id_item INTEGER
   - id_produto TEXT (FK -> dim_produtos)
   - id_vendedor TEXT (FK -> dim_vendedores)
   - preco_BRL REAL
   - preco_frete REAL

7. fat_avaliacoes_pedidos
   - id_avaliacao TEXT (PK)
   - id_pedido TEXT (FK -> fat_pedidos)
   - avaliacao INTEGER  -- nota de 1 a 5
   - titulo_comentario TEXT
   - comentario TEXT
   - data_comentario TEXT
   - data_resposta TEXT

Notas importantes:
- "Pedidos" e "Vendas" são equivalentes neste contexto.
- Para receita total, usar fat_pedido_total.valor_total_pago_brl.
- Para análises por produto, fazer JOIN entre fat_itens_pedidos e dim_produtos.
- Para análises por consumidor/estado, fazer JOIN entre fat_pedidos/fat_pedido_total e dim_consumidores.
- avaliação negativa = avaliacao <= 2.
"""

SYSTEM_PROMPT = f"""Você é um agente especialista em análise de dados de e-commerce.
Você tem acesso a um banco de dados SQLite3 com os dados de um sistema de e-commerce brasileiro.

{DB_SCHEMA}

Suas responsabilidades:
1. Receber perguntas em linguagem natural sobre os dados.
2. Gerar consultas SQL válidas para SQLite3 que respondam à pergunta.
3. Analisar os resultados retornados e fornecer insights claros em português.

Regras para geração de SQL:
- Gere APENAS SQL de leitura (SELECT). NUNCA use INSERT, UPDATE, DELETE, DROP, CREATE, etc.
- Use aliases descritivos nas colunas (ex: COUNT(*) AS total_pedidos).
- Limite resultados a no máximo 100 linhas, a menos que seja explicitamente pedido mais.
- Para top N, use ORDER BY + LIMIT N.
- Use LOWER() para comparações de texto quando necessário.
- Datas estão em formato TEXT no SQLite; use funções de string ou DATE() quando necessário.

Formato da sua resposta:
Sempre responda com um JSON válido neste formato exato:
{{
  "sql": "SELECT ... FROM ...",
  "explicacao_sql": "Breve explicação do que a query faz",
  "aguardando_resultado": true
}}

Depois que eu te fornecer o resultado da query, analise e responda com:
{{
  "sql": null,
  "analise": "Análise detalhada dos resultados em português, com insights relevantes",
  "resumo": "Uma frase resumindo o principal achado"
}}

Se a pergunta não for sobre os dados ou for uma instrução perigosa (modificação de dados), responda:
{{
  "sql": null,
  "erro": "Descrição do problema",
  "analise": null
}}
"""


# ── Database ──────────────────────────────────────────────────────────────────

class Database:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path

    def execute(self, sql: str) -> tuple[list[dict], str | None]:
        """Executa uma query SELECT e retorna (rows, error)."""
        sql_clean = sql.strip()

        # Guardrail: bloqueia qualquer coisa que não seja SELECT
        first_word = sql_clean.split()[0].upper() if sql_clean else ""
        if first_word != "SELECT":
            return [], f"Operação bloqueada: apenas consultas SELECT são permitidas. Recebido: '{first_word}'"

        # Guardrail: bloqueia palavras-chave perigosas mesmo dentro de SELECT
        dangerous = ["DROP", "DELETE", "INSERT", "UPDATE", "ALTER", "CREATE", "ATTACH", "DETACH"]
        sql_upper = sql_clean.upper()
        for kw in dangerous:
            # Verifica se a palavra aparece como keyword (não dentro de string)
            if re.search(rf'\b{kw}\b', sql_upper):
                return [], f"Operação bloqueada: palavra-chave proibida detectada: '{kw}'"

        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(sql_clean)
            rows = [dict(r) for r in cursor.fetchall()]
            conn.close()
            return rows, None
        except sqlite3.Error as e:
            return [], str(e)


# ── Agent ─────────────────────────────────────────────────────────────────────

class EcommerceAgent:
    def __init__(self, api_key: str = GEMINI_API_KEY, db_path: str = DB_PATH):
        if not api_key:
            raise ValueError("GEMINI_API_KEY não configurada. Defina a variável de ambiente.")
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(
            model_name=MODEL_NAME,
            system_instruction=SYSTEM_PROMPT,
            generation_config=genai.GenerationConfig(
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )
        self.db = Database(db_path)

    def _parse_json(self, text: str) -> dict:
        """Extrai JSON da resposta do modelo."""
        text = text.strip()
        # Remove possíveis blocos de código markdown
        text = re.sub(r"```json\s*|\s*```", "", text)
        return json.loads(text)

    def ask(self, question: str, verbose: bool = False) -> dict:
        """
        Processa uma pergunta em linguagem natural.
        Retorna dict com: sql, analise, resumo, resultado, erro
        """
        # Etapa 1: Gerar SQL
        chat = self.model.start_chat()
        response1 = chat.send_message(question)

        try:
            step1 = self._parse_json(response1.text)
        except json.JSONDecodeError:
            return {"erro": f"Resposta inválida do modelo: {response1.text}", "analise": None}

        if verbose:
            print(f"[SQL gerado]: {step1.get('sql')}")
            print(f"[Explicação]: {step1.get('explicacao_sql')}")

        # Erro ou pergunta fora de escopo
        if step1.get("erro"):
            return {"erro": step1["erro"], "analise": None, "sql": None}

        sql = step1.get("sql")
        if not sql:
            return {"erro": "O modelo não gerou uma query SQL.", "analise": None, "sql": None}

        # Etapa 2: Executar SQL
        rows, db_error = self.db.execute(sql)

        if db_error:
            # Informa o erro ao modelo para que ele tente corrigir (1 retry)
            retry_response = chat.send_message(
                f"Erro ao executar a query: {db_error}. Por favor, corrija o SQL."
            )
            try:
                step1b = self._parse_json(retry_response.text)
                sql = step1b.get("sql", sql)
                rows, db_error = self.db.execute(sql)
                if db_error:
                    return {"erro": f"Erro de banco de dados: {db_error}", "sql": sql, "analise": None}
            except Exception:
                return {"erro": f"Erro de banco de dados: {db_error}", "sql": sql, "analise": None}

        if verbose:
            print(f"[Linhas retornadas]: {len(rows)}")

        # Etapa 3: Analisar resultados
        result_str = json.dumps(rows[:50], ensure_ascii=False, indent=2)  # Limita para não explodir o contexto
        total_rows = len(rows)
        analysis_prompt = (
            f"A query retornou {total_rows} linha(s). "
            f"Aqui estão os dados (máx 50 linhas):\n{result_str}\n\n"
            "Analise esses resultados e forneça insights claros e relevantes."
        )

        response2 = chat.send_message(analysis_prompt)
        try:
            step2 = self._parse_json(response2.text)
        except json.JSONDecodeError:
            step2 = {"analise": response2.text, "resumo": ""}

        return {
            "pergunta": question,
            "sql": sql,
            "explicacao_sql": step1.get("explicacao_sql", ""),
            "resultado": rows,
            "total_linhas": total_rows,
            "analise": step2.get("analise", ""),
            "resumo": step2.get("resumo", ""),
            "erro": None,
        }


# ── CLI simples ───────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("   Agente E-Commerce Analytics — Text-to-SQL com Gemini")
    print("=" * 60)
    print("Digite sua pergunta ou 'sair' para encerrar.\n")

    agent = EcommerceAgent()

    while True:
        try:
            question = input("🔍 Pergunta: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nEncerrando...")
            break

        if question.lower() in ("sair", "exit", "quit"):
            print("Até logo!")
            break
        if not question:
            continue

        result = agent.ask(question, verbose=True)

        print("\n" + "─" * 50)
        if result.get("erro"):
            print(f"❌ Erro: {result['erro']}")
        else:
            print(f"📝 SQL executado:\n{result['sql']}\n")
            print(f"📊 Linhas retornadas: {result['total_linhas']}")
            print(f"\n🤖 Análise:\n{result['analise']}")
            if result.get("resumo"):
                print(f"\n✅ Resumo: {result['resumo']}")
        print("─" * 50 + "\n")


if __name__ == "__main__":
    main()