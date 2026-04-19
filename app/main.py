"""
FastAPI Backend — Agente Text-to-SQL E-Commerce
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Any
import os

from agent import EcommerceAgent

app = FastAPI(
    title="E-Commerce Analytics Agent",
    description="Agente Text-to-SQL para análise de dados de e-commerce usando Gemini 2.5 Flash",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Instancia o agente uma vez (evita recriar a cada request)
_agent: Optional[EcommerceAgent] = None

def get_agent() -> EcommerceAgent:
    global _agent
    if _agent is None:
        api_key = os.getenv("GEMINI_API_KEY", "")
        db_path = os.getenv("DB_PATH", "banco.db")
        _agent = EcommerceAgent(api_key=api_key, db_path=db_path)
    return _agent


# ── Schemas ───────────────────────────────────────────────────────────────────

class QueryRequest(BaseModel):
    pergunta: str
    verbose: bool = False


class QueryResponse(BaseModel):
    pergunta: str
    sql: Optional[str]
    explicacao_sql: Optional[str]
    resultado: Optional[list[dict[str, Any]]]
    total_linhas: Optional[int]
    analise: Optional[str]
    resumo: Optional[str]
    erro: Optional[str]


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "message": "E-Commerce Analytics Agent está rodando 🚀"}


@app.get("/health", tags=["Health"])
def health():
    return {"status": "healthy"}


@app.post("/query", response_model=QueryResponse, tags=["Analytics"])
def query(body: QueryRequest):
    """
    Recebe uma pergunta em linguagem natural e retorna:
    - A query SQL gerada
    - Os dados resultantes
    - Uma análise/insight gerado pelo Gemini
    """
    try:
        agent = get_agent()
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))

    result = agent.ask(body.pergunta, verbose=body.verbose)
    return QueryResponse(**result)


@app.get("/exemplos", tags=["Analytics"])
def exemplos():
    """Retorna exemplos de perguntas que podem ser feitas ao agente."""
    return {
        "exemplos": [
            "Quais são os 10 produtos mais vendidos?",
            "Qual é a receita total por categoria de produto?",
            "Qual a quantidade de pedidos por status?",
            "Qual o percentual de pedidos entregues no prazo por estado?",
            "Qual é a média de avaliação geral dos pedidos?",
            "Quais são os 10 vendedores com melhor avaliação média?",
            "Quais estados têm maior volume de pedidos e maior ticket médio?",
            "Quais estados têm maior atraso médio nas entregas?",
            "Quais produtos são mais vendidos no estado de SP?",
            "Quais categorias têm maior taxa de avaliação negativa?",
        ]
    }
