# AGENTS.md — ScorpioN Price Filter Loot (PoE 2, Dump & Sleep)

> **Nota (repositório público):** este documento é o diário interno de desenvolvimento. As seções iniciais registram a evolução do projeto, incluindo protótipos de scanner/hover automático que foram **removidos do código antes da publicação** — a versão atual (v0.6.1+) é 100% manual e passiva (ver §24 em diante). O app não envia nenhum input ao jogo.

Documento-mestre do projeto para qualquer agente/pessoa que continuar o desenvolvimento. Contém o relato completo da execução, decisões, descobertas técnicas, regras de conformidade com a GGG e como operar o aplicativo.

---

## 1. Visão do produto

Eliminar o tempo de gerenciar/precificar loot no **Path of Exile 2**: o jogador despeja o loot nas abas da pasta `AGENT FILTER`, copia os itens com `Ctrl+Alt+C` ao final das runs (ou a cada aba cheia) e recebe um painel/relatório separando **🔴 lixo**, **🟡 valor médio** e **🟢 alto valor (vender)**, com preço sugerido em **Exalted, Chaos e Divine**, faixa p25–p75, confiança e link direto para a busca no Trade oficial.

**Pivô de conformidade (importante):** o projeto começou com um scanner automático (mouse sintético + screenshots). Após discussão honesta sobre os Termos de Uso da GGG (ver §8), foi **abandonado** em favor do **Modo A Manual 100% passivo**: o app apenas lê o clipboard **uma vez por tecla `Ctrl+Alt+C` pressionada pelo usuário** e a posição do cursor — não envia nenhum input ao jogo, não clica, não tira screenshots contínuos. O Modo B (automação de listagem) foi descartado.

## 2. Decisões e configuração atual

| Item | Valor |
|---|---|
| Liga / idioma | `Conquerors of Wraeclast` / cliente EN |
| Stashes da sessão | **Stash 1 padrão (mapa 12×12) criada automaticamente; `+` adiciona Stash 2, 3… na mesma sessão; `Limpar stash` esvazia a stash ativa; Nova sessão recomeça na Stash 1.** Requer aba de stash padrão 12×12 (Quad/Premium Plus 4× e especiais não são mapeadas); sem seleção de aba do jogo no app |
| Limiares | 🔴 Lixo < **10 Ex** · 🟡 Médio 10 Ex–< 1 Div · 🟢 Alto valor ≥ **1 Div** (1 Div ≈ 25 Chaos ≈ 363–370 Ex, dinâmico) |
| Moedas | **Exalted (base), Chaos e Divine** em toda exibição/conversão; snapshot da sessão via PoE2Scout; catálogo de 38 moedas (aug, transmute, regal, alch…) |
| Estratégia de preço | `balanced` (mediana da amostra limpa) |
| Stack | Python 3.13, Pydantic v2, httpx, SQLite (WAL), OpenCV/mss/pywin32 (visão/calibração), pystray + PIL (bandeja), PyInstaller (exe) |
| App | `dist/PoE2LootAssistant.exe` (86,8 MB, onefile, tray + painel local `http://127.0.0.1:8765`) |

## 3. Estrutura do repositório

```text
config.yaml                  # parâmetros (ligas, 14 abas, limiares, orçamento de API, visão/pegada)
pyproject.toml               # deps: core, dev, web, vision
src/poe2loot/
  app.py                     # APLICATIVO PRINCIPAL: observador passivo de clipboard + cursor + painel + tray
  item_sizes.py              # prior de tamanho de item (wiki/poe2db): classe + palavras-chave da base
  config.py, cli.py, logging_setup.py, timeutil.py
  models/  (item.py, market.py, valuation.py)
  parser/  (sections, properties, modifiers, families, canonical, item_parser)
  market/  (rate_limit, http, trade2, scout, currency, queries)
  pricing/ (statistics, scoring, strategies, queue, engine)
  ingest/  (window, screen, vision, clipboard, humanized, scanner, winenv)  # legado Fase 3 / base p/ ideias
  storage/ (schema.sql, db.py, repositories.py)
  web/static/ (index.html, styles.css, app.js, assets/bg.jpg, logo.jpg, icon.png/.ico)
tests/                       # 138 testes (parser, pricing, rate-limit, câmbio, scanner, item_sizes, etc.)
scripts/                     # sondas Fase 0, probe de hover, utilitários
docs/ (RFC-001.md, phase0-audit.md, phase2-validation.md, phase3-validation.md)
AGENTS.md                    # este documento
```

## 4. Relato de execução por fase

### Fase 0 — Auditoria e descoberta (26/12/2026)
- Ambiente: Windows 11, Ryzen 7 9800X3D, 32 GB, RX 7900 XTX, monitor 2560x1440 @ 240 Hz; Python 3.13.17; Node 26.
- PoE 2 Steam em `<Steam>/steamapps/common/Path of Exile 2`, build `27643583`, borderless 2560x1440 DirectX12; config em `%USERPROFILE%\Documentos\My Games\Path of Exile 2`.
- APIs validadas ao vivo: `pathofexile.com/api/trade2` (data/leagues/static/items/stats/filters, search, fetch) e `api.poe2scout.com`.
- **Sem API de stash para PoE 2** (OAuth fechado; `account:stashes` é PoE 1). Ingestão só via clipboard/visão.
- Rate limits observados: busca `5:10:60,15:60:300,30:300:1800,600:21600:3600` (600/6 h); fetch `12:4:10,12:16:300,50:300:300,1000:21600:1800` (1000/6 h).
- PoE2Scout: `ReferenceCurrencies` (exalted/chaos/divine) + `Currencies/ByCategory?category=currency&perPage=100&page=N` (38 moedas).

### Fase 1 — RFC-001 (`docs/RFC-001.md`)
Arquitetura modular, schema SQLite, rate limiter persistente, orçamento de buscas, motor de precificação por família, anti-price-fixer, dashboard e plano de fases. Ajustes do usuário: 🔴 < 10 Ex; 🟢 ≥ 1 Div; estratégia `balanced`; abas 1–14 em `AGENT FILTER` (12x12).

### Fase 2 — Núcleo (Parser + Pricer + Clientes)
- Parser EN robusto; formato real do `Ctrl+Alt+C` descoberto ao vivo: tier `(Tier: N)`, faixas coladas `+42(35-54)`, `Requires: Level 61, 81 (unmet) Dex`, linha “Can only be equipped…” ignorada, implícitos `{ Implicit Modifier — … }`, sinônimo `reduced` → `increased` negativo.
- Canonicalização contra `/data/stats` (3.848 stats explícitos, 271 implícitos etc.).
- `Trade2Client`/`ScoutClient`/`RateLimiter`/`Http` com cache SQLite; `CurrencySnapshot`.
- **Correções descobertas em teste real:** (1) filtros de stats no Trade2 ficam em `query.stats` (array na raiz), não em `filters`; (2) raras usam `filters.type_filters.filters.category` (ex.: `armour.boots`, `map.tablet`) + `rarity` + `stats` — `type` com nome de base retornava 0; (3) anúncios em moedas menores (`aug`, `transmute`, `regal`, `alch`, `chaos`, `divine`) exigiam catálogo do Scout; (4) anúncios em moeda de barter (`waystone-10`) ficam `unconvertible_currency` → item ⚪ sem preço.
- Pricing Engine: unique (nome+base → base unique → base), raras (pesos por slot + similaridade 80% + escada 4→3@70%→2@60%→base), waystone, tablet (categoria `map.tablet`), commodity (taxa Scout × stack ou mercado), gem; anti-price-fixer (colapso por vendedor, idade > 7 dias, piso 25% da mediana bruta, IQR 1,5); confiança; tier; explicação e quotes.
- Validação ao vivo: Fixation of Yix → 1 Ex (🔴); Waystone T15 → 15 Ex (🟡); botas raras reais (`armour.boots`, 4 mods @ 80%: movimento≥24, vida≥67, frio≥30, fogo≥33) → 16 válidos, mediana **160 Ex** (faixa 69–310 Ex, 🟡).

### Fase 3 — Ingestão por visão/clipboard
- Calibração real da aba 1 em 2560x1440: **grade em (22, 214), células 70x70 px, 12x12**; overlay validado.
- Ocupação real: 144 células; 123 com arte; **21 células sem arte pertenciam a itens multi-célula** (ex.: espada 2x3, corpo 2x3, arco 2x4).
- **Destaque verde (hover):** ao pairar sobre um item, a stash pinta de verde toda a pegada. Medido: células destacadas `gdom ≥ +13`, `gfrac ≥ 0,44`; fora `gdom ≤ -5` → thresholds 6.0 / 0.30 (saturação desligada; vazias têm std ≤ 2,7 vs itens ≥ 5,8 → `std_gray = 4.2`).
- Scanner automático (legado) validado em teste real, mas a varredura completa revelou limitações (pegadas parciais, duplicatas, contagem dupla). Correções aplicadas: retry de screenshot, fusão por identidade (texto do clipboard = nome+status) + sobreposição/adjacência de pegada, e prior de tamanhos. **Esse scanner automático NÃO é mais usado pelo app** por questão de conformidade (ver §8); o código fica como base para o mapa/pegadas.
- **Prior de tamanhos (`item_sizes.py`)** — fonte: wiki/poe2db (26/12/2026): body armour 2x3; helm/boots/gloves 2x2; quiver 2x3; belt 2x1; ring/amulet/jewel 1x1; flask 1x2; 2H 2x4; 1H 1x3/1x4/2x3; shields 2x2/2x3/2x4; e por palavra-chave da base: `Cap, Crown, Helm, Mask, Circlet, Hood, Visage` → 2x2; `Cuirass, Vest, Mail, Robe, Raiment` → 2x3; `Wraps, Mitts, Gauntlets, Bracers` → 2x2; `Greaves, Slippers, Sandals, Treads` → 2x2; `Quiver` → 2x3; `Belt` → 2x1; etc. Usado para validar/estimar a pegada e exibir o tamanho no painel — **nunca para pular célula sem evidência**.

### Fase 4A — Aplicativo Manual (entrega atual)
**Arquivo:** `src/poe2loot/app.py` → `dist/PoE2LootAssistant.exe`.

- **Observador passivo:** thread `ClipboardWatcher` lê `GetClipboardSequenceNumber` a cada 0,12 s; quando muda (seu `Ctrl+Alt+C`), lê o texto **uma vez** e aceita apenas textos de item (`Item Class:` / `Rarity:`). **Após a tecla, faz UMA leitura de tela (PIL ImageGrab) para detectar o destaque verde da pegada real do item (canto superior esquerdo + largura × altura exatos, inclusive células sem arte)**; se o destaque não for detectado, cai para o prior de tamanho ancorado na célula do cursor. Nenhum input é enviado ao jogo; nenhum screenshot contínuo.
- **Aba ativa 1–14:** selecionável no painel ou no menu da bandeja (radio “Aba ativa”). Toda captura é registrada com aba + célula do cursor (usando a calibração 12x12; fallback validado `(22,214,70x70)` para 2560x1440). Estado em `app_state` (SQLite).
- **Sessão:** automática ao abrir; botão/menu “Nova sessão” encerra a atual e cria outra. Tabelas novas: `app_state`, `session_items`.
- **Precificação:** worker assíncrono (Trade2 + Scout + PricingEngine) com cache por fingerprint (item já precificado em qualquer sessão é reaproveitado sem gastar API), orçamento de 500 buscas/sessão, rate limiter persistente. Itens em análise aparecem como ⏳; falhas como ⚠️ com motivo.
- **Painel web local** (`http://127.0.0.1:8765`) em tema PoE 2 (arte oficial dos wallpapers da pasta `<wallpapers>\PoE2\` — `bg.jpg`, `logo.jpg`, ícone recortado):
  - Cabeçalho com a logo oficial do PoE + marca **ScorpioN Filter Loot** e status “Ouvindo o clipboard”;
  - Seletor de aba ativa 1–14; cards de total em **Ex / Chaos / Div** e contagens 🔴🟡🟢⚪;
  - Mapa 12x12 da aba ativa pintado por faixa; instruções; câmbio da sessão;
  - Tabela de itens: faixa, item/base/raridade/ilvl, tamanho (prior), aba/célula, **preço sugerido + equivalentes Ex/Chaos/Div**, faixa p25–p75, confiança, link do Trade, pendências/erros;
  - Botões “Baixar relatório .md” e “Nova sessão”; atualização automática a cada 1,5 s.
- **Relatório Markdown:** resumo financeiro nas três moedas + grupos 🔴 Lixo / 🟡 Médio / 🟢 Alto valor (com tamanho, aba/célula, sugerido, faixa, confiança, link) + ⚪ sem preço + ⏳ pendentes/erros.
- **Bandeja do Windows (pystray):** ícone próprio; menu: Abrir painel (clique duplo), Nova sessão, Aba ativa 1–14 (radio), Sair. Inicia minimizado na bandeja e abre o painel no navegador (pode fechar a aba do navegador; o app continua rodando).
- **Caminhos no exe:** dados em `dist\data\poe2loot.db` (ao lado do exe); config embutida + `config.yaml` externo ao lado do exe tem prioridade se existir; assets embutidos via PyInstaller (`--add-data`).
- **Empacotamento:** PyInstaller 6.22.3, onefile, windowed, ícone `icon.ico`, `schema.sql`, `web/static`, `config.yaml` e hidden imports win32 + pystray. **Importante:** se reconstruir, incluir `--add-data "src\poe2loot\storage\schema.sql;poe2loot\storage"` (erro de `FileNotFoundError` sem isso).
- **Testes:** API do exe validada em smoke test headless (`/api/state` OK em ~1 s). 138 testes unitários verdes; `ruff` e `mypy` limpos (43 arquivos).

## 5. Como usar

1. Execute `dist\PoE2LootAssistant.exe` (duplo clique). Ele fica na bandeja do Windows e abre o painel em `http://127.0.0.1:8765`.
2. No jogo, use **somente uma aba de stash padrão (12×12)** — não use Quad/Premium Plus 4× nem abas especiais. **Não precisa selecionar aba no app.**
3. Para cada item: passe o mouse e pressione `Ctrl+Alt+C` (uma vez por item). O item aparece em ~1–3 s com preço sugerido nas três moedas.
4. A sessão já tem a **Stash 1**. Para analisar outra stash na mesma sessão, clique em **+** (Stash 2, 3…) e selecione-a; ou use **Limpar stash** para reaproveitar a mesma stash.
5. Ao final: veja o painel (mapa + tabelas) e/ou **Baixar relatório .md**. **Nova sessão** inicia outra leva (limpa as stashes/itens da sessão; ranking histórico da liga permanece). O assistente pode ficar aberto o dia todo na bandeja.

Equivalente em desenvolvimento: `python -m poe2loot.app` (ou `--headless --no-browser --port 8799` para testes).

## 6. CLI da Fase 2 (precificação avulsa, offline/live)
`poe2loot doctor`, `poe2loot parse <arquivo> [--json]`, `poe2loot price --file <arquivo> [--strategy balanced|quick_sale|patient] [--json]`, `poe2loot rates`. (Os comandos `snapshot/calibrate/scan` da Fase 3 existem no código como legado do scanner automático — **não usar** por conformidade.)

## 7. Banco de dados (SQLite, `data/poe2loot.db` / `dist/data/poe2loot.db`)
- Tabelas do RFC: `schema_version` (v2), `sessions`, `stashes` (calibração JSON), `captures` (com pegada width/height/anchor), `items`, `valuations`, `price_quotes`, `price_queue`, `market_cache`, `currency_snapshots`, `rate_limit_state`, `request_log`, `user_feedback`, `events`.
- Novas no app: `app_state(key, value, updated_at)` (aba ativa, sessão atual, `rates_json`); `session_items` (item copiado pelo usuário: aba, célula, fingerprint, texto bruto, dados parseados, status, tier, preços ex/div/chaos, sugerido, confiança, faixa, link, motivo/erro, `valuation_json`).
- Cache de mercado e rate-limit são compartilhados entre CLI e app.

## 8. Conformidade com a GGG (Termos de Uso) — decisão registrada
- Termos 7c: proíbem “automated software ou bots”. Documentação de terceiros da GGG: leitura de tela/clipboard **apenas uma vez por pressão manual de tecla**; macros exigem invocação manual, função única e uma ação; automação por timer/leitura de tela e apps que interagem com o cliente são proibidos (“immediate account termination”).
- **O app atual:** só lê o clipboard quando o usuário aperta `Ctrl+Alt+C` (uma leitura por tecla) e lê a posição do cursor; não envia mouse/teclado ao jogo, não captura tela, não acessa memória/arquivos do cliente, não clica nem lista itens. Usa apenas as APIs públicas de Trade2/PoE2Scout com rate limit e User-Agent identificado. Enquadra-se na regra de overlay/ferramenta passiva (mesma categoria de price checkers conhecidos). A GGG não “aprova” ferramentas oficialmente e pode mudar regras — nenhum risco zero absoluto; o usuário deve estar ciente.
- **Proibido no projeto:** Modo B (cliques/listagem automática), hover automático, screenshots automáticos em sequência, qualquer envio de input ao jogo, leitura de memória/cliente. O código legado `ingest/scanner.py` etc. não é acionado pelo app.

## 9. Limitações conhecidas / próximos passos
- Moedas de barter (`waystone-N`) não são convertidas → item fica ⚪ sem preço; possível evolução: tabela de câmbio de barter.
- O preço sugerido usa a moeda principal (Ex abaixo de 1 Div; Div acima) com equivalentes em Chaos/Ex/Div exibidos; o usuário escolhe em qual moeda listar.
- Calibração/posição do cursor assume UI 2560x1440 da aba 1 (validada); outras resoluções/escalas exigem recalibrar (`grid_x, grid_y, cell` em `calibration_for`/DB).
- Pesos de raras são iniciais; calibrar com dados reais (em `pricing/scoring.py` / `config.yaml`).
- Teste manual completo do fluxo clipboard → painel com itens reais pelo usuário ainda deve ser feito (o smoke test cobriu servidor/API e precificação já foi validada via CLI).
- Itens idênticos copiados duas vezes aparecem como linhas separadas com o mesmo preço (cache por fingerprint); se desejado, agrupar no relatório.

## 10. Comandos úteis
```powershell
.\.venv\Scripts\python.exe -m pytest -o addopts="" -q     # 138 testes
.\.venv\Scripts\ruff.exe check src tests                  # lint
.\.venv\Scripts\mypy.exe                                  # tipagem
python -m poe2loot.app --headless --no-browser --port 8799  # servidor sem tray (smoke)
# rebuild do exe:
.\.venv\Scripts\pyinstaller.exe --noconfirm --onefile --windowed --name PoE2LootAssistant ^
  --icon "src\poe2loot\web\static\assets\icon.ico" --paths src ^
  --add-data "src\poe2loot\web\static;poe2loot\web\static" ^
  --add-data "src\poe2loot\storage\schema.sql;poe2loot\storage" ^
  --add-data "src\poe2loot\data;poe2loot\data" ^
  --add-data "config.yaml;." ^
  --collect-all webview --collect-all pythonnet --collect-all clr_loader ^
  --hidden-import webview.platforms.edgechromium --hidden-import webview.platforms.winforms ^
  --hidden-import win32api --hidden-import win32gui ^
  --hidden-import win32process --hidden-import win32clipboard --hidden-import win32con ^
  --hidden-import numpy --collect-submodules pystray src\poe2loot\app.py
```
Artes: `%USERPROFILE%\Pictures\Wallpapers\PoE2\` (14 wallpapers oficiais 3840x2160). **Logo oficial do app:** `LogoOficial.png` na raiz do projeto (2048×2048 RGBA, fundo transparente, cedida pelo usuário) → recorte por componentes alpha (remove ruído de borda + RGB sob pixels transparentes), bbox `224..1823 × 334..1779`, salva como `src/poe2loot/web/static/assets/logo_scorpion.png` (884×800, usada no cabeçalho no lugar da antiga `logo_poe.png`, removida). O mesmo recorte gera `assets/icon.png` (256×256, ícone da bandeja/web) e `assets/icon.ico` (16–256 px, ícone do `.exe`, da janela WebView2 via `webview.start(icon=...)` e da barra de tarefas). A logo tem a arte do escorpião com balança/filtro e o texto “SCORPION · PATH OF EXILE 2 · PRICE FILTER LOOT” em prata com brilhos roxo/azul neon; `bg.jpg` continua sendo a wallpaper em 1920x1080.


## 11. Atualizações da rodada de testes (26/12/2026, madrugada)

- **Correção crítica de captura:** `screen_scan` quebrava com `int(None)` ao varrer células ocupadas quando existia linha antiga com `col/row = NULL`, abortando toda captura em jogo (exceção engolida em DEBUG). Corrigido (linhas sem col/row são ignoradas) e o watcher agora loga exceções como ERROR em `dist/logs/app.log`. Validado com teste de clipboard: captura registrada e logada.
- **Aba 2:** removida a trava `_last_text_fp` (que ignorava cópias consecutivas de texto idêntico, ex.: mesmo item copiado na aba 1 e depois na aba 2). Deduplicação agora é por `(fingerprint, aba, col, row)` no `capture_text`.
- **Janela nativa (WebView2):** `pywebview` adicionado; o `.exe` abre uma janela nativa "ScorpioN Filter Loot — PoE 2 Loot Assistant" (sem aba de navegador/endereço) e mantém o ícone na bandeja; fallback para navegador se WebView2 falhar; flag `--browser` força o modo antigo. Build PyInstaller inclui `--collect-all webview --collect-all pythonnet --collect-all clr_loader --hidden-import webview.platforms.edgechromium --hidden-import webview.platforms.winforms`.
- **Imagens:** a arte exibida prioriza o recorte real do jogo (`image_b64`); banco externo é só fallback. Nova tabela `image_gallery(key, image_b64, quality, updated_at)`: guarda o recorte mais limpo por base type (maior fração verde visível = menos tooltip) e o reutiliza; recopiar com o mouse na coluna direita gera um recorte limpo que atualiza a galeria.
- **Card “Sem preço”:** mostra o número de itens sem preço e, abaixo, “⏳ N em análise · aguardando limite do Trade MM:SS” quando há penalidade de rate-limit persistida; “✓ tudo analisado” quando zerado.
- **Rate-limit:** penalidade de 429 é persistida em `rate_limit_state` e respeitada (o worker dorme o tempo devido); a UI agora mostra a contagem regressiva e o processamento retoma sozinho.
- **Aviso:** nunca rodar smoke tests do `.exe` em paralelo ao app do usuário no mesmo banco; a trava de instância única (`data/app.lock`) impede duas instâncias do mesmo APP_DIR, mas testes em dev (APP_DIR diferente) podem duplicar capturas se apontarem para o mesmo DB.
- **Talismans = 2x2:** o prior estava errado como 1x3; corrigido em `CLASS_SIZES` (`"talismans": ((2, 2), True)`), validado com Spiny Talisman (fonte: poe2db/pathofmuffins/metabot — "Inventory size 2x2"). A linha errada da sessão 7 (`Bramble Branch`, col 3/row 4 1x3 sobrepondo a Glorious Plate) foi corrigida para col 2/row 5 2x2, e a galeria `spiny talisman` (recorte 1x3 sujo) foi limpa; recopiar o item atualiza o recorte real 2x2.
- **Catálogo local de arte/tamanhos (fontes oficiais do cliente):** novo `scripts/build_item_catalog.py` baixa `normalized/base_items.json` e `uniques.json` do ExileData (`data.exiledata.dev`, dump do GGPK, atualizado por patch) e gera `src/poe2loot/data/item_catalog.json.gz` (~66 KB) com **4.894 bases + 510 uniques**: nome EN → caminho DDS da arte oficial, largura×altura exatas da stash e classe. O app embute esse arquivo (`--add-data "src\poe2loot\data;poe2loot\data"`), resolve a arte por base type (ou nome do unique) e baixa o `.webp` limpo de `https://cdn.poe2db.tw/image/<dds>.webp` (mesmo DDS do cliente; sem tooltip/ALT), guardando em `item_icons(token, key, image_b64, updated_at)` e servindo em `GET /api/icon/<token>` com cache de 1 dia. A UI prioriza `icon_src` (cache local) → `icon_url` (CDN) → `image_b64` (recorte do jogo, fallback). Loop `icon_backfill_loop` baixa artes da sessão a cada 4 s, independente do rate-limit de preço. `resolve_icon_for_item`/`backfill_icons` usam o catálogo primeiro e o scrape antigo do poe2db só como último recurso. O prior de tamanho (`item_sizes.expected_sizes_for_item`) agora consulta `catalog_size(name, base_type, rarity)` antes da tabela de classes (tamanho exato do jogo para qualquer base/unique).
- **Rebuild:** incluir `--add-data "src\poe2loot\data;poe2loot\data"` além de `web/static`, `schema.sql` e `config.yaml`; com WebView2: `--collect-all webview --collect-all pythonnet --collect-all clr_loader --hidden-import webview.platforms.edgechromium --hidden-import webview.platforms.winforms`.

## 12. Lições aprendidas (processo)

- **Pesquisar antes de improvisar:** temos internet e acesso total ao PC/rede — antes de criar fallback, heurística ou tabela chutada (ex.: tamanho de classe, scraping da primeira imagem da página), buscar a fonte autoritativa atual (ex.: ExileData, dump do GGPK atualizado por patch) e validar o dado ao vivo. O problema dos ícones/tamanhos veio de chutes e scraping frágil; a solução veio de uma fonte oficial completa (nome EN → DDS + width/height) encontrada pesquisando.
- **Validar visualmente e com dados reais:** baixar/abrir as imagens e conferir contra o print do usuário; rodar o `.exe` congelado em diretório isolado com cópia do banco antes de entregar.
- **Não depender de sorte do usuário para descobrir bugs:** testar captura, banco e UI de ponta a ponta (incluindo rate-limit, abas 1–2, itens pendentes) antes de pedir novo teste.

## 13. Próximos passos / melhorias para outros usuários (rodada 26/12/2026, manhã)

- **Configurações no painel** (card abaixo de “Como usar”, persistidas em `app_state.settings_json`):
  - `stash_folder`: nome da pasta/aba de stash exibido no painel (padrão vindo do `config.yaml`: `AGENT FILTER`);
  - `tabs`: lista de abas monitoradas (números ou nomes próprios, ex.: `Dump,Rares,Currency`; até 30, deduplicadas). Botões do painel, validação de `active_tab` e submenu da bandeja usam `app.tabs()` dinamicamente (`tab_index` grava a posição 1..N; nomes não numéricos funcionam);
  - `sound_medium`, `sound_high`, `sound_volume` (0–1).
  - Rotas novas: `POST /api/settings` (salva e devolve estado) e `POST /api/sound/test` (`{kind, volume}`); `/api/state` agora inclui `settings`.
- **Alertas sonoros** (`src/poe2loot/sounds.py`): WAVs sintetizados em Python (sem assets) e tocados no Windows via `winsound` async; `medium` = chime E5→B5(+E6) ~0,58 s; `high` = fanfarra C5-E5-G5-C6 com acorde ~1,16 s. Disparados em `save_valuation` quando o item passa a `done` com tier `medium`/`high` (uma vez por item; respeita toggles/volume). Arquivos em `APP_DIR/data/sounds/{kind}_{pct}.wav`.
- **Layout**: coluna direita virou `side-col` com “Como usar” + “Configurações” (ocupa o espaço vazio), inputs/range/checkbox estilizados no tema PoE; abaixo da legenda do mapa há o **🏆 Pódio da sessão** (`#podium`: Top 3 itens mais valiosos da sessão por preço sugerido, layout 2º–1º–3º com medalhas, arte oficial, nome/base/preço; animações CSS `podiumPop` na entrada, `champGlow` + `podiumShine` no 1º lugar e `podiumFloat` na arte do campeão; só re-renderiza quando o ranking muda, via `podiumKey`), substituindo a lista/resumo que duplicava a tabela; topo redesenhado (lockup centralizado logo PoE + título + “ScorpioN Filter Loot”, pill de status no canto superior direito, hero mais compacto); `text_select=True` no WebView2 para editar campos; textos de ajuda e pasta dinâmicos.
- **Itens mágicos/normais sem linha de base** (ex.: `Shanking Emerald`, `Baronness' Havoc Raiment of the Antitoxin`): `item_catalog.infer_base_type` infere a base pelo nome usando o catálogo (base mais longa contida no nome, com borda de palavra) e o parser preenche `base_type` (o catálogo ganhou o nome de exibição como 5º campo). `catalog_lookup` também infere quando `base_type` está vazio; `resolve_icon_for_item` atualiza `base_type` de linhas antigas no banco. Isso dá arte oficial limpa (sem fundo verde do recorte) às jóias/robes mágicos e corrige o card “Sem preço” (agora conta itens `done` com tier `unknown` mesmo sem `estimated_ex`) e o relatório.
- **Sobreposição no mapa**: `capture_text` remove registros antigos da mesma sessão/aba cuja pegada cruza a do item recém-capturado (`_remove_overlapping_rows`; itens não podem ocupar as mesmas células) e o frontend desenha todos os itens em ordem de `id` (mais recente por cima, com fundo opaco quando há sobreposição) em vez de esconder o item sobreposto. Corrige o robe que sumia quando um registro antigo (jóia em célula sobreposta) o ocultava.
- **README.md reescrito** voltado a usuários/outros devs (uso, configurações de stash, requisitos de tela, fontes de dados, build, atualização do catálogo por patch, limitações).
- **Pódio histórico por liga** (`podium_history`, PK `(league, fingerprint)`): `save_valuation` chama `record_podium_entry` para itens `junk/medium/high` (guarda o maior `estimated_ex` já visto do item); `_seed_podium_history` popula na primeira execução a partir das sessões antigas (`sessions.league`); `get_state.history` devolve o top 3 da liga atual (`podium_history_top`). Card “🏆 Pódio histórico da liga …” no fim da coluna direita (mesmas animações do pódio da sessão, via `podiumHtml` compartilhado). Não reseta com “Nova sessão”.
- **Seleção de liga**: `settings.league` (default `config.yaml`); `current_league()` usada em sessão/câmbio/Trade/Scout/relatório; `available_leagues()` combina `leagues_json` (baixado do Trade `/data/leagues` por `refresh_leagues`, tarefa criada no worker) com fallback local (`liga`, `Standard`, `Hardcore`, `HC liga`). Ao trocar a liga: atualiza `cfg.league`, limpa `rates_json`/snapshot, atualiza `sessions.league` da sessão atual e dispara recarga de câmbio em background; `find_cached_valuation` filtra por liga; `Pricer._price_one` garante snapshot da liga atual; `PricingEngine.set_snapshot` atualiza o snapshot do motor; `__init__` sincroniza `cfg.league` com a liga salva.
- **Câmbio manual**: botão “↻ Atualizar” ao lado da linha de câmbio → `POST /api/rates/refresh` → `AppState.refresh_rates_sync()` (força `refresh_rates(force=True)`, atualiza snapshot do motor e devolve estado com `rates_refreshed`).
- **Idiomas (PT-BR / EN / ES):** `settings.language` (`normalize_language` em `src/poe2loot/i18n.py`); interface web traduzida por `web/static/i18n.js` (`data-i18n`, `t(chave, vars)`), rota `/i18n.js`; bandeja e relatório `.md` usam `ui_text()` do `i18n.py`. Itens/bases/raridades permanecem em inglês. `settings.welcome_hidden` controla o popup de boas-vindas (não mostrar novamente).
- **Remodelagem da UI:** Configurações saiu da coluna fixa e virou **modal** aberto pelo botão `⚙ Configurações` no topo direito (abaixo do status “Ouvindo o clipboard”, ao lado de “Como usar”); “Como usar” virou **popup de boas-vindas** no primeiro carregamento (reaberto pelo botão “Como usar” no topo e também pelo botão “Como usar” ao lado de “Salvar configurações” no modal de configurações; `#welcomeModal` tem z-index 70 sobre o modal de configurações e Esc fecha o popup antes), com checkbox “Não mostrar novamente”. A coluna direita segue a ordem **1) Pódio histórico da liga, 2) Pódio da sessão, 3) Itens capturados** (tabela compacta `Faixa | Item | Preço sugerido | Trade`; sessão/liga agora ficam numa linha própria `#sessionLabel` logo abaixo do título “Itens capturados”, sem quebra); o mapa fica sozinho à esquerda; a linha de **câmbio + ↻ Atualizar** virou barra fixa entre os cards e o grid (não é configuração).
- **Rodapé:** `ScorpioN PoE 2 Price Filter Loot - 2027 · v0.6` (texto fixo de marca, igual nos três idiomas; a descrição longa do Modo A deixou de aparecer no painel). Versão atual do projeto: **v0.6** (`__version__ = "0.6.0"` e `pyproject.toml`); plano: em 2027 lançar a **1.0**.
- **Layout largo + mapa alinhado:** `.wrap` usa `max-width: 1720px` (aproveita melhor telas 1440p, reduzindo as laterais vazias; em 1080p também ocupa quase toda a largura). O `map-panel` estica na grade (`align-items: stretch`) e o `fitMap()` no JS dimensiona o `map-wrap` como quadrado exato para a altura da coluna direita (pódios + itens), centralizando título/legenda na mesma largura do mapa; `resize` e cada atualização de estado refazem o cálculo.
- **🎨 Temas (`settings.theme`):** `normalize_theme` em `app.py` aceita `scorpion` (oficial/padrão — roxo + azul neon, combina com a logo nova; `twitch` legado é migrado), `ember`, `ivory` e `obsidian`; persistido em `settings_json`, enviado no `POST /api/settings` e devolvido em `/api/state`. Frontend aplica `data-theme` em `<html>` (`applyTheme`); o seletor `#setTheme` no modal faz pré-visualização ao vivo (fechar sem salvar reverte). Todo o CSS usa variáveis (`--gold`, `--gold2`, `--panel`, `--line`, `--text`, `--accent-fill`, `--cell-bg`, `--champ-*`, `--bg-filter`, `--logo-shadow`, badges etc.) com blocos `[data-theme=...]`; o tema Scorpion usa gradiente roxo `#9146ff` → azul neon `#00c8ff` em botões/aba ativa, bordas roxas e brilhos ciano.
- Testes: 160 (novos: catálogo de sons com 7 WAVs distintos, sons de ranking/configuração, eventos de ranking do pódio, tema Scorpion/migração de `twitch`).
- Testes: 147 (novos `tests/test_settings_and_sounds.py` + `tests/test_item_catalog.py`); validado via API em servidor local (settings, som volume 0, aba inválida → 400, páginas estáticas).

## 14. Melhorias de layout e sons (26/12/2026, manhã)

- **Tema renomeado:** "Twitch" virou **Scorpion** (id `scorpion`, padrão; `twitch` legado é migrado em `normalize_theme`/`normalizeTheme`). Seletor de temas sem emojis: `Scorpion`, `Ember`, `Marfim`, `Obsidiana`.
- **Cabeçalho em 3 colunas:** `.hero` virou grid `left | center | right` — pill "Ouvindo o clipboard" à esquerda, lockup da logo + títulos + subtítulo centralizado à direita da logo (subtítulo alinhado com o bloco de texto) e botões "Como usar"/"⚙ Configurações" à direita; sem espaço vazio à esquerda. Em ≤1320px vira pill/buttons em cima e centro embaixo; ≤980px empilha centralizado. Marca atualizada para **ScorpioN Price Filter Loot** (cabeçalho, boas-vindas, `app` no `/api/state`, título da janela e bandeja).
- **Barra de câmbio:** texto grande em chips com ícones oficiais do jogo (`assets/currency/{divine,chaos,exalted}.png`, 64×64, baixados do CDN oficial `web.poecdn.com` via `IconUrl` do catálogo PoE2Scout; rotas `/assets/currency/...`): `1 Divine ≈ X Ex (≈ Y Chaos)`, `1 Chaos ≈ Z Ex (≈ W Divine)`, `1 Exalted = 1 Ex (moeda base)`; título "CÂMBIO · PoE2Scout · liga"; botão **↻ Atualizar** separado por divisória à direita (`margin-left:auto`).
- **Rodapé:** mais respiro (`margin-top:26px; padding-top:22px`) e linha divisória centralizada em gradiente acima do texto `ScorpioN PoE 2 Price Filter Loot - 2027 · v0.5`.
- **Sons (`sounds.py`):** catálogo com 7 sons sintetizados — `sparkle` (Brilho de Loot, PoE 2, padrão 🟡), `medium` (chime clássico), `coin` (Moeda/Exalted), `high` (fanfarra clássica), `divine` (Divine Drop, PoE 2, padrão 🟢), `podium` (anúncio 2º/3º) e `champion` (fanfarra especial Top 1). Configurações novas em `settings_json`: `sound_medium_kind`, `sound_high_kind`, `sound_rank`/`sound_rank_kind`, `sound_champion`/`sound_champion_kind`; validação via `normalize_sound_kind`. Slider de volume `step="1"` (1 em 1%). Modal de Configurações ganhou selects de som + botão Testar por evento (teste toca o som selecionado com o volume atual via `POST /api/sound/test {kind, volume}`). `record_podium_entry` agora retorna `"champion"` (novo Top 1), `"rank"` (novo 2º/3º) ou `None`; `save_valuation` toca o alerta da faixa e, se o pódio mudou, agenda o som de ranking logo após (`threading.Timer` com `sound_duration` + 0.18s) para não cortar o primeiro. O som ouvido no instante do `Ctrl+Alt+C` é do próprio PoE — o app não toca nada na captura, só após a precificação/ranking.
- Testes: **160 passando**; `ruff`/`mypy` limpos; validado visualmente (painel Scorpion e modal de Configurações com os novos selects/slider).

## 15. Ajustes de layout (ordem, rankings, cores dos títulos e fontes)

- **Ordem invertida:** a barra de **Câmbio** subiu para logo depois das abas e os **cards de totais analisados** desceram para baixo dela (ordem: abas → câmbio → totais → grid mapa/ranking/itens).
- **Barra de câmbio preenchendo o vazio:** `.rates-chips` virou grid de 3 colunas iguais (`repeat(3, minmax(0,1fr))`), com cada chip centralizado, ocupando o espaço antes vazio até o botão ↻ Atualizar (separado pela divisória à direita); em ≤900px vira coluna única. Texto do chip Exalted deixou claro que é a base: `1 Exalted = 1 Ex` + `moeda base · 1:1` (Exalted Orb é a moeda-base da cotação; 1 Ex = 1 Ex por definição).
- **Rankings renomeados/ alinhados:** os dois títulos agora usam o mesmo `.panel-title` (mesma fonte/tamanho/cor, alinhados à esquerda): **“🏆 Ranking Top 3 da Liga {liga}”** e **“🏆 Ranking Top 3 da Sessão de Análises”** (antes o da sessão era um cabeçalho pequeno em maiúsculas). i18n PT/EN/ES atualizado.
- **Títulos no azul neon + fontes levemente maiores:** nova variável `--title-accent` por tema (Scorpion `#84ecff` neon; Ember dourado; Marfim marrom; Obsidiana prata) aplicada a `.panel-title`, `.card .label`, `th`, `.rates-league span`, `.podium-rank`, `.sound-subhead` e títulos dos rankings. Tipografia aumentada ~1–2px nos títulos/subtítulos/textos (h1 40px, painel 17px, cards 13/32/13px, tabela 14px, câmbio 20/23px, pódios +1px, botões/inputs 14px, modal 14,5px). Para manter **sem scroll** em 2560×1440, `wrap` bottom padding 30px e rodapé `margin-top:22px/padding-top:18px` (mantendo a linha divisória).
- **Contornos dos rankings:** removido o brilho/contorno amarelo (ou verde) por faixa do item nos slots do pódio (`.podium-slot.medium/.high`), que deixava o 2º/3º lugares da liga com borda amarela quando os itens eram de valor médio. Agora os slots seguem cores de ranking por tema (`--rank2-border/glow`, `--rank3-border/glow`): no Scorpion, 2º em prata/azul claro e 3º em violeta, combinando com o Top 1 ciano/roxo; Ember mantém prata/bronze, Marfim e Obsidiana têm tons próprios.
- Testes: 160 passando; `ruff`/`mypy` limpos; conferido visualmente no tema Scorpion (sem abrir/matar processos do Edge do usuário — screenshot headless com perfil isolado).

## 16. Correção de ícones (Bow12), tabela de itens maior e auto-update do câmbio

- **Ícones corretos (caso Mind Strike Greatbow × Kraken Strike):** o CDN do poe2db servia `Bow12.webp` (Greatbow) com o mesmo bitmap do `Bow11.webp` (Double Limb Bow), embora o mapeamento do ExileData (`Greatbow → Art/.../Bow12`) estivesse certo. Solução: `item_catalog.py` passou a usar como fonte primária o espelho `https://art.pobredux.com/poe2/<dds>.webp` (verificado: Bow12 = arco bege com empunhadura/string vermelha, igual ao print do jogo; Bow11 = arco duplo escuro; 62/62 amostras do catálogo/sessão retornaram 200) e mantém `cdn.poe2db.tw` (webp/png) só como fallback. `ICON_SOURCE_VERSION = "pobredux-1"`: na inicialização o app compara `app_state.icon_source_version`; se mudou, executa `DELETE FROM item_icons` uma vez e o backfill baixa tudo da fonte nova (corrige também o cache local antigo). `fetch_icon_data` detecta MIME webp/png pelo magic (`RIFF`) ao montar o data URL. `state_icon` recalcula a URL pelo catálogo, então itens já salvos (ex.: sessão 24) passam a exibir a arte corrigida sem recapturar.
- **Tabela “Itens capturados”:** thumbnails de 36×36 → **64×64** (`flex: 0 0 64px`, borda arredondada, placeholder `?` quando sem arte), `.item-cell` com `gap:10px`; células com `vertical-align: middle` (faixa/badge, preço e Trade centralizados verticalmente na linha), coluna Faixa centralizada horizontalmente (`width:88px`), cabeçalho `FAIXA` também centralizado; coluna Item `min-width:230px`.
- **Auto-update do câmbio:** `RATES_AUTO_MINUTES = 15`; `AppState._rates_auto_at` guarda o próximo horário, thread `rates-auto` (`_rates_auto_loop`) verifica a cada ≤15 s e chama `_refresh_rates_bg()` quando vence (`_auto_refresh_rates_if_due`, testável); `_refresh_rates_bg()`/`refresh_rates_sync()` reiniciam o contador (15 min) ao final. `/api/state` ganhou `rates_auto: {minutes, next_in}`. Na barra de câmbio, abaixo do botão **↻ Atualizar**, aparece `Auto: a cada 15 min · próxima em MM:SS` (i18n PT/EN/ES), contando regressivo a cada refresh da UI.
- Testes: **161 passando** (novos: URLs pobredux/fallback de Bow12 no catálogo; `test_rates_auto_interval_and_icon_cache_migration` cobrindo `rates_auto`, disparo do auto-update e limpeza do cache de ícones); `ruff`/`mypy` limpos; smoke test no `.exe` congelado validou sessão 24 com `Mind Strike` servindo `Bow12` correto do pobredux (hash idêntico ao arquivo baixado) e `Kraken Strike` em `Bow11`.

## 17. Coluna “Confiança” com radar de emojis

- A tabela “Itens capturados” ganhou a coluna **Confiança** entre **Preço sugerido** e **Trade** (5 colunas; `colspan=5` no estado vazio): pill centralizado com “radar” de 3 emojis + rótulo traduzido — **Alta** `🟢🟢🟢`, **Média** `🟡🟡⚪`, **Baixa** `🔴⚪⚪` (sem confiança/pendente mostra `—`). Tooltip (`confHint_high/medium/low` em PT/EN/ES) explica o critério. O texto `· confiança …` saiu do `price-meta`, que agora mostra só `p25–p75 …`.
- **Como a confiança é calculada (`pricing/statistics.py::confidence_from_summary`):** após a limpeza anti-price-fixer (colapso por vendedor, idade > 7 dias, piso de 25% da mediana bruta, outliers por IQR 1,5), usa-se a amostra válida `n` e a dispersão `(p75-p25)/mediana`: **Baixa** se `n < min_samples` (5); **Alta** se `n >= 2*min_samples` (10) e dispersão ≤ 0,5 (faixa p25–p75 até metade da mediana); **Média** nos demais casos (`n >= 5`, mas menos de 10 anúncios ou dispersão > 0,5). Commodities com taxa de referência do PoE2Scout (ex.: moedas) recebem confiança Alta por definição (`_price_commodity`). A confiança **não** depende do número de relaxamentos/variantes de busca: o motor tenta consultas alternativas quando não acha anúncios, mas a confiança vem só da amostra final limpa.
- Testes: 161 passando; `ruff`/`mypy` limpos; validado visualmente (sessão 24 com a coluna Confiança ao lado do preço); `.exe` recompilado com a coluna.

## 18. Modal de confirmação de nova sessão e tooltip do mapa com o tema

- **Nova sessão sem `confirm()` nativo:** o botão “Nova sessão” agora abre `#confirmModal` (mesmo visual dos modais de Configurações/boas-vindas, z-index 80) com título traduzido, mensagem `confirmNewSession`, botões **Cancelar** (ghost) e **Confirmar** (primário). Fecha por ✕, Cancelar, clique fora ou Esc; Confirmar faz `POST /api/session/new`, esconde o tooltip do mapa e atualiza o estado. Novas chaves i18n: `confirmNewSessionTitle`, `cancel`, `confirm`.
- **Tooltip do mapa 100% estilizado pelo tema:** removidos os `title` nativos dos `.map-item` (e o tooltip padrão do Windows). Novo `#mapTooltip` (fixed, `pointer-events:none`, z-index 55 abaixo dos modais) posicionado ao lado do cursor com flip automático perto das bordas da janela (16 px de folga), atualizado em `mousemove` (responsivo, aparece na hora) e escondido em `mouseleave`/scroll/blur. Conteúdo montado por `mapTooltipHtml`: miniatura 46 px, nome + base/raridade/ilvl, badge da faixa, preço sugerido + equivalência Ex/Chaos/Div, linhas **Tamanho** (2×4), **Aba / Célula**, **Faixa p25–p75** e **Confiança** (radar de emojis + rótulo com tooltip explicativo). Cores/bordas/fundo usam as variáveis do tema ativo (`--modal-bg-*`, `--line`, `--title-accent`, `--gold2` etc.) e uma borda superior na cor da faixa (`tier-junk/medium/high/unknown/pending`, via `--tip-accent`). O tooltip se atualiza sozinho quando o `renderMap` re-renderiza (ex.: item sai de ⏳ para precificado) sem piscar.
- Testes: 161 passando; `ruff`/`mypy` limpos; validado visualmente via CDP headless isolado (modal de confirmação e tooltip na sessão 24, sem tocar em processos do Edge do usuário); `.exe` recompilado.

## 19. Ícones de faixa (lixo/moeda/saco), alinhamento da tabela e contorno do tooltip

- **Ícones de faixa em SVG no lugar das bolinhas:** `tierIcon(tier)` em `app.js` gera SVGs inline 15×15 (`currentColor`) — **Lixo** = lixeira vermelha, **Médio** = moeda dourada com losango, **Alto** = saco de dinheiro verde com cifrão, **Sem preço** = círculo tracejado com `?`, **Analisando** = ampulheta. Aplicado nos badges da tabela, no badge do tooltip e nos rótulos dos cards de totais (`[data-tier-icon]` preenchidos por `initTierIcons`), mantendo o texto traduzido e as cores da faixa; a confiança continua com o radar de 3 bolinhas (🟢🟢🟢 / 🟡🟡⚪ / 🔴⚪⚪), então não há mais repetição de bolinhas entre faixa e confiança.
- **Tabela “Itens capturados” alinhada:** `table-layout: fixed; min-width:640px`, larguras fixas por coluna (Faixa 92px, Preço 190px, Confiança 108px, Trade 96px; Item flexível), todos os cabeçalhos e células centralizados; o bloco miniatura+texto do Item fica centralizado na coluna (`justify-content:center`, texto interno left) e o preço (3 linhas) centralizado no próprio bloco; Trade e badge de faixa centralizados.
- **Tooltip com contorno do tema:** `.map-tooltip` usa o contorno do tema ativo (`border: 1,5px solid var(--line)`) com o topo mais destacado (3px) em `var(--title-accent)` — no Scorpion, borda roxa e topo azul neon — e glow `var(--modal-glow)`; a cor da faixa fica só no stash, no badge/ícone e na miniatura interna, sem pintar o contorno do tooltip (a pedido do usuário, para não duplicar o contorno vermelho/amarelo/verde do mapa). A borda da miniatura (46px) também segue `var(--line)`.
- **Coluna Faixa sem estouro:** os rótulos `tier_*` perderam os emojis (o ícone SVG já indica a faixa; antes ia ícone + emoji + texto) e a coluna Faixa passou a **112 px** com badge compacto (`padding:3px 8px`, `gap:4px`, `font-size:11px`, `max-width:100%`, `white-space:normal` para palavras longas como “Analisando”/“Aguardando” em qualquer idioma), impedindo que o texto invada a coluna Item; `tier_error` novo para status de erro. Larguras: Faixa 112 · Item flexível · Preço 190 · Confiança 108 · Trade 96.
- Testes: 161 passando; `ruff`/`mypy` limpos; validado visualmente via CDP headless isolado (tabela alinhada com ícones e tooltip temático); `.exe` recompilado.


## 20. Versão v0.6: alerta de análises concluídas, repaginada do áudio e variantes de arte (Blood Pelt)

- **Versão v0.6:** `__version__ = "0.6.0"`, `pyproject.toml` 0.6.0, rodapé `ScorpioN PoE 2 Price Filter Loot - 2027 · v0.6` nos 3 idiomas.
- **Som de “análises concluídas”:** novo evento `sound_complete` (bool, padrão `True`) + `sound_complete_kind` (padrão `tritone`). `play_complete_sound()` em `AppState`; o gatilho ocorre em `save_valuation` quando o item processado estava `pending` e, após o update, o `COUNT(*)` de `pending` da sessão chega a 0. A sequência de sons no `save_valuation` ficou **faixa → ranking → análises concluídas**, com `threading.Timer` usando `sound_duration` para não cortar um som no outro. `tritone` é um toque curto de 3 notas ascendentes (C6-E6-G6, ~0,86 s), inspirado no alerta clássico do iPhone.
- **Catálogo de áudio ampliado (11 sons):** `sparkle`, `medium`, `coin`, `bell` (Sino de Prata), `high`, `divine`, `harp` (Harpa Etérea), `coins` (Chuva de Moedas), `podium`, `champion`, `tritone` (Toque Clássico). Removida a menção “(estilo PoE 2)” dos títulos; nomes temáticos em PT/EN/ES: Brilho de Loot, Chime Clássico, Moeda / Exalted, Sino de Prata, Fanfarra Clássica, Orbe Divino, Harpa Etérea, Chuva de Moedas, Anúncio de Pódio, Campeão da Liga, Toque Clássico.
- **Configurações de áudio repaginadas:** modal com painel `.sound-panel` dividido em “Alertas de itens” (Alto valor, Valor médio, **Análises concluídas**) e “Ranking histórico da liga” (Novo 2º/3º lugar, Novo Top 1), cada linha num `.sound-card` com ícone-medalhão (SVG de faixa para alto/médio, sino para conclusão, troféu para ranking), título + subtítulo explicativo, seletor de som e botão Testar; slider “Volume geral” 1 em 1% no rodapé do painel.
- **Blood Pelt — Tournament Mail com arte errada:** o ExileData lista 3 bases com o mesmo nome `Tournament Mail` e DDS diferentes: `BodyStrDex12a` (fogo, vermelho), `BodyStrDex12b` (frio) e `BodyStrDex12c` (raio, azul/dourado — igual ao jogo). O `build_item_catalog.py` deduplicava por nome e guardava só o `a`. Correção: o catálogo agora tem a seção `variants` (2 grupos: `tournament mail` e `runeforged tournament mail`) com `[dds, w, h, class, name, implicit_texts]`; `catalog_lookup(..., raw_text=...)` extrai **somente** as linhas `{ Implicit Modifier ... }` do texto copiado e escolhe a variante cujas palavras do implícito batem (ex.: `+24(20-25)% to Lightning Resistance` → `BodyStrDex12c`). `apply_catalog_icon_url`, `state_icon`, `resolve_icon_for_item`, captura e `podium_history` (nova coluna `raw_text`, com ALTER para bancos existentes, seed/upsert/leitura) passam o `raw_text`; 404 no pobredux cai no fallback poe2db (que tem o c correto). Itens já salvos são corrigidos via `state_icon`/backfill.
- Testes: **163 passando** (novos: resolução de variantes de Tournament Mail por implícito; som de conclusão ao terminar o último pendente + toggle/kind/volume); `ruff`/`mypy` limpos; validado visualmente (configurações repaginadas, Blood Pelt azul/dourado no mapa/ranking/tabela, rodapé v0.6).


## 21. Stashes por sessão (substitui abas 1–14) e requisito de stash padrão 12×12

- **Sem seleção de aba do jogo:** removidos `settings.stash_folder`/`settings.tabs`, o painel “Aba ativa da pasta” e os botões fixos 1–14, o campo “Abas monitoradas” das Configurações e o submenu de abas da bandeja (agora só Abrir painel / Nova sessão / Sair). O app nunca soube qual aba do jogo estava aberta; a correlação manual era só rótulo/mapa.
- **Stashes da sessão:** nova tabela `session_stashes(session_id, page, created_at, PK(session_id,page))`; `_ensure_session` cria a Stash 1 automaticamente (e migra sessões antigas com `tab` numérico para páginas equivalentes via `_init_stash_pages`, preservando `active_tab` legado como `active_stash`). Métodos: `stashes()`, `get_active_stash()`, `set_active_stash(page)`, `add_stash()` (próxima página, já ativa), `clear_stash()` (apaga só `session_items` da stash ativa, mantém a página vazia e o histórico). Rotas: `POST /api/stash/select {page}`, `/api/stash/add`, `/api/stash/clear` (devolve `stash_cleared`). `/api/state` expõe `active_stash`, `stashes` e `session_started_at` (removeu `active_tab`/`tabs`).
- **Captura:** `capture_text` usa a stash ativa (`tab` = str(page), `tab_index` = page); `calibration_for()`/`cursor_cell()` usam a grade única 12×12 (default 2560×1440: `22,214`, célula 70); `screen_scan` checa células ocupadas só da stash ativa. `save_valuation` ignora item inexistente (limpo enquanto estava na fila).
- **UI:** painel “Stashes da sessão” com botões `Stash 1`, `Stash 2`… e ações **Limpar stash** (modal estilizado `#clearModal` de confirmação) e **+**; mapa mostra “Mapa · Stash N”. Sessão sem número: `Sessão atual · data/hora · liga` (data local formatada no JS) e relatório `.md` com título “Relatório da Sessão” / “Session Report” / “Informe de la Sesión”, coluna `Stash/Célula` e `Stash {tab}`; i18n de tabela/tooltip usa `Stash N · (col,row)`.
- **Como usar / GitHub:** passo 2 agora diz explicitamente para usar **somente aba de stash padrão (12×12)** — Quad/Premium Plus 4× (24×24) e abas especiais não são mapeadas (o preço continua funcionando, mas sem posição no mapa); passo 5 explica `+` para nova stash na mesma sessão e `Limpar stash` para reaproveitar a mesma; `README` atualizado (sem `AGENT FILTER`/abas monitoradas).
- Testes: **163 passando** (novo `test_session_stashes_add_select_clear_and_new_session`, settings sem pasta/abas, títulos de relatório atualizados); `ruff`/`mypy` limpos; validado visualmente via CDP headless isolado (adicionar Stash 2 ativa mapa vazio mantendo tabela/itens da Stash 1; modal Limpar stash).


## 22. Layout matemático (resultados abaixo) e câmbio atualizado ao abrir

- **Nova ordem da página:** Header → **Câmbio** → **toolbar compacta “Stashes da sessão”** (título + dica curta + botões Stash 1/2… + `Limpar stash` + `+` numa única linha centralizada) → **grid mapa 12×12 + rankings/itens** → **cards de resultados** (Total estimado, Lixo, Valor médio, Alto valor, Sem preço) → rodapé. A linha de stashes ocupa o lugar que antes era dos cards e os totais/resultados desceram para baixo do mapa/da stash (“na matemática, totais vêm depois”); `.cards { margin:16px 0 0; }`. A dica visível encurtou para “(use + para adicionar outra stash na mesma sessão)”.
- **Câmbio fresco ao abrir:** `Pricer._main` agora chama `await self.app.refresh_rates(force=True)` no startup (antes chamava sem `force`, pegando o `rates_json` da sessão anterior) e reinicia o contador do auto-update. Além disso, `refresh_rates(force=True)` passa `use_cache=False` ao `scout_snapshot`/`ScoutClient` — antes o cache SQLite do Scout (TTL 1200 s) devolvia o snapshot antigo mesmo com `force`. Agora `force` (abertura do app, botão ↻ Atualizar, auto-update de 15 min e troca de liga) busca dados frescos no PoE2Scout; depois segue o ciclo normal e o botão manual também reinicia o contador.
- Testes: 164 passando (inclui `test_refresh_rates_force_bypasses_scout_cache`); `ruff`/`mypy` limpos; validado visualmente (nova ordem/toolbar compacta) e no `.exe` congelado (câmbio com `fetched_at` novo já na abertura).


## 23. Correção do download do relatório `.md` na janela nativa

- **Causa:** no pywebview (WebView2/edgechromium), `webview.settings["ALLOW_DOWNLOADS"]` é `False` por padrão; o handler `on_download_starting` cancelava silenciosamente qualquer download (`args.Cancel = True`). No navegador comum funcionava, na janela nativa não.
- **Correção:** `run_native` agora define `webview.settings["ALLOW_DOWNLOADS"] = True` antes de `create_window`; o clique em **Baixar relatório .md** (`window.location = "/api/report.md"`) dispara o `SaveFileDialog` nativo do pywebview.
- **Nome do arquivo:** `GET /api/report.md` gera `Content-Disposition` com timestamp local `relatorio-poe2-YYYYMMDD-HHMM.md` (antes era fixo `relatorio-poe2.md`), facilitando guardar um `.md` por sessão.
- Testes: **165 passando** (novo `test_native_window_allows_report_download` garantindo `ALLOW_DOWNLOADS=True` e `gui=edgechromium`); `ruff`/`mypy` limpos; `.exe` recompilado e rota `/api/report.md` validada no smoke test (200, `text/markdown`, filename com timestamp, texto do relatório).


## 24. Preparação para o lançamento público (beta v0.6.0)

- **Licença e docs:** `LICENSE` (MIT, assets da GGG fora da licença); `README.md` agora em **inglês** (principal, com screenshot, download, requisitos, SmartScreen, limitações, fontes de dados, build) e `README.pt-BR.md` (tradução); `CONTRIBUTING.md`, `CHANGELOG.md`, templates de issue/PR em `.github/`. O placeholder `OWNER/REPO` em `.github/ISSUE_TEMPLATE/config.yml` (link de Security Advisories) deve ser trocado pelo usuário ao criar o repositório no GitHub. Screenshot do painel em `docs/images/panel.png`.
- **Limpeza do repo público (100% passivo):** removidos `ingest/scanner.py`, `ingest/humanized.py`, `ingest/screen.py`, `tests/test_scanner.py`, `scripts/phase3_hover_probe.py`, probes fase 0, `docs/*` antigos e o mega prompt interno `Start poe-2-autonomous-loot-pricing-agent.md`; CLI agora só tem `doctor/parse/price/rates` (comandos `snapshot/calibrate/scan` removidos); `winenv.py` só tem leitura passiva do clipboard; `window.py` só tem a sonda de janela (`Win32WindowProbe`); `config.py`/`config.yaml` sem `mode`, `safety`, `input_mode`, `auto_list_min_exalted`, etc. (stashes: 1 aba padrão 12x12); `pyproject.toml` sem `pyautogui/pynput/mss/fastapi/uvicorn` e com `pywebview`/`pystray` nas deps; `email pessoal` removido do `user_agent` (genérico, comentário para o usuário colocar a URL do repo).
- **Calibração por resolução:** `calibration_for(tab, client_size)` usa (1) perfil manual salvo em `app_state.calibration_json` (`POST /api/calibration`), (2) grade embutida medida ao vivo (`BUILTIN_CALIBRATIONS`: 2560x1440 → grid 22,214 célula 70), (3) escala proporcional da referência para resoluções 16:9 (status `scaled`), (4) `None` (status `missing`, item sem posição no mapa) para outras proporções. `cursor_cell`/`screen_scan` detectam o tamanho real da área cliente via `_game_window_rect()` (não usam mais `cfg.game.client_width/height`); `/api/state` expõe `calibration` (`status`, `detected`, `reference`, `profiles`); a UI mostra `#calibNote` (aviso de grade estimada/ausente) e o `fitMap` considera a altura dele. **1920x1080 (Monitor2 do usuário): ainda usa escala proporcional (16.5, 160.5, 52.5) — medir a grade real e adicionar em `BUILTIN_CALIBRATIONS` quando validado.**
- **Aviso de cliente não-EN:** `localized_item_header_language`/`looks_like_item_text` detectam texto de item em PT-BR/ES/DE/FR; `capture_text` grava `notice_json` (`set_notice("noticeClientEnglish", lang=...)`, expira em 120s, exposto em `/api/state` → `notice`) e a UI mostra o toast `#toast` (i18n `noticeClientEnglish`). O parser continua EN-only.
- **Hardening HTTP local:** `Handler` valida `Host` (127.0.0.1/localhost/[::1] na porta real) e em POST valida `Origin` + bloqueia `Sec-Fetch-Site: cross-site` (403); JSON inválido retorna 400; `X-Content-Type-Options: nosniff`. Nova rota `POST /api/calibration`.
- **Build/CI:** `scripts/build_exe.py` gera `build/version_info.txt` (metadados de versão do Windows), roda PyInstaller onefile com todos os `--add-data`/hidden imports e grava `dist/PoE2LootAssistant.exe.sha256`; `.github/workflows/ci.yml` (Windows, Python 3.13: ruff, mypy, pytest, `node --check`) e `.github/workflows/release.yml` (tag `v*`: testa, builda e publica Release com exe + sha256 via `gh`).
- **Testes:** 141 passando (novo `tests/test_portability_and_security.py`: perfis de calibração/escala/degradação, cursor em grade 16:9, aviso de idioma, bloqueio de Host/Origin/CSRF e rota de calibração); `ruff`/`mypy` limpos. (Testes de scanner/humanized removidos junto com o código legado.)


## 25. Repositório GitHub privado, guias completos e escala 16:9

- **GitHub:** repositório privado criado em `https://github.com/thiagohille/poe2-loot-assistant` (branch `main`), com remoto `origin` configurado e push inicial feito. Histórico reescrito (`git filter-branch`) para trocar o e-mail pessoal dos commits por `360972813+thiagohille@users.noreply.github.com`; identidade local do repo ajustada para o mesmo noreply. `OWNER/REPO` substituído pela URL real em `.github/ISSUE_TEMPLATE/config.yml`.
- **Guias:** `docs/GUIA_DO_USUARIO.md` (PT-BR) e `docs/USER_GUIDE.md` (EN) — guia completo (ideia, benefícios, conformidade com ToS da GGG, requisitos, instalação/SmartScreen, fluxo, tour do painel, metodologia de preço, configurações, resoluções/calibração, relatório, sons, catálogo, idiomas, privacidade, FAQ/troubleshooting, limitações, CLI/API, como reportar, licença). READMEs EN/PT-BR ganharam seções "The idea/A ideia", benefícios e "Compliance, legality & GGG Terms of Use / Conformidade, legalidade e Termos de Uso da GGG", com link para os guias.
- **Escala proporcional 16:9 (resposta à dúvida do usuário):** confirmado que o cálculo de proporção já é o comportamento implementado para qualquer resolução 16:9 (`escala = largura/2560 = altura/1440`): 1920x1080 ×0,75 → grid (16.5,160.5) célula 52.5; 3840x2160 ×1,5 → grid (33,321) célula 105. 2560x1440 continua exato; 16:10/21:9 ficam sem grade (status `missing`) até perfil manual. Teste de 4K e 16:10 adicionado em `tests/test_portability_and_security.py`. 1920x1080 segue como estimativa (`scaled`) até validação real no Monitor2 do usuário.
- **Release v0.6.0 testado (privado):** tag anotada `v0.6.0` enviada em `e67f9cf`; workflow `Release #1` concluiu com sucesso em 2m27s (testes + build + `gh release create`), publicando o Release privado `v0.6.0` com `PoE2LootAssistant.exe` (86.6 MB, digest sha256 `92faedea...`) e `PoE2LootAssistant.exe.sha256` (89 bytes).
- **Pendências antes de abrir o repo:** limpar histórico dos arquivos legados removidos (`Start ...md`, scanner/humanized/docs antigos continuam em commits antigos) — ou criar histórico limpo; enriquecer as notas do Release (o primeiro release só mostrou "Full Changelog"); validar 1920x1080 no Monitor2; revisar tópicos/descrição e tornar público.


## 26. Apoio ao projeto (Buy Me a Coffee / Patreon)

- **Backend:** `SupportSection` em `config.py` (`support.buy_me_a_coffee`, `support.patreon`, default vazio) + campo `support` em `AppConfig`; `config.yaml` traz as chaves vazias com comentário. `AppState.support_links()` sanitiza (só `http://`/`https://`, máx. 300 chars) e devolve `[{id: "coffee"|"patreon", url}]`; exposto em `/api/state` (`support`). Botão só aparece se houver ao menos um link configurado.
- **UI:** botão `#btnSupport` ("☕ Apoie"/"☕ Support"/"☕ Apoyar") no header (oculto sem links), link no rodapé (`#footerSupportWrap`/`#footerSupport`) e modal temático `#supportModal` com texto "O assistente é gratuito... custa tempo e tokens de IA" + botões **Buy Me a Coffee** (amarelo) e **Patreon** (vermelho) com `target="_blank" rel="noopener noreferrer"` (o pywebview abre links externos no navegador padrão via `OPEN_EXTERNAL_LINKS_IN_BROWSER=True`). Fecha por ✕, Fechar, clique fora e Esc. i18n PT/EN/ES (`support*` em `web/static/i18n.js`; `tray_support` em `i18n.py`).
- **Bandeja:** menu ganha "☕ Apoie este projeto" (abre o primeiro link de apoio) quando configurado.
- **Docs:** READMEs EN/PT-BR e guias ganharam seção "Support the project / Apoie o projeto" e item 22 no sumário dos guias. **Placeholders `SEU_USUARIO` nas URLs de Buy Me a Coffee/Patreon (READMEs, guias e config.yaml vazio) precisam ser trocados pelas URLs reais do usuário antes de publicar o build/release.**
- **Testes:** 142 passando (novo `test_support_links_are_sanitized_and_exposed_in_state`: estado vazio, sanitização `javascript:`, link único/dois links, chaves de bandeja PT/EN); UI validada via CDP headless em perfil isolado (botão visível com links, modal abre, 2 links com `target=_blank`, layout conferido nas screenshots).


## 27. Rename para "Price Filter Loot" (sem "Assistant"), enfase manual, Bitcoin e screenshots EN/PT

- **Nome/repo:** projeto passa a se chamar **ScorpioN Price Filter Loot** (sem "Loot Assistant"): README H1 `# ScorpioN Price Filter Loot — PoE 2`, header do painel `Price Filter Loot` + `ScorpioN · 100% manual`, titulos dos guias sem "(PoE 2 Loot Assistant)", docstrings/CLI sem "Loot Assistant"/"Autonomous". Executavel renomeado para `ScorpioNPriceFilterLoot.exe` (`scripts/build_exe.py`, `release.yml`, docs, guias, `CONTRIBUTING`); repo GitHub renomeado para `poe2-scorpion-price-filter-loot` (remote/Issue config atualizados). `pyproject` name `poe2-scorpion-price-filter-loot`; user_agent `PoE2-Scorpion-PriceFilterLoot/0.6`.
- **100% manual no topo do README/guias:** callout "100% manual and player-driven — nothing is automated / 100% manual e conduzido por você — nada é automatizado" + tabela **You do manually / The app does (only after your Ctrl+Alt+C)** cobrindo organizacao da stash, `Ctrl+Alt+C`, leitura de mods/filtros/preco no app, listagem manual no Trade e venda por gold do que for "Junk"; texto "not a bot and not an AI assistant". Guias ganharam o mesmo callout curto no topo; strings i18n `assistente/assistant` trocadas por `app`/`this app`/`La app`.
- **Bitcoin:** `SupportSection.bitcoin` em `config.py`/`config.yaml`; `AppState.bitcoin_address()` aceita endereco legacy/bech32/taproot (com prefixo `bitcoin:` opcional) ou Lightning address (`usuario@dominio`), rejeita o resto; exposto em `/api/state` como `support_bitcoin`. Modal de apoio ganhou caixa `#supportBtc` com endereco mono + botao **Copiar** (`navigator.clipboard` com fallback `execCommand`), feedback "Copiado!" (i18n PT/EN/ES). Bandeja: item de apoio aparece tambem se so houver Bitcoin (abre o painel). Recomendacao registrada: usar endereco dedicado (transacoes publicas) e Lightning para valores baixos.
- **Screenshots:** `docs/images/panel-en.png` (README EN) e `docs/images/panel-pt.png` (README PT-BR), geradas em 1936x1700 com UI EN/PT, header novo "Price Filter Loot", botao Support/Apoie e rodape com link de apoio (config temp com links de exemplo so para o print; urls nao aparecem na imagem). `docs/images/panel.png` removido.
- **Versao:** bump para **0.6.1** (`__init__.py`, `pyproject.toml`, badges, CHANGELOG `[0.6.1]`); rodape da UI segue `v0.6` (linha de marca). Testes: 142 passando (suporte a Bitcoin coberto em `test_support_links_are_sanitized_and_exposed_in_state`).
- **Pendencias:** preencher URLs reais de Buy Me a Coffee/Patreon/Bitcoin (placeholders `SEU_USUARIO`/`SEU_ENDERECO_BTC` em READMEs/guias e `config.yaml`), recompilar `.exe` com novo nome (`ScorpioNPriceFilterLoot.exe`) e gerar Release `v0.6.1` (tag), trocar `v0.6.0` antigo; historico do git ainda contem arquivos legados das fases iniciais.


## 28. Lightning LNURL real do usuario (Wallet of Satoshi)

- Usuario forneceu a carteira Lightning (Wallet of Satoshi): Lightning address `centralsense19@walletofsatoshi.com` (usada no `config.yaml` e docs por ser curta/legivel) e o LNURL `lnurl1dp68gurn8ghj7ampd3kx2ar0veekzar0wd5xjtnrdakj7tnhv4kxctttdehhwm30d3h82unvwqhkxetww3exzmrnv4h8xef38yuevf2u` da mesma carteira (decodifica para `https://walletofsatoshi.com/.well-known/lnurlp/centralsense19`). O app aceita os dois.
- `AppState.bitcoin_address()` aceita endereco BTC legacy/bech32/taproot, Lightning address (`usuario@dominio`) e `lnurl1...` (bech32 charset, 20-1023 chars, normalizado em minusculas); prefixos `bitcoin:`/`lightning:` sao removidos. `config.yaml` usa a Lightning address real em `support.bitcoin`; READMEs/guias tambem mostram a Lightning address (e citam o LNURL aceito).
- UI: label do bloco muda dinamicamente para **Lightning (off-chain)** quando o valor e LNURL (`lnurl1...`) ou Lightning address (`usuario@dominio`) (`#supportBtcLabel`, i18n `supportLightningLabel`); enderecos BTC on-chain usam "Bitcoin (BTC) / Lightning". Botao **Copiar** usa `navigator.clipboard` (fallback `execCommand`).
- **Build local 0.6.1 atualizado** com a Lightning address embutida no `config.yaml` (exe 86,7 MB, SHA-256 `e67f67a46d48af196ef3f581f91a0592ba2cd5e4c79f81b634a9ebe1c568c940`; smoke: version 0.6.1, support vazio, btc `centralsense19@walletofsatoshi.com`, header/modal ok, 0 erros no log). **Ainda pendentes:** links reais de Buy Me a Coffee e Patreon (placeholders `SEU_USUARIO` em READMEs/guias; `config.yaml` vazio), tag/Release `v0.6.1` e limpeza do historico antigo antes de abrir o repo. Testes: 142 passando.


## 29. Buy Me a Coffee descartado (telefone publico) e suporte a Pix

- Usuario desistiu do Buy Me a Coffee porque o cadastro exigia deixar o celular publico como atendimento ao cliente. Campo `support.buy_me_a_coffee` mantido no modelo apenas por compatibilidade (vazio no `config.yaml`; nao anunciado em README/guias).
- **Pix adicionado:** `SupportSection.pix_key` em `config.py`/`config.yaml` (vazio ate o usuario mandar a chave; recomendacao: chave aleatoria/EVP para nao expor CPF/telefone). `AppState.pix_key()` valida EVP (UUID), e-mail, CPF (11 digitos), CNPJ (14) ou telefone (10-13 digitos), com ou sem pontuacao; exposto em `/api/state` como `support_pix`. Bandeja considera Pix/Bitcoin/links para exibir o item de apoio.
- **UI:** modal de apoio ganhou caixa `#supportPix` (label "Pix (Brasil)" / "Pix (Brazil)" via `supportPixLabel`, chave mono `#supportPixKey`, botao **Copiar** `#btnCopyPix`); logica de copia generalizada em `copySupportValue(value, btn)` com timers por botao; i18n PT/EN/ES.
- **Docs:** READMEs/guias trocaram o bullet do Buy Me a Coffee por Pix (`SUA_CHAVE_PIX` placeholder) + Patreon (`SEU_USUARIO` placeholder) + Lightning real; modal mostra as opcoes configuradas.
- **Testes:** 142 passando (teste de suporte cobre Pix valido/invalido para EVP, e-mail, CPF, CNPJ, telefone). **Pendente:** chave Pix real, link do Patreon (se for usar), rebuild do exe 0.6.1 com Pix e tag/Release `v0.6.1`.


## 30. Chave Pix aleatoria real configurada

- Usuario forneceu chave Pix aleatoria (EVP): `434d8a88-9bf0-4222-8ccd-a48f7c627d3d`. Inserida em `config.yaml` (`support.pix_key`), READMEs (EN/PT) e guias (PT/EN), substituindo o placeholder `SUA_CHAVE_PIX`.
- Suporte agora configurado com **Pix (aleatoria/EVP)** + **Lightning** (`centralsense19@walletofsatoshi.com`); `support.patreon` segue vazio e os READMEs/guias mantem placeholder `https://www.patreon.com/SEU_USUARIO` ate o usuario decidir se vai usar Patreon.
- Build 0.6.1 deve ser refeito para embutir a chave Pix; smoke deve mostrar `support_pix = 434d8a88-9bf0-4222-8ccd-a48f7c627d3d`, `support_bitcoin = centralsense19@walletofsatoshi.com` e `support = []`. Release `v0.6.1` ainda pendente de decisao sobre Patreon.


## 31. Opcao PayPal (para quem e de fora)

- Usuario pediu uma alternativa para quem nao usa cripto/Bitcoin: adicionada opcao **PayPal**.
- `SupportSection.paypal` em `config.py` (URL http/https, ex.: `https://paypal.me/usuario` ou `https://www.paypal.com/donate/?hosted_button_id=...`); `AppState.support_links()` devolve `{id:"paypal", url}`; exposto em `/api/state` -> `support`.
- UI: botao **PayPal** azul no modal de apoio (classe `.support-link.paypal`), i18n `supportPaypal` ('PayPal' nos 3 idiomas); renderizacao de links generalizada (coffee/paypal/patreon).
- Docs: READMEs/guias ganharam bullet PayPal com placeholder `https://paypal.me/SEU_USUARIO` (aguardando link real do usuario). `config.yaml` tem `support.paypal: ""`. Testes cobrem o link PayPal sanitizado. **Pendente:** link real do PayPal (e decisao sobre Patreon), rebuild final e tag/Release `v0.6.1`.


## 32. PayPal Donate real configurado e finalizacao do suporte

- Usuario criou o botao PayPal Doar e enviou o link real: `https://www.paypal.com/donate/?hosted_button_id=N4QCXY2HMHM64`. Inserido em `config.yaml` (`support.paypal`), READMEs (EN/PT) e guias (PT/EN), no lugar do placeholder `SEU_USUARIO`.
- Placeholder de Patreon removido dos READMEs/guias (campo `support.patreon` segue opcional e vazio no config). Textos passam a tratar PayPal como "cafezinho": README headings "Support the project — buy the project a coffee" / "Apoie o projeto — pague um cafezinho"; `supportThanks` PT/EN/ES com "pagar um cafezinho / buying the project a coffee / invitar a un café"; bullets "PayPal (cafezinho para quem é de fora...)".
- Suporte configurado no app: **Pix (aleatória) + Lightning + PayPal**. `/api/state` deve expor `support = [{id:"paypal", url:...}]`, `support_pix` e `support_bitcoin`. Build final 0.6.1 (SHA-256 `ff56910ce36250f921d9ecf69b828799089d41be847a3115a773cdfd3f8fcbf5`) e smoke ok (version 0.6.1; support `[paypal]`; pix `434d8a88...`; btc `centralsense19@walletofsatoshi.com`; header/modal ok; 0 erros no log). Proximo: commit/push, tag `v0.6.1` + Release e remover Release antigo `v0.6.0`.


## 33. Historico limpo, releases organizados e proximo passo (1080p no Monitor2)

- **Historico do Git limpo:** a historia antiga (46 commits com arquivos legados/prototipos de automacao, docs internos e mensagens antigas) foi removida do remoto e substituida por um unico commit raiz `621fef7` ("ScorpioN Price Filter Loot v0.6.1 — initial public release"), com backup local em `%TEMP%\opencode\poe2-history-backup-before-clean.bundle` (fora do repo). Remote `origin/main` tem apenas `621fef7`; tag `v0.6.1` recriada nesse commit; tag/release antigos `v0.6.0` e `v0.6.1` (commit 9d92b78) foram apagados no GitHub.
- **Release `v0.6.1` recriada pelo workflow** (`Release #3`, assets `ScorpioNPriceFilterLoot.exe` 86.6 MB e `.sha256` em `releases/tag/v0.6.1`) e com **notas ricas editadas** via web: resumo 100% manual, download/execucao, SmartScreen, requisitos, destaques, opcoes de apoio (Pix/Lightning/PayPal) e conformidade/GGG.
- **Repo segue privado** ate a validacao em 1920x1080 no Monitor2; depois disso, atualizar calibracao embutida (se necessario novo build/release), tornar publico e divulgar. `AGENTS.md` ganhou nota no topo explicando que ele e diario interno e que os prototipos antigos foram removidos.


## 34. Validacao 1920x1080 no Monitor2 (grade exata embutida) e v0.6.2

- Usuario colocou o jogo em **Windowed Fullscreen 1920x1080 no Monitor2** (cliente em `(-1920, 0)` tamanho 1920x1080, aspect 1.7778) com stash padrao aberta.
- Captura unica da area cliente (`ImageGrab`, sem input no jogo): `%TEMP%\poe2_1080p_capture.png` (1920x1080). `detect_grid` no frame inteiro falhou (muita UI), entao a grade foi medida por perfis de bordas (Sobel) na regiao da stash: linhas verticais em x = 14..646 (centros ~16.5 + k*52.5), horizontais em y = 160..790 (centros ~160.5 + k*52.5). Overlay com grade `(16.5, 160.5, 52.5, 52.5)` alinhou perfeitamente as celulas. Confirmado que a proporcao 0,75 da referencia 1440p e exata.
- `BUILTIN_CALIBRATIONS` agora tem `(1920, 1080): (16.5, 160.5, 52.5, 52.5)` (status `exact`, sem banner); 3840x2160 segue `scaled` (x1.5) e 16:10/ultrawide `missing`.
- Testes atualizados (1080p exact; 1600x900 cobre `scaled`; cursor 1080p exato) — 142 testes. Versao bumpada para **0.6.2** (`__init__.py`, `pyproject.toml`, badges, guias, CHANGELOG); READMEs/guias com tabela de resolucao atualizada (1440p e 1080p exatos; outras 16:9 estimadas).
- Proximo: rebuild + smoke, commit/push, tag `v0.6.2` + Release (apagar v0.6.1 antigo), e tornar o repositorio **publico** (historico ja limpo, sem dados pessoais).


## 35. Estimativa por altura para 16:10/ultrawide (v0.6.3) e tester com ultrawide

- Usuario confirmou que o comparativo jogo x app em 1080p ficou 100% correto. Perguntou sobre estender a logica para 16:10/ultrawide; tem um amigo com monitor ultrawide disposto a testar.
- **Mudanca de regra:** `calibration_for` agora, para resolucoes fora das embutidas, usa `scale = client_height / 1440` (UI escala com a altura; stash ancorada topo/esquerda) em vez de exigir aspecto 16:9. Aceita se a grade escalada couber na largura/altura do cliente (`gx*scale + 12*cw*scale <= width+1` e `gy*scale + 12*ch*scale <= height+1`), status `scaled` com banner; senao `missing` (ex.: retrato 1080x1920). Em 16:9 equivale a largura/2560 (ja validado); 3440x1440 → escala 1.0 = grade de referencia; 2560x1600 → escala 1,111; 1920x1200 → 0,833. **Ainda nao validado presencialmente em 16:10/ultrawide** — hipotese a confirmar com o amigo tester (pedir print da stash aberta na resolucao nativa para medir com perfis de bordas, como no 1080p, e entao embutir como exato).
- Testes atualizados (3440x1440 e 2560x1600 scaled; retrato missing; cursor ultrawide); 142 testes. Bump **0.6.3** (`__init__.py`, `pyproject.toml`, badges/guias/CHANGELOG); READMEs/guias atualizados (tabela de resolucao: 1440p/1080p exatos; outras 16:9, 16:10 e 21:9 estimativa por altura; estreitas/retrato sem mapa). Release v0.6.3 gerada via tag (Release workflow), repo publico; v0.6.2 mantido como release anterior.


## 36. Como usar atualizado, popup bloqueante para cliente nao-EN e som de alerta (v0.6.4)

- **Como usar (welcome/help):** `howto1..5` (HTML + i18n PT/EN/ES) atualizados; passo 2 agora exige explicitamente **janela sem bordas (Borderless/Windowed Fullscreen)**, **cliente em ingles (English)** e **aba de stash padrao 12x12**; READMEs tambem atualizados no "How to use"/"Como usar".
- **Popup bloqueante:** `notice` (ex.: `noticeClientEnglish` ao copiar item em PT-BR/ES/DE/FR) nao usa mais toast; `renderNotice` abre `#noticeModal` (role `alertdialog`, z-index 85, borda amarela) com `#noticeTitle` ("⚠️ Atenção") e `#noticeText`, e so fecha no botao **Entendi** (`#btnNoticeOk`); clique no overlay e Esc nao fecham (`noticeModal` tratado no handler de overlay e no Esc). Texto do aviso atualizado para deixar claro que o item NAO foi capturado.
- **Som de alerta:** novo som `alert` em `sounds.py` (12º som; duas notas E5→A5 + brilho, 0,64 s, inspirado no alerta do Windows; `DEFAULT_ALERT_KIND`). Novas configuracoes `sound_alert` (bool, padrao True) e `sound_alert_kind` (padrao `alert`) em `default_settings`, leitura/merge e `update_settings`; `AppState.play_alert_sound()`/`_play_alert_sound_safe()` tocado em `capture_text` quando detecta idioma localizado. UI: card **Avisos do app** em Configuracoes (`#setSoundAlert`, `#setSoundAlertKind`, `#btnTestAlert`), grupo `soundAppGroup`, `soundAlertLabel/Hint`; opcao "Alerta do Sistema" em todos os seletores (`SOUND_KINDS`/`sound_alert` i18n); CSS `.sound-ico-alert`.
- **Docs:** guias PT/EN atualizados (12 sons, item `alert` na tabela, grupo "Avisos do app", 7.2 agora popup bloqueante + som, troubleshooting/idiomas), READMEs (12 sons, limitacao cliente EN com popup/som), CHANGELOG `[0.6.4]`. Testes: 142 passando (novo trecho em `test_localized_item_text...` verifica `play_sound("alert", ...)`, toggle `sound_alert` e troca de som). Bump 0.6.4.
