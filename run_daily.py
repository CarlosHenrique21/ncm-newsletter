"""
CLI para gerar a newsletter do dia (ideal para cron/agendador).

Uso:
    python run_daily.py                 # data de hoje (UTC)
    python run_daily.py 2026-06-15      # data específica
"""
from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timezone

from core.orchestrator import run_newsletter
from core.state import NewsletterInput


async def _main() -> None:
    date = sys.argv[1] if len(sys.argv) > 1 else datetime.now(timezone.utc).date().isoformat()
    run_id = f"ncm-{date}-{datetime.now(timezone.utc).strftime('%H%M%S')}"

    state = await run_newsletter(NewsletterInput(run_id=run_id, date=date))

    nl = state.get("final_newsletter", {})
    print(f"\nStatus: {state.get('status')}")
    print(f"Verificadas: {nl.get('total_verified', 0)} | Rejeitadas: {nl.get('total_rejected', 0)}")
    print(f"Arquivos em: ./output/newsletters/newsletter-{date}.(json|md)")


if __name__ == "__main__":
    asyncio.run(_main())
