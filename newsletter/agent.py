"""App ADK para `adk web` / `adk run`.

Mora numa subpasta com nome de identificador Python válido (`newsletter`)
porque o `adk web` usa o nome da pasta como nome de módulo — e a pasta raiz
do projeto tem hífen (`ncm-newsletter`), que é inválido como módulo.

Rode a partir da RAIZ do projeto:  `uv run adk web`
"""
from core.orchestrator import newsletter_pipeline

# O adk web/run espera um BaseAgent aqui. O newsletter_pipeline (SequentialAgent)
# já é um BaseAgent, então o expomos diretamente.
root_agent = newsletter_pipeline
