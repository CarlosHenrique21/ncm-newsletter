"""
Orquestração ADK do pipeline da Newsletter de NCM.

Fluxo sequencial (sem invenção em nenhuma etapa):

  researcher  → busca notícias REAIS de NCM via Google Custom Search e salva.
  writer      → resume cada achado em texto claro + pontos principais.
  validator   → reconfere cada item na busca, descarta o não confirmado e
                grava a newsletter do dia (JSON + Markdown) para o site.
"""
from __future__ import annotations

import structlog
from google.adk.agents import SequentialAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part

from agents import researcher_agent, validator_agent, writer_agent
from core.state import NewsletterInput

logger = structlog.get_logger()

APP_NAME = "ncm_newsletter"

newsletter_pipeline = SequentialAgent(
    name="newsletter_pipeline",
    description="Pipeline diário de newsletter de NCM: pesquisa → redação → validação.",
    sub_agents=[
        researcher_agent,
        writer_agent,
        validator_agent,
    ],
)

_session_service = InMemorySessionService()

_runner = Runner(
    agent=newsletter_pipeline,
    app_name=APP_NAME,
    session_service=_session_service,
)


async def run_newsletter(payload: NewsletterInput) -> dict:
    """Cria a sessão ADK, executa o pipeline e devolve o estado final."""
    session_id = payload.run_id
    initial_state = payload.to_session_state()

    await _session_service.create_session(
        app_name=APP_NAME,
        user_id="api",
        session_id=session_id,
        state=initial_state,
    )

    logger.info("newsletter_started", run_id=session_id, date=payload.date, topics=payload.topics)

    kick_off = Content(
        role="user",
        parts=[Part(text=(
            f"Gere a newsletter de NCM do dia {payload.date}.\n"
            f"Tópicos de pesquisa: {payload.topics}"
        ))],
    )

    async for _event in _runner.run_async(
        user_id="api",
        session_id=session_id,
        new_message=kick_off,
    ):
        pass

    final_session = await _session_service.get_session(
        app_name=APP_NAME,
        user_id="api",
        session_id=session_id,
    )
    final_state: dict = dict(final_session.state) if final_session else initial_state
    logger.info("newsletter_completed", run_id=session_id, status=final_state.get("status"))
    return final_state
