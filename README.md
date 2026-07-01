# NCM Newsletter — Sistema Multiagente

Sistema multiagente (Google ADK) que monta a newsletter diária de NCM da
**BussolaFiscal**: pesquisa notícias reais, lê o texto das matérias, redige
resumos detalhados e valida cada notícia antes de publicar. **Nenhum agente
inventa notícias** — todo fato vem de uma API de busca real e é reconferido
antes de entrar na newsletter.

## Fluxo

```
researcher  →  writer  →  validator
 (pesquisa)    (redige)   (valida + salva)
```

1. **researcher** — busca notícias reais de NCM/TIPI/Camex/COMEX/Receita,
   filtra fontes ruins, e já **baixa o texto de cada matéria** (campo `content`),
   salvando os achados com URL de origem.
2. **writer** — lê o `content` de cada achado e escreve um resumo **detalhado**
   (5-9 frases com números, prazos e órgãos), pontos principais e, quando há
   efeito prático, o campo **"Como isso te afeta"**. Usa só o que está na fonte.
3. **validator** — reconfere cada item na busca; corrige/limpa o impacto; só
   itens **confirmados** entram na newsletter do dia (JSON + Markdown).

## Arquitetura

```
                         ┌───────────────────────────┐
   launchd 07:00  ─────► │  run_daily.py  /  main.py  │ ◄──── API HTTP / adk web
   (agendador)           └─────────────┬─────────────┘
                                       │ NewsletterInput(topics, date)
                                       ▼
                        ┌──────────────────────────────┐
                        │   core/orchestrator.py        │
                        │   ADK SequentialAgent + Runner│
                        └──────────────┬───────────────┘
                                       │
   ┌───────────────────────────────────┼────────────────────────────────────┐
   │  PIPELINE (estado compartilhado: session state)                         │
   │                                   │                                     │
   │   ┌──────────────┐    ┌───────────▼────────┐    ┌──────────────────┐    │
   │   │  researcher  │ ─► │      writer        │ ─► │    validator      │   │
   │   └──────┬───────┘    └─────────┬──────────┘    └────────┬─────────┘    │
   │          │                      │                        │              │
   │   search_ncm_news         list_findings           verify_news_source    │
   │   + filtro/ranking        write_newsletter_item   mark_item_verdict      │
   │   + fetch_text            (resumo + impacto)      (limpa impacto)        │
   │          │                      │                 save_daily_newsletter  │
   │          ▼                      ▼                        │              │
   │   state.raw_findings ───► state.newsletter_items ──► state.final_*       │
   └──────────┼──────────────────────┼────────────────────────┼─────────────┘
              │                      │                         │
              ▼                      ▼                         ▼
     ┌─────────────────┐   ┌──────────────────┐    ┌───────────────────────┐
     │ Serper / Google │   │  OpenAI (gpt-4o) │    │  output/newsletters/  │
     │  (busca real)   │   │  via LiteLLM/ADK │    │  newsletter-<data>.   │
     │  Web (matérias) │   │  redige/valida   │    │  json + .md  → site   │
     └─────────────────┘   └──────────────────┘    └───────────────────────┘

   Anti-invenção: todo fato vem da busca/fonte; o redator só grava URLs de
   raw_findings; o validador reconfere antes de aprovar; só verified=True publica.
```

## Garantias anti-invenção

- A única fonte de fatos é a API de busca (`search_tools.py`). Sem resultado → lista vazia.
- O conteúdo das matérias é baixado de URLs que **vieram da busca** — não de URLs arbitrárias.
- O redator não pode gravar item com `source_url` fora de `raw_findings`.
- O validador marca `verified=True` só após reconfirmar a fonte; na dúvida, rejeita.
- A newsletter final só inclui itens com `verified == True`.

## Profundidade dos resumos (fetch de conteúdo)

O snippet da busca é curto demais para um bom resumo. Por isso, na fase de
pesquisa, `tools/fetch_tools.py` baixa e extrai o **texto principal** de cada
matéria (`fetch_text`, via BeautifulSoup, ~2000 caracteres) e guarda em
`content`. O redator escreve a partir desse texto real — daí o detalhe — e,
se a matéria não abrir, cai de volta para o snippet com um resumo mais curto.

## Campo de impacto ("Como isso te afeta")

Cláusula **condicional**: o redator só preenche quando a notícia tem efeito
prático direto (muda alíquota, altera NCM, mexe em drawback/COMEX, cria risco
de multa, afeta custo/prazo). Duas blindagens evitam impacto ruim:
- **Saneador em código** (`core.state.clean_impact`): zera frases curtas/quebradas
  (< 5 palavras ou < 30 caracteres).
- **Validador corrige**: define o texto final do impacto — repete se está bom,
  reescreve se está malformado, ou remove se não tem suporte na fonte. Limpar o
  impacto **não** reprova o item.

## Qualidade das fontes

`tools/search_tools.py` ranqueia em 3 níveis e remove o que não presta:
- **Nível 0 — oficial:** gov.br, leg.br, jus.br, Diário Oficial.
- **Nível 1 — lista branca:** veículos tributários/comex confiáveis (Valor, JOTA,
  Conjur, Migalhas, Contábeis, Comex do Brasil, Aduaneiras, FENACON, IBPT…).
- **Nível 2 — resto:** mantido, mas rebaixado.
- **Bloqueados:** redes sociais, vídeo e fóruns (Instagram, Facebook, X, TikTok,
  YouTube, Reddit, LinkedIn, Medium…) — descartados antes dos agentes.

## Configuração

```bash
cd ncm-newsletter
cp .env.example .env        # preencha as chaves (veja abaixo)
uv sync                     # cria a .venv e instala tudo
```

No `.env`:
- `OPENAI_API_KEY` — modelo dos agentes (`LLM_MODEL=openai/gpt-4o`).
- `SEARCH_PROVIDER` — **`serper`** (padrão) ou `google`.
  - **serper** (recomendado, sem Google Cloud): `SERPER_API_KEY` — chave em https://serper.dev
  - **google** (Custom Search): `GOOGLE_API_KEY` + `GOOGLE_CSE_ID`. Exige a
    *Custom Search API* habilitada e billing ativo no projeto do Google Cloud.
- `SEARCH_DATE_RESTRICT` — janela de recência (`d7` = 7 dias).

## Uso

```bash
# CLI (usado pela automação diária)
uv run python run_daily.py              # hoje
uv run python run_daily.py 2026-06-18   # data específica

# API HTTP
uv run python main.py
# POST http://localhost:8010/newsletter/generate   {"date":"2026-06-18"}
# GET  http://localhost:8010/newsletter/2026-06-18

# Painel ADK interativo (app aparece como "newsletter")
uv run adk web

# Teste sem gastar API (busca/fetch mockados)
uv run python tests/test_smoke.py
```

Saída em `output/newsletters/newsletter-<data>.json` e `.md`.

## Frontend (plataforma web)

O próprio servidor FastAPI serve uma SPA (sem build) que consome as newsletters
geradas. Suba a API e abra a raiz:

```bash
uv run python main.py        # http://localhost:8010/
```

Identidade visual da BussolaFiscal (verde-escuro, *spring green*, mono nos
códigos NCM). Roteamento por hash, então não exige servidor de arquivos extra.

**Páginas dinâmicas:**
- **Início** (`#/`) — hero + métricas + mais recentes.
- **Notícias** (`#/noticias`) — feed com **filtros** (busca textual, NCM, fonte,
  "só com impacto").
- **Dias** (`#/dias`) — arquivo por data; cada cartão abre a edição do dia
  (`#/dia/<data>`).
- **Documentos seguidos** (`#/seguidos`) — itens que você "segue" (salvos no
  `localStorage` do navegador), com badge de contagem na barra lateral.

**Endpoints que alimentam o front** (em `api/routes.py`):
- `GET /newsletter/days` — resumo de cada dia disponível.
- `GET /newsletter/feed` — todos os itens achatados + listas de fontes/NCM p/ filtros.
- `GET /newsletter/<data>` — a edição completa de uma data.

Arquivos do front em `web/` (`index.html`, `styles.css`, `app.js`).

## Automação diária (macOS / launchd)

A newsletter roda sozinha todo dia às **07:00** via um LaunchAgent.

```bash
# instalar/atualizar o agendador
cp scripts/com.bussolafiscal.ncm-newsletter.plist ~/Library/LaunchAgents/
launchctl unload ~/Library/LaunchAgents/com.bussolafiscal.ncm-newsletter.plist 2>/dev/null
launchctl load -w ~/Library/LaunchAgents/com.bussolafiscal.ncm-newsletter.plist

# conferir se está ativo / rodar agora à força / ver logs
launchctl list | grep ncm-newsletter
launchctl start com.bussolafiscal.ncm-newsletter
tail -f logs/run-$(date +%F).log

# desativar
launchctl unload -w ~/Library/LaunchAgents/com.bussolafiscal.ncm-newsletter.plist
```

Para mudar o horário, edite `Hour`/`Minute` no `.plist` e recarregue.
O wrapper `scripts/run_daily.sh` chama o Python da venv por caminho absoluto
(não depende de `uv`/PATH). Logs ficam em `logs/`.

## Estrutura

```
ncm-newsletter/
├── web/                     # frontend (SPA sem build): index.html, styles.css, app.js
├── newsletter/agent.py      # root_agent p/ `adk web` (subpasta = nome válido)
├── main.py                  # FastAPI + serve o frontend de web/
├── run_daily.py             # CLI / automação
├── core/
│   ├── config.py            # settings (.env) + load_dotenv
│   ├── state.py             # modelos Pydantic + clean_impact
│   └── orchestrator.py      # SequentialAgent + Runner
├── agents/
│   ├── researcher/agent.py
│   ├── writer/agent.py
│   └── validator/agent.py
├── tools/
│   ├── search_tools.py      # busca (Serper/Google) + filtro/ranking de fontes
│   ├── fetch_tools.py       # baixa e extrai o texto das matérias
│   ├── writer_tools.py      # list_findings + write_newsletter_item
│   └── validator_tools.py   # verdict (+ corrige impacto) + salva newsletter
├── scripts/                 # wrapper + plist do launchd
├── tests/test_smoke.py      # teste offline (mock) de todo o fluxo
└── api/routes.py
```
