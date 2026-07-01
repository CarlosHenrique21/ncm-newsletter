"""
Tool do Redator: transforma um achado de pesquisa (com fonte real) em um
item de newsletter claro e resumido. O texto deve sair APENAS do conteúdo
da fonte — o agente é instruído a não acrescentar fatos.
"""
from __future__ import annotations

from google.adk.tools import ToolContext

from core.state import NewsletterItem, clean_context, clean_impact


def list_findings(tool_context: ToolContext) -> dict:
    """
    Devolve os achados da pesquisa (`raw_findings`) já com o TEXTO da matéria
    (`content`), para o redator escrever resumos detalhados a partir do conteúdo
    real. Chame UMA VEZ no início, antes de redigir.

    Returns:
        dict com `count` e `findings` (title, url, source, snippet,
        published_hint, content). `content` pode vir vazio se a matéria não
        pôde ser aberta — nesse caso, use o snippet.
    """
    findings: list[dict] = tool_context.state.get("raw_findings", [])
    return {
        "count": len(findings),
        "findings": [
            {
                "title": f.get("title", ""),
                "url": f.get("url", ""),
                "source": f.get("source", ""),
                "snippet": f.get("snippet", ""),
                "published_hint": f.get("published_hint", ""),
                "content": f.get("content", ""),
            }
            for f in findings
        ],
    }


def write_newsletter_item(
    title: str,
    summary: str,
    context: str,
    key_points: list[str],
    impact: str,
    source_url: str,
    source_name: str,
    ncm_codes: list[str],
    published_hint: str,
    tool_context: ToolContext,
) -> dict:
    """
    Salva UM item de newsletter no session state (`newsletter_items`).

    `source_url` é OBRIGATÓRIO e precisa ser uma das URLs presentes em
    `raw_findings`. Se a URL não existir nos achados de pesquisa, a tool
    rejeita a gravação — isso impede que o redator crie notícias do nada.

    Args:
        title: título claro e direto da notícia.
        summary: resumo em 2-4 frases, somente com fatos da fonte.
        context: CLÁUSULA CONDICIONAL — pano de fundo que atrela a notícia ao
            passado e à visão geral de como o tema funciona no Brasil. Preencha
            SOMENTE quando a notícia se conecta a um processo/estrutura
            estabelecida (NCM/TIPI, Camex, Receita, drawback, despacho aduaneiro,
            regime de importação/exportação etc.) e esse atrelamento agrega.
            Explique, de forma educativa: (a) como funciona hoje no Brasil e o
            histórico que levou até aqui; (b) a jornada/processo do começo ao fim;
            (c) como isso aparece no dia a dia de quem importa/exporta ou da
            empresa. Use conhecimento ESTRUTURAL/geral consolidado do comércio
            exterior brasileiro — NUNCA invente fatos específicos da notícia
            (números, datas, nomes, eventos passados) que não estejam na fonte.
            Se não houver atrelamento natural, passe string vazia "".
        key_points: lista de pontos principais (bullets), fiéis à fonte.
        impact: SÓ quando a notícia tem efeito prático direto (muda alíquota,
            altera classificação NCM, cria risco de multa/autuação, afeta custo
            de importação/exportação): 1-2 frases explicando como afeta quem
            importa/exporta. Fundamentado na fonte — nunca especulativo.
            Se a notícia não tiver impacto prático claro, passe string vazia "".
        source_url: URL de origem (deve constar em raw_findings).
        source_name: veículo/domínio da fonte.
        ncm_codes: códigos NCM citados, se houver (senão lista vazia).
        published_hint: pista de data fornecida pela fonte, se houver.
        tool_context: contexto ADK.

    Returns:
        dict de confirmação, ou erro se a fonte não for rastreável.
    """
    findings: list[dict] = tool_context.state.get("raw_findings", [])
    valid_urls = {f["url"] for f in findings}

    if source_url not in valid_urls:
        return {
            "ok": False,
            "error": (
                "source_url não consta em raw_findings. "
                "Só é permitido redigir itens a partir de fontes pesquisadas. "
                "Não invente notícias."
            ),
            "source_url": source_url,
        }

    item = NewsletterItem(
        title=title.strip(),
        summary=summary.strip(),
        context=clean_context(context),
        key_points=[p.strip() for p in key_points if p.strip()],
        impact=clean_impact(impact),
        ncm_codes=[c.strip() for c in ncm_codes if c.strip()],
        source_url=source_url,
        source_name=source_name.strip(),
        published_hint=published_hint.strip(),
        verified=False,
    )

    items: list[dict] = tool_context.state.get("newsletter_items", [])
    # Evita duplicar o mesmo source_url
    items = [i for i in items if i.get("source_url") != source_url]
    items.append(item.model_dump())
    tool_context.state["newsletter_items"] = items
    tool_context.state["status"] = "written"

    return {"ok": True, "title": item.title, "total_items": len(items)}
