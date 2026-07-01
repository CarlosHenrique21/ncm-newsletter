"""
Tool do Redator: baixa e extrai o TEXTO COMPLETO de uma matéria já pesquisada,
para que o resumo seja detalhado sem inventar nada — todo conteúdo vem da fonte.

Guard anti-invenção: só permite buscar URLs que já estão em `raw_findings`
(ou seja, que vieram da busca). Não dá pra "abrir" uma URL arbitrária.
"""
from __future__ import annotations

import re

import httpx
from bs4 import BeautifulSoup
from google.adk.tools import ToolContext

_DEFAULT_MAX_CHARS = 2000
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}


def _extract_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript"]):
        tag.decompose()

    main = soup.find("article") or soup.body or soup
    paragraphs = [p.get_text(" ", strip=True) for p in main.find_all("p")]
    text = "\n".join(p for p in paragraphs if len(p) > 40)
    if len(text) < 200:  # fallback p/ páginas sem <p> semântico
        text = main.get_text(" ", strip=True)

    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def fetch_text(url: str, max_chars: int = _DEFAULT_MAX_CHARS) -> str:
    """
    Baixa a matéria e devolve o texto principal extraído (ou "" em qualquer falha).
    Função determinística usada na fase de PESQUISA para enriquecer os achados
    com o conteúdo real, sem depender de um agente.
    """
    try:
        resp = httpx.get(url, headers=_HEADERS, timeout=12.0, follow_redirects=True)
        resp.raise_for_status()
        return _extract_text(resp.text)[:max_chars]
    except (httpx.HTTPError, ValueError):
        return ""


def fetch_article_text(url: str, tool_context: ToolContext) -> dict:
    """
    Variante como tool ADK (opcional). Só abre URLs que constam em `raw_findings`.
    O fluxo principal já enriquece os achados com `content` na fase de pesquisa,
    então o redator normalmente não precisa chamar esta tool.
    """
    findings: list[dict] = tool_context.state.get("raw_findings", [])
    if url not in {f["url"] for f in findings}:
        return {
            "ok": False,
            "error": "url não está em raw_findings; só é permitido abrir fontes pesquisadas.",
            "url": url,
        }
    text = fetch_text(url, max_chars=6000)
    if not text:
        return {"ok": False, "error": "falha ao baixar/extrair a matéria.", "url": url}
    return {"ok": True, "url": url, "chars": len(text), "text": text}
