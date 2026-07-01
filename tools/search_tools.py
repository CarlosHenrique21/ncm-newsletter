"""
Tools de busca real via Google Programmable Search (Custom Search JSON API).

Estas funções são a ÚNICA fonte de fatos do sistema. Os agentes NÃO podem
criar notícias — só podem repassar/auditar o que estas tools retornarem.
Se a API não retornar resultado, o sistema NÃO inventa: devolve lista vazia.
"""
from __future__ import annotations

import httpx
from google.adk.tools import ToolContext

from core.config import settings
from tools.fetch_tools import fetch_text

_GOOGLE_ENDPOINT = "https://www.googleapis.com/customsearch/v1"
_SERPER_ENDPOINT = "https://google.serper.dev/search"

# Tradução da janela de recência (formato Google "dN") para o "tbs" do Serper.
_QDR = {"d": "qdr:d", "w": "qdr:w", "m": "qdr:m", "y": "qdr:y"}

# Domínios BLOQUEADOS: redes sociais, vídeo, fóruns e agregadores — não servem
# como fonte confiável para uma newsletter fiscal. Resultados nesses domínios
# são descartados antes de chegarem aos agentes.
_BLOCKED_DOMAINS = (
    "instagram.com", "facebook.com", "fb.com", "twitter.com", "x.com",
    "tiktok.com", "youtube.com", "youtu.be", "pinterest.com", "reddit.com",
    "threads.net", "whatsapp.com", "t.me", "telegram.me", "quora.com",
    "linkedin.com", "medium.com",
)

# Nível 0 — fontes OFICIAIS do governo (máxima confiança).
_OFFICIAL_MARKERS = ("gov.br", ".leg.br", ".jus.br", "in.gov.br")

# Nível 1 — LISTA BRANCA de veículos tributários/comex/contábeis confiáveis.
# Imprensa e portais especializados reconhecidos no nicho fiscal brasileiro.
_TRUSTED_VEHICLES = (
    "valor.globo.com", "valor.com.br",        # Valor Econômico
    "jota.info",                              # JOTA (jurídico/tributário)
    "conjur.com.br",                          # Consultor Jurídico
    "migalhas.com.br",                        # Migalhas
    "contabeis.com.br",                       # Portal Contábeis
    "jornalcontabil.com.br",                  # Jornal Contábil
    "comexdobrasil.com",                      # Comex do Brasil
    "portalcomexbrasil.com.br",
    "aduaneiras.com.br",                      # Aduaneiras
    "legisweb.com.br",                        # LegisWeb
    "editoraroncarati.com.br",               # Roncarati (comex)
    "portaltributario.com.br",
    "tributario.com.br",
    "fenacon.org.br",                         # FENACON
    "cfc.org.br",                             # Conselho Federal de Contabilidade
    "ibpt.com.br",                            # IBPT
    "noticiasfiscais.com.br",
    "contabilidadenatv.com.br",
)


def _domain_of(url: str) -> str:
    return url.split("/")[2].lower() if "://" in url else url.lower()


def _trust_tier(url: str) -> int:
    """0 = oficial, 1 = veículo confiável (lista branca), 2 = resto (rebaixado)."""
    dom = _domain_of(url)
    if any(m in dom for m in _OFFICIAL_MARKERS):
        return 0
    if any(v in dom for v in _TRUSTED_VEHICLES):
        return 1
    return 2


def _filter_and_rank(results: list[dict]) -> list[dict]:
    """Remove domínios bloqueados e ordena por confiança (oficial > veículo > resto).

    O sort é estável, então dentro de cada nível a ordem original (mais recente
    primeiro, vinda do provedor de busca) é preservada.
    """
    kept = [
        r for r in results
        if not any(b in _domain_of(r.get("url", "")) for b in _BLOCKED_DOMAINS)
    ]
    kept.sort(key=lambda r: _trust_tier(r.get("url", "")))
    return kept


def _run_search(query: str, num: int, date_restrict: str) -> list[dict]:
    """Dispara a busca no provedor configurado e devolve itens normalizados."""
    if settings.search_provider.lower() == "serper":
        raw = _raw_serper_search(query, num, date_restrict)
    else:
        raw = _raw_google_search(query, num, date_restrict)
    return _filter_and_rank(raw)


def _raw_google_search(query: str, num: int, date_restrict: str) -> list[dict]:
    """Chama a Custom Search JSON API e devolve itens normalizados (ou [])."""
    params = {
        "key": settings.google_api_key,
        "cx": settings.google_cse_id,
        "q": query,
        "num": max(1, min(num, 10)),  # a API aceita no máx. 10 por página
        "lr": "lang_pt",
        "gl": "br",
        "sort": "date",               # mais recentes primeiro
        "dateRestrict": date_restrict,  # ex.: d7 = últimos 7 dias
    }
    try:
        resp = httpx.get(_GOOGLE_ENDPOINT, params=params, timeout=20.0)
        resp.raise_for_status()
        data = resp.json()
    except (httpx.HTTPError, ValueError):
        return []

    results: list[dict] = []
    for item in data.get("items", []):
        pagemap = item.get("pagemap", {})
        metatags = (pagemap.get("metatags") or [{}])[0]
        published = (
            metatags.get("article:published_time")
            or metatags.get("og:updated_time")
            or item.get("snippet", "")[:0]
        )
        results.append(
            {
                "title": item.get("title", "").strip(),
                "url": item.get("link", "").strip(),
                "source": item.get("displayLink", "").strip(),
                "snippet": item.get("snippet", "").strip(),
                "published_hint": (published or "").strip(),
            }
        )
    return results


def _raw_serper_search(query: str, num: int, date_restrict: str) -> list[dict]:
    """Chama a Serper.dev (resultados do Google, sem Google Cloud) e normaliza."""
    period = (date_restrict or "").lower()
    tbs = _QDR.get(period[:1]) if period else None
    payload: dict = {
        "q": query,
        "gl": "br",
        "hl": "pt-br",
        "num": max(1, min(num, 10)),
    }
    if tbs:
        payload["tbs"] = tbs

    try:
        resp = httpx.post(
            _SERPER_ENDPOINT,
            headers={"X-API-KEY": settings.serper_api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=20.0,
        )
        resp.raise_for_status()
        data = resp.json()
    except (httpx.HTTPError, ValueError):
        return []

    results: list[dict] = []
    for item in data.get("organic", []):
        link = item.get("link", "")
        domain = link.split("/")[2] if "://" in link else ""
        results.append(
            {
                "title": (item.get("title") or "").strip(),
                "url": link.strip(),
                "source": domain,
                "snippet": (item.get("snippet") or "").strip(),
                "published_hint": (item.get("date") or "").strip(),
            }
        )
    return results


def search_ncm_news(query: str, tool_context: ToolContext) -> dict:
    """
    Busca notícias REAIS e recentes sobre NCM no Google e ACUMULA os achados
    em session state (`raw_findings`), sem duplicar URLs.

    Use uma consulta por chamada. Repita a tool para cada tópico relevante.
    NUNCA invente resultados — esta tool só devolve o que a API retornou.

    Args:
        query: consulta de busca (ex.: "alteração NCM Receita Federal 2026").
        tool_context: contexto ADK (dá acesso ao session state).

    Returns:
        dict com a query, a quantidade encontrada e os achados desta chamada.
    """
    found = _run_search(
        query,
        num=settings.max_results_per_query,
        date_restrict=settings.search_date_restrict,
    )

    findings: list[dict] = tool_context.state.get("raw_findings", [])
    seen = {f["url"] for f in findings}
    new_items = []
    for r in found:
        if not r["url"] or r["url"] in seen:
            continue
        r["query"] = query
        # Enriquecimento determinístico: lê o texto da matéria já aqui, para o
        # redator escrever resumos detalhados sem precisar abrir páginas depois.
        r["content"] = fetch_text(r["url"])
        findings.append(r)
        seen.add(r["url"])
        new_items.append(r)

    tool_context.state["raw_findings"] = findings
    tool_context.state["status"] = "researched"

    # No retorno ao agente, manda só um preview do conteúdo (evita estourar o
    # contexto); o texto completo fica em raw_findings/state.
    preview = [
        {**{k: v for k, v in it.items() if k != "content"},
         "content_preview": (it.get("content") or "")[:400]}
        for it in new_items
    ]
    return {
        "query": query,
        "new_count": len(new_items),
        "total_findings": len(findings),
        "items": preview,
    }


def verify_news_source(claim: str, source_url: str, tool_context: ToolContext) -> dict:
    """
    Reconfere uma notícia na API de busca do Google. Usada pelo Validador para
    confirmar que a notícia EXISTE e que a URL de origem é uma fonte real
    correspondente à afirmação. Não confirma => não publica.

    Args:
        claim: a afirmação central da notícia, em poucas palavras.
        source_url: a URL de origem que precisa ser confirmada.
        tool_context: contexto ADK.

    Returns:
        dict com:
          - confirmed (bool): True se a busca retornou a mesma URL/domínio.
          - matches (list): resultados que sustentam (ou não) a afirmação.
    """
    results = _run_search(
        claim,
        num=settings.max_results_per_query,
        date_restrict=settings.search_date_restrict,
    )

    src = (source_url or "").lower()
    src_domain = src.split("/")[2] if "://" in src else src
    confirmed = False
    for r in results:
        url = r["url"].lower()
        if src and (src in url or (src_domain and src_domain in url)):
            confirmed = True
            break

    return {
        "claim": claim,
        "source_url": source_url,
        "confirmed": confirmed,
        "result_count": len(results),
        "matches": results[:5],
    }
