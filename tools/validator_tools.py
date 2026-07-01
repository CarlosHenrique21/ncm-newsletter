"""
Tools do Validador: marcam cada item como verificado/rejeitado e gravam a
newsletter final do dia em disco (JSON + Markdown), pronta para o site.
Apenas itens com `verified == True` entram no arquivo final.
"""
from __future__ import annotations

import json
import os

from google.adk.tools import ToolContext

from core.config import settings
from core.state import DailyNewsletter, NewsletterItem, clean_context, clean_impact


def mark_item_verdict(
    source_url: str,
    verified: bool,
    note: str,
    corrected_impact: str,
    corrected_context: str,
    tool_context: ToolContext,
) -> dict:
    """
    Registra o veredito do Validador para UM item (identificado por source_url)
    e fixa o texto FINAL do campo de impacto.

    Use SOMENTE após chamar `verify_news_source`. Se a fonte não foi
    confirmada pela busca, marque verified=False — nunca publique no escuro.

    Args:
        source_url: URL do item já gravado em newsletter_items.
        verified: True somente se a busca confirmou a notícia e a fonte.
        note: justificativa curta do veredito (o que confirmou/derrubou).
        corrected_impact: o texto FINAL do campo "Como isso te afeta". Se o
            impacto atual do item estiver bom, repita-o aqui. Se estiver
            quebrado/incompleto (ex.: fragmento sem verbo de efeito) ou não
            sustentado pela fonte, passe uma versão corrigida OU "" para removê-lo.
        corrected_context: o texto FINAL do campo "Contexto e histórico" (pano de
            fundo de como o tema funciona no Brasil + histórico + dia a dia). Se o
            contexto do item já é correto e estrutural, repita-o. Se introduzir
            fatos específicos da notícia que NÃO estão na fonte (números, datas,
            eventos), reescreva mantendo só a explicação estrutural OU passe "".
            Se o item não tinha contexto, passe "". Limpar/aparar o contexto NÃO
            reprova o item.
        tool_context: contexto ADK.

    Returns:
        dict de confirmação com o estado atual do item.
    """
    items: list[dict] = tool_context.state.get("newsletter_items", [])
    target = None
    for i in items:
        if i.get("source_url") == source_url:
            i["verified"] = bool(verified)
            i["verification_note"] = note.strip()
            i["rejected"] = not bool(verified)
            i["rejection_reason"] = "" if verified else note.strip()
            i["impact"] = clean_impact(corrected_impact)
            i["context"] = clean_context(corrected_context)
            target = i
            break

    tool_context.state["newsletter_items"] = items
    if target is None:
        return {"ok": False, "error": "source_url não encontrado em newsletter_items."}
    return {"ok": True, "source_url": source_url, "verified": target["verified"]}


def save_daily_newsletter(tool_context: ToolContext) -> dict:
    """
    Monta a newsletter final SOMENTE com itens verificados e grava em disco
    (JSON + Markdown) na pasta de saída, pronta para envio ao site.

    Chame esta tool por ÚLTIMO, depois de dar veredito em todos os itens.

    Returns:
        dict com caminhos dos arquivos e contagens.
    """
    date: str = tool_context.state.get("date", "")
    items_raw: list[dict] = tool_context.state.get("newsletter_items", [])

    verified = [NewsletterItem(**i) for i in items_raw if i.get("verified")]
    rejected_count = sum(1 for i in items_raw if not i.get("verified"))

    newsletter = DailyNewsletter(
        date=date,
        items=verified,
        total_verified=len(verified),
        total_rejected=rejected_count,
    )

    os.makedirs(settings.output_dir, exist_ok=True)
    json_path = os.path.join(settings.output_dir, f"newsletter-{date}.json")
    md_path = os.path.join(settings.output_dir, f"newsletter-{date}.md")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(newsletter.model_dump(), f, ensure_ascii=False, indent=2)

    with open(md_path, "w", encoding="utf-8") as f:
        f.write(_render_markdown(newsletter))

    tool_context.state["final_newsletter"] = newsletter.model_dump()
    tool_context.state["status"] = "validated"

    return {
        "ok": True,
        "json_path": json_path,
        "md_path": md_path,
        "total_verified": len(verified),
        "total_rejected": rejected_count,
    }


def _render_markdown(nl: DailyNewsletter) -> str:
    lines = [f"# Newsletter NCM — {nl.date}", ""]
    if not nl.items:
        lines.append("_Nenhuma notícia verificada hoje._")
        return "\n".join(lines)

    for idx, item in enumerate(nl.items, 1):
        lines.append(f"## {idx}. {item.title}")
        if item.ncm_codes:
            lines.append(f"**NCM:** {', '.join(item.ncm_codes)}")
        lines.append("")
        lines.append(item.summary)
        lines.append("")
        if item.context:
            lines.append("**Contexto e histórico:**")
            lines.append(item.context)
            lines.append("")
        if item.key_points:
            lines.append("**Pontos principais:**")
            lines.extend(f"- {p}" for p in item.key_points)
            lines.append("")
        if item.impact:
            lines.append(f"**Como isso te afeta:** {item.impact}")
            lines.append("")
        lines.append(f"**Fonte:** [{item.source_name or item.source_url}]({item.source_url})")
        lines.append("")
        lines.append("---")
        lines.append("")
    return "\n".join(lines)
