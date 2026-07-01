"""
Modelos de estado da newsletter de NCM.

O ADK passa estado entre agentes via ToolContext.state (um dict simples).
Estes modelos Pydantic são usados na fronteira da API para validação e
serialização, e como helpers tipados ao ler/escrever a sessão ADK.

Chaves da sessão ADK (todas strings):
  run_id, date, query, raw_findings, newsletter_items,
  final_newsletter, status, messages

REGRA DE OURO ANTI-ALUCINAÇÃO:
  Nenhum item pode existir sem `source_url`. Todo item da newsletter final
  precisa de `verified == True`, atribuído SOMENTE pelo validador após
  reconferir a fonte via API de busca do Google.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class NewsFinding(BaseModel):
    """Resultado bruto vindo DIRETAMENTE da API de busca. Nunca inventado."""

    title: str
    url: str
    source: str = ""           # domínio/veículo (displayLink)
    snippet: str = ""          # trecho retornado pela API
    published_hint: str = ""   # pista de data, quando a API fornece
    query: str = ""            # consulta que originou o achado


class NewsletterItem(BaseModel):
    """Item redigido pelo Redator e auditado pelo Validador."""

    title: str
    summary: str = ""                       # resumo claro e objetivo
    context: str = ""                       # histórico + visão geral de como o tema
                                            # funciona no Brasil (passado→presente),
                                            # a jornada/processo e a conexão com o
                                            # dia a dia — condicional, só quando faz
                                            # sentido atrelar a notícia a esse pano de fundo
    key_points: list[str] = Field(default_factory=list)  # pontos principais
    impact: str = ""                        # impacto prático (impostos/NCM/custos)
                                            # — só quando a notícia tem efeito direto
    ncm_codes: list[str] = Field(default_factory=list)   # NCMs citados, se houver
    source_url: str                         # OBRIGATÓRIO — rastreabilidade
    source_name: str = ""
    published_hint: str = ""

    # Preenchidos pelo Validador:
    verified: bool = False
    verification_note: str = ""
    rejected: bool = False
    rejection_reason: str = ""


class DailyNewsletter(BaseModel):
    """Newsletter final do dia, pronta para envio ao site."""

    date: str                               # YYYY-MM-DD
    generated_at: str = ""                  # ISO timestamp
    items: list[NewsletterItem] = Field(default_factory=list)
    total_verified: int = 0
    total_rejected: int = 0


Status = Literal["pending", "researched", "written", "validated", "failed"]


def clean_impact(text: str) -> str:
    """Sanea o campo `impact`: zera frases curtas/quebradas demais para valer.

    Um impacto útil é uma frase completa sobre um efeito concreto. Fragmentos
    como "Aquela que está no despacho..." ou textos com pouquíssimas palavras
    são descartados (viram "") em vez de poluir a newsletter.
    """
    t = (text or "").strip()
    if len(t) < 30 or len(t.split()) < 5:
        return ""
    return t


def clean_context(text: str) -> str:
    """Sanea o campo `context`: descarta fragmentos curtos demais para valer.

    O contexto é um pano de fundo (histórico + como o tema funciona no Brasil +
    conexão com o dia a dia). É opcional; quando vem curto/quebrado demais para
    informar de fato, vira "" em vez de poluir a newsletter. O limite é um pouco
    maior que o do impacto porque um contexto útil é necessariamente mais longo.
    """
    t = (text or "").strip()
    if len(t) < 80 or len(t.split()) < 15:
        return ""
    return t


class AgentMessage(BaseModel):
    agent: str
    content: str
    role: Literal["assistant", "system"] = "assistant"


class NewsletterInput(BaseModel):
    """Entrada na fronteira da API para disparar uma execução."""

    run_id: str
    date: str
    topics: list[str] = Field(
        default_factory=lambda: [
            # NCM e classificação fiscal
            "classificação fiscal NCM",
            "alteração NCM Receita Federal",
            "atualização tabela TIPI NCM",
            "Comitê Gestor NCM Camex resolução",
            "novos produtos classificação NCM",
            # COMEX, importação, exportação e logística
            "atualização COMEX importação exportação",
            "novas regras comércio exterior Brasil",
            "mudanças logística importação exportação",
            "alíquota imposto de importação alteração",
            # Receita Federal e tributação
            "atualização Receita Federal comércio exterior",
            "mudanças tributárias importação exportação empresas",
            # Análises de impacto e proteção contra multas
            "impacto de impostos e transações no mercado importação",
            "como evitar multa classificação fiscal NCM",
            "como se proteger autuação fiscal comércio exterior",
        ]
    )

    def to_session_state(self) -> dict:
        return {
            "run_id": self.run_id,
            "date": self.date,
            "topics": self.topics,
            "query": "",
            "raw_findings": [],
            "newsletter_items": [],
            "final_newsletter": {},
            "status": "pending",
            "messages": [],
        }
