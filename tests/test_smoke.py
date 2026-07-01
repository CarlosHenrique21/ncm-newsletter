"""
Teste de fumaça SEM gastar API: simula (mock) a busca do Google e exercita
toda a lógica do pipeline (pesquisa → redação → validação → arquivo final),
incluindo as travas anti-invenção.

Rodar:
    python tests/test_smoke.py
Sai com código 0 se tudo passar; imprime os checks.
"""
from __future__ import annotations

import os
import sys

# Chaves dummy só para o pydantic-settings carregar (a busca é mockada).
os.environ.setdefault("OPENAI_API_KEY", "test")
os.environ.setdefault("GOOGLE_API_KEY", "test")
os.environ.setdefault("GOOGLE_CSE_ID", "test")

# Permite rodar de qualquer cwd.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tools.search_tools as search_tools  # noqa: E402
from tools.fetch_tools import fetch_article_text  # noqa: E402
from tools.validator_tools import mark_item_verdict, save_daily_newsletter  # noqa: E402
from tools.writer_tools import write_newsletter_item  # noqa: E402


class FakeContext:
    """Imita o ToolContext do ADK: só precisa expor `.state` (dict)."""

    def __init__(self, state: dict):
        self.state = state


# --- Notícias "reais" que a API supostamente retornaria ---
CANNED = [
    {
        "title": "Camex altera NCM de produtos químicos",
        "url": "https://www.gov.br/camex/noticia-ncm-quimicos",
        "source": "www.gov.br",
        "snippet": "A Camex publicou resolução alterando a NCM 2901.10.00 ...",
        "published_hint": "2026-06-16",
    },
    {
        "title": "Zzz noticia sem fonte confirmavel",  # será reprovada na validação
        "url": "https://exemplo-suspeito.test/noticia",
        "source": "exemplo-suspeito.test",
        "snippet": "Texto vago sobre NCM ...",
        "published_hint": "",
    },
]


def fake_raw_search(query: str, num: int, date_restrict: str) -> list[dict]:
    # Simula "fonte não encontrada" quando a verificação usa o título suspeito.
    if "Zzz" in query:
        return []
    return [dict(item) for item in CANNED]


def main() -> None:
    # Monkeypatch da busca real (dispatcher de provedor) -> mock determinístico.
    search_tools._run_search = fake_raw_search  # type: ignore[assignment]
    # Evita rede: a pesquisa agora enriquece com fetch_text; mockamos o conteúdo.
    search_tools.fetch_text = lambda url, max_chars=2000: "Conteúdo simulado da matéria."  # type: ignore[assignment]

    ctx = FakeContext(
        state={
            "date": "2026-06-17",
            "raw_findings": [],
            "newsletter_items": [],
        }
    )

    checks: list[tuple[str, bool]] = []

    # 1) Pesquisa salva os achados reais.
    res = search_tools.search_ncm_news("alteração NCM Camex", ctx)
    checks.append(("pesquisa salvou 2 achados", res["total_findings"] == 2))

    # 2) Redator NÃO pode gravar item com URL fora de raw_findings (anti-invenção).
    bogus = write_newsletter_item(
        title="Notícia inventada",
        summary="...",
        context="",
        key_points=["x"],
        impact="",
        source_url="https://url-que-nao-existe.test/fake",
        source_name="fake",
        ncm_codes=[],
        published_hint="",
        tool_context=ctx,
    )
    checks.append(("redator rejeita URL não pesquisada", bogus["ok"] is False))

    # 3) Redator grava os dois itens reais (a partir das fontes pesquisadas).
    for f in CANNED:
        write_newsletter_item(
            title=f["title"],
            summary=f["snippet"],
            context=(
                "No Brasil, a NCM é definida pela Camex e aplicada pela Receita no "
                "despacho aduaneiro; mudanças assim alteram a rotina de classificação "
                "das importações." if "quimicos" in f["url"] else ""
            ),
            key_points=["Ponto principal extraído da fonte"],
            impact="Importadores de químicos podem ter novo custo de NCM." if "quimicos" in f["url"] else "",
            source_url=f["url"],
            source_name=f["source"],
            ncm_codes=["2901.10.00"] if "quimicos" in f["url"] else [],
            published_hint=f["published_hint"],
            tool_context=ctx,
        )
    checks.append(("redator gravou 2 itens", len(ctx.state["newsletter_items"]) == 2))

    # 4) Validador: confirma o item real e reprova o suspeito.
    for item in ctx.state["newsletter_items"]:
        v = search_tools.verify_news_source(item["title"], item["source_url"], ctx)
        mark_item_verdict(
            item["source_url"], v["confirmed"], "auto-test",
            item.get("impact", ""), item.get("context", ""), ctx,
        )

    verdicts = {i["source_url"]: i["verified"] for i in ctx.state["newsletter_items"]}
    checks.append(
        ("item real confirmado", verdicts["https://www.gov.br/camex/noticia-ncm-quimicos"] is True)
    )
    checks.append(
        ("item suspeito reprovado", verdicts["https://exemplo-suspeito.test/noticia"] is False)
    )

    # 5) Newsletter final só inclui o item verificado.
    out = save_daily_newsletter(ctx)
    checks.append(("salvou só 1 verificada", out["total_verified"] == 1))
    checks.append(("rejeitou 1", out["total_rejected"] == 1))
    checks.append(("arquivo .md existe", os.path.exists(out["md_path"])))

    # 6) Impacto condicional aparece no Markdown gerado.
    with open(out["md_path"], encoding="utf-8") as fh:
        md = fh.read()
    checks.append(("impacto renderizado no md", "Como isso te afeta:" in md))
    checks.append(("contexto renderizado no md", "Contexto e histórico:" in md))

    # 7) Filtro + ranking em 3 níveis: oficial > veículo confiável > resto;
    #    rede social é removida.
    sample = [
        {"url": "https://sitequalquer.com.br/ncm"},          # nível 2 (resto)
        {"url": "https://www.instagram.com/p/abc"},          # bloqueado
        {"url": "https://www.jota.info/tributos/ncm"},       # nível 1 (lista branca)
        {"url": "https://www.gov.br/receitafederal/noticia"},  # nível 0 (oficial)
    ]
    ranked = search_tools._filter_and_rank(sample)
    domains = [r["url"] for r in ranked]
    checks.append(("rede social bloqueada", all("instagram" not in u for u in domains)))
    checks.append(("oficial em 1º", "gov.br" in domains[0]))
    checks.append(("veículo confiável em 2º", "jota.info" in domains[1]))
    checks.append(("resto rebaixado p/ último", "sitequalquer" in domains[-1]))

    # 8) fetch_article_text recusa URL fora de raw_findings (anti-invenção).
    bad_fetch = fetch_article_text("https://url-fora-da-pesquisa.test/x", ctx)
    checks.append(("fetch recusa URL não pesquisada", bad_fetch["ok"] is False))

    # 9) Saneador de impacto: zera fragmento curto, mantém frase completa.
    from core.state import clean_impact
    checks.append(("impacto curto zerado", clean_impact("Aquela no despacho") == ""))
    full = "Importadores de químicos passam a pagar mais imposto sobre a NCM alterada."
    checks.append(("impacto completo mantido", clean_impact(full) == full))

    print("\n=== RESULTADO DO TESTE DE FUMAÇA (mock, sem API) ===")
    ok = True
    for name, passed in checks:
        print(f"  [{'PASS' if passed else 'FALHA'}] {name}")
        ok = ok and passed
    print(f"\nArquivos gerados: {out['json_path']} | {out['md_path']}")

    if not ok:
        sys.exit(1)
    print("\n✅ Todos os checks passaram.")


if __name__ == "__main__":
    main()
