"""Rotas HTTP para disparar e consultar a newsletter de NCM."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.config import settings
from core.orchestrator import run_newsletter
from core.state import NewsletterInput

router = APIRouter(prefix="/newsletter", tags=["newsletter"])


class GenerateRequest(BaseModel):
    date: str | None = None
    topics: list[str] | None = None


@router.post("/generate")
async def generate(req: GenerateRequest) -> dict:
    """Dispara o pipeline completo (pesquisa → redação → validação)."""
    now = datetime.now(timezone.utc)
    date = req.date or now.date().isoformat()
    run_id = f"ncm-{date}-{now.strftime('%H%M%S')}"

    payload = NewsletterInput(
        run_id=run_id,
        date=date,
        **({"topics": req.topics} if req.topics else {}),
    )
    state = await run_newsletter(payload)

    return {
        "run_id": run_id,
        "date": date,
        "status": state.get("status"),
        "newsletter": state.get("final_newsletter", {}),
    }


def _load_all_newsletters() -> list[dict]:
    """Lê todos os JSONs de newsletter da pasta de saída, mais novo primeiro."""
    out_dir = settings.output_dir
    if not os.path.isdir(out_dir):
        return []
    docs: list[dict] = []
    for name in os.listdir(out_dir):
        if not (name.startswith("newsletter-") and name.endswith(".json")):
            continue
        path = os.path.join(out_dir, name)
        try:
            with open(path, encoding="utf-8") as f:
                docs.append(json.load(f))
        except (json.JSONDecodeError, OSError):
            continue
    docs.sort(key=lambda d: d.get("date", ""), reverse=True)
    return docs


# IMPORTANTE: rotas estáticas (`/days`, `/feed`) precisam vir ANTES de `/{date}`,
# senão "days"/"feed" seriam capturados como se fossem uma data.
@router.get("/days")
def list_days() -> dict:
    """Lista os dias disponíveis (resumo de cada newsletter), mais novo primeiro.

    Usado pela página "Dias" e pela home do frontend.
    """
    days = [
        {
            "date": d.get("date", ""),
            "generated_at": d.get("generated_at", ""),
            "total_verified": d.get("total_verified", len(d.get("items", []))),
            "total_rejected": d.get("total_rejected", 0),
            "items_count": len(d.get("items", [])),
            "titles": [i.get("title", "") for i in d.get("items", [])][:4],
        }
        for d in _load_all_newsletters()
    ]
    return {"count": len(days), "days": days}


@router.get("/feed")
def feed() -> dict:
    """Devolve TODOS os itens de todas as datas, achatados e com a `date` anexada.

    Base para o feed de notícias e os filtros do frontend.
    """
    items: list[dict] = []
    for d in _load_all_newsletters():
        date = d.get("date", "")
        for it in d.get("items", []):
            items.append({**it, "date": date})

    # Agregados úteis para montar os filtros no cliente.
    sources = sorted({i.get("source_name", "") for i in items if i.get("source_name")})
    ncms = sorted({c for i in items for c in i.get("ncm_codes", []) if c})
    return {
        "count": len(items),
        "items": items,
        "sources": sources,
        "ncm_codes": ncms,
    }


@router.get("/{date}")
def get_newsletter(date: str) -> dict:
    """Devolve a newsletter já gerada de uma data (YYYY-MM-DD)."""
    path = os.path.join(settings.output_dir, f"newsletter-{date}.json")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Newsletter não encontrada para esta data.")
    with open(path, encoding="utf-8") as f:
        return json.load(f)
