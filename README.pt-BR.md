<p align="center">
  <img src="docs/images/readme-hero.png" alt="ScorpioN Price Filter Loot — precificador de loot 100% manual para Path of Exile 2" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/vers%C3%A3o-0.8.10-blue" alt="Versão 0.8.10">
  <img src="https://img.shields.io/badge/licen%C3%A7a-MIT-green" alt="Licença MIT">
  <img src="https://img.shields.io/badge/100%25%20manual%20%26%20passivo-9146ff" alt="100% manual e passivo">
  <img src="https://img.shields.io/badge/plataforma-Windows%2010%2F11-0078D6" alt="Windows 10/11">
  <img src="https://img.shields.io/badge/interface-PT%20%7C%20EN%20%7C%20ES-00a6d6" alt="Interface PT EN ES">
</p>

<p align="center">
  <a href="../../releases"><b>Download</b></a> · <a href="docs/GUIA_DO_USUARIO.md"><b>Guia do usuário</b></a> · <a href="docs/USER_GUIDE.md"><b>User guide (EN)</b></a> · <a href="CHANGELOG.md"><b>Changelog</b></a> · <a href="CONTRIBUTING.md"><b>Contribuindo</b></a>
</p>

> **100% manual e conduzido por você — nada é automatizado.** Você organiza a stash, passa o mouse e aperta `Ctrl+Alt+C` você mesmo, lê os modificadores/filtros do item e o preço sugerido no app, decide o que vender, anuncia manualmente no site oficial do Trade e vende por gold o que considerar **Junk** — tudo à mão no jogo. O app nunca joga por você.

| Você faz manualmente (no jogo / no site oficial do Trade) | O app faz (somente depois do seu `Ctrl+Alt+C`) |
|---|---|
| Despeja e organiza o loot numa **aba de stash padrão 12×12** | Lê o clipboard **uma vez** e tira **um** screenshot da janela do jogo para achar a pegada destacada |
| Passa o mouse no item e aperta **`Ctrl+Alt+C`** você mesmo (uma vez por item) | Lê o texto copiado do item e seus modificadores/filtros; consulta as APIs públicas do Trade2 / PoE2Scout |
| Lê no app os modificadores/filtros do item, o preço sugerido, a faixa p25–p75 e a confiança | Mostra o preço sugerido em Exalted / Chaos / Divine, faixa p25–p75, confiança e classificação |
| Decide o que anunciar e **anuncia manualmente** no site oficial do Trade | Desenha o mapa 12×12 com a arte oficial e mantém os rankings Top 3 da sessão e da liga |
| Vende por gold / vende no Trade / guarda ou troca o que você classificou como **Junk** — manualmente no jogo | Gera o relatório `.md` e toca os alertas sonoros opcionais |

**Nunca automatizado:** sem teclado ou mouse sintéticos, sem cliques, sem mover o cursor, sem hover automático ou varredura por timer, sem listagem ou negociação automática, sem leitura de memória ou arquivos do jogo. Isto **não é um bot nem um assistente de IA** — é uma ferramenta passiva de referência de preços, controlada inteiramente por você.

**English:** see [README.md](README.md).

![Screenshot do painel (interface em PT-BR)](docs/images/panel-pt.png)

> **Sem vínculo com a Grinding Gear Games.** Path of Exile 2 e todos os assets do jogo pertencem à GGG. Use por sua conta e risco; verifique os Termos de Uso da GGG na sua região.

---

## A ideia

Depois de uma run em Path of Exile 2 sua stash está cheia de loot e precificar item por item no site do Trade é lento. O **Dump & Sleep** inverte isso: despeje o loot na sua **aba de stash padrão 12×12**, passe o mouse em cada item e aperte **`Ctrl+Alt+C`** (o atalho de cópia do próprio jogo). O app lê o texto copiado uma vez, precifica no Trade oficial em **Exalted / Chaos / Divine**, classifica em 🔴 lixo / 🟡 valor médio / 🟢 alto valor, desenha o item no **mapa 12×12** com a arte oficial e abre direto a busca no Trade. No final você tem um **relatório `.md`** e os rankings Top 3 (sessão atual + histórico da liga).

**Por que os jogadores usam**

- **Economia de tempo:** sem ficar digitando mods no site do Trade item por item — preço sugerido, faixa e confiança em ~1–3 s por item.
- **Triagem visual rápida:** o mapa da stash com cores por faixa mostra num relance onde estão as drops valiosas.
- **Decisão mais segura na venda:** faixa p25–p75, radar de confiança, limpeza anti-price-fixer e link com um clique para a busca oficial no Trade antes de anunciar.
- **Alertas que combinam com o fluxo:** sons distintos para alto valor, valor médio, mudanças de ranking e “análises concluídas”.
- **Histórico e compartilhamento:** Top 3 histórico da liga, Top 3 da sessão e relatório Markdown por sessão.
- **Local, privado e aberto:** sem conta, sem login, sem telemetria, código sob licença MIT.

> **📖 Guia completo do usuário:** **[docs/GUIA_DO_USUARIO.md](docs/GUIA_DO_USUARIO.md)** — passo a passo, tour pelo painel, metodologia de preço, configurações, resolução/calibração, sons, fontes de dados, solução de problemas/FAQ e detalhes de conformidade.

## Conformidade, legalidade e Termos de Uso da GGG

Esta é uma ferramenta **passiva, manual e somente leitura**, feita por fãs. **Não é afiliada, patrocinada nem endossada pela Grinding Gear Games (GGG)**, e Path of Exile 2 e todos os seus assets pertencem à GGG. Você usa por sua conta e risco.

**O que o app faz**

- Observa o número de sequência do clipboard do Windows; quando **você aperta `Ctrl+Alt+C` manualmente** no jogo, lê o texto do item copiado **uma vez**.
- Lê a posição do cursor e o retângulo da janela do jogo e tira **um único screenshot da janela** naquele momento, só para achar o destaque verde da pegada do item e recortar a arte.
- Consulta as APIs públicas do **Trade2** (`pathofexile.com/api/trade2`) e do **PoE2Scout** com rate limit, cache e `User-Agent` identificado.
- Guarda tudo localmente (`data\poe2loot.db`, `logs\app.log`) e serve o painel só em `127.0.0.1:8765`, com validação de Host/Origin.

**O que o app nunca faz**

- **Nunca** envia teclado ou mouse ao jogo, não clica, não move o cursor, não faz hover automático nem varredura por timer, não tira screenshots contínuos.
- **Nunca** lista, compra, vende ou troca itens — listagem e negociação são 100% manuais.
- **Nunca** lê memória do jogo, arquivos do jogo, logs do cliente ou pacotes de rede, não injeta código, não instala macros.
- **Nunca** envia telemetria nem dados para servidores nossos — não existe conta nem backend.

**Por que se enquadra nas diretrizes de ferramentas passivas**

Os Termos de Uso da GGG (cláusula de software de terceiros/automação, conhecida como 7c) proíbem “software automatizado” e bots que automatizam ações no jogo. Orientações públicas da GGG sobre ferramentas de terceiros distinguem **auxiliares passivos de leitura, acionados manualmente pelo usuário** (overlays, price checkers) de **macros/automação que agem sozinhos** (por timer, loop ou input sintético), que são proibidos. Este app foi desenhado desde o início para ficar do lado passivo: toda leitura de clipboard e screenshot é disparada pela **sua tecla manual** — uma leitura de clipboard e um screenshot por aperto — e o código de input sintético dos protótipos iniciais de automação foi removido do repositório público.

**Ressalvas honestas**

- A GGG não endossa nem aprova oficialmente ferramentas de terceiros, e os Termos de Uso podem mudar a qualquer momento — não existe risco zero.
- **Nunca** combine o app com macros, scripts de auto-hotkey ou qualquer automação que aperte `Ctrl+Alt+C`, mova o mouse ou faça varredura por você; isso quebra o modelo manual/passivo e pode violar os Termos de Uso.
- Isto não é aconselhamento jurídico nem garantia de conformidade; confira você mesmo os Termos de Uso vigentes da GGG. Se a GGG mudar as regras ou pedir que ferramentas assim sejam descontinuadas, respeite e pare de usar.
- Se você não se sentir confortável com isso, não use.

## Download e instalação (Windows 10/11 x64)

1. Baixe `ScorpioNPriceFilterLoot.exe` na página de [Releases](../../releases) (e confira o SHA-256 publicado nas notas, se quiser).
2. Coloque em qualquer pasta e dê dois cliques. Ele cria o ícone na bandeja do Windows e abre a janela nativa do painel (WebView2). Os dados ficam ao lado do executável (`data\poe2loot.db`, `logs\app.log`).
3. **SmartScreen / antivírus:** o executável ainda não tem assinatura de código, então o Windows pode mostrar "O Windows protegeu seu PC" → **Mais informações → Executar assim mesmo**. É um build PyInstaller single-file que lê o clipboard e tira screenshots sob demanda; alguns antivírus sinalizam esse tipo de build por heurística. O código é totalmente público aqui — compile você mesmo se preferir.
4. **Requisitos:** Windows 10/11 x64, Microsoft Edge WebView2 Runtime (já vem no Windows 11; no Windows 10 o app cai para o navegador padrão se faltar WebView2 — ou use `--browser`), Path of Exile 2 em modo **borderless/windowed** e o **cliente do jogo em inglês** (o parser lê apenas EN; veja Limitações).

## Como usar

1. No jogo, use o modo **janela sem bordas** (Borderless/Windowed Fullscreen) com o **cliente em inglês (English)** e abra a **aba de stash padrão 12×12** (não use Quad / Premium 4× / abas especiais).
2. Passe o mouse sobre o item e pressione **`Ctrl+Alt+C`** (cópia manual). Em ~1–3 s o item aparece no painel com a arte oficial, o preço sugerido e a faixa.
3. Continue despejando o loot e copiando os itens; itens de valor médio/alto tocam os sons configurados (e um toque curto quando o último pendente termina).
4. Precisa de outra stash na mesma sessão? Clique em **+** (`Stash 2`, `Stash 3`…) — o botão `+` fica na mesma posição enquanto as abas rolam. Use **Limpar stash** para reaproveitar a atual ou **Nova sessão** (também na barra das stashes) para começar outra leva.
5. Ao final da run, veja o painel e/ou baixe o **relatório `.md`** (`Baixar relatório .md`). **Nova sessão** limpa o mapa/itens da sessão e começa outra; o ranking histórico da liga é mantido.
6. **Mantenha o app atualizado:** ele verifica as releases no GitHub em segundo plano, mostra um alerta de nova versão com **Atualizar agora**, ou você clica em **Buscar atualização** no topo. Na primeira abertura de cada nova versão aparece um popup **Novidades (What's new)** com o resumo das mudanças.

## Recursos

- **Stashes por sessão:** a sessão nasce com a Stash 1 (mapa 12×12); `+` adiciona Stash 2, 3… com as abas rolando dentro de uma faixa fixa (os botões de ação não se deslocam); **Limpar stash** esvazia só a stash ativa; **Nova sessão** (na barra das stashes e em Itens capturados) volta à Stash 1 mantendo o ranking da liga.
- **Mapa + rankings + itens:** mapa 12×12 com artes oficiais limpas, pódios **Top 3 da Liga** (histórico) e **Top 3 da Sessão**, tabela compacta com ícone de faixa, preço sugerido (Ex / Chaos / Div), radar de confiança e link direto para o Trade.
- **Confiança:** baixa = menos de 5 anúncios válidos após a limpeza anti-price-fixer ou preços muito dispersos (faixa p25–p75 maior que a mediana); alta = 10+ anúncios válidos com faixa p25–p75 ≤ 50% da mediana; média nos demais casos. Commodities com taxa de referência do PoE2Scout são sempre alta.
- **Câmbio:** chips de Divine / Chaos / Exalted com ícones oficiais; atualizado **ao abrir o app** e automaticamente a cada **15 minutos** (`↻ Atualizar` também funciona).
- **Temas:** Scorpion (roxo + azul neon, padrão), Ember, Marfim e Obsidiana — pré-visualização ao vivo nas Configurações, persistido localmente.
- **Idiomas (só interface):** Português (Brasil), English, Español. Nomes/bases/raridades dos itens ficam em inglês.
- **15 sons configuráveis:** 9 amostras reais do pacote "Lootfilter Pingy" do NeverSink's Filter for PoE 2 (MIT; WAVs decodificados sem alteração dos MP3s originais; licença e créditos em [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)) — padrões: alto valor = **Tesouro**, valor médio = **Ouro**, análises concluídas = **Varredura**, avisos do app = **Alarme**, 2º/3º lugar = **Elite**, Top 1 = **Lendário**; **Bússola**, **Sorte** e **Sussurro** são opcionais — mais 6 clássicos de síntese como opções (Brilho, Cristal, Três Notas, Sino, Pódio, Campeão). Volume de 1 em 1%; botão Testar para cada som.
- **Seletor de liga:** liga atual, Standard, Hardcore, HC liga (lista do Trade oficial); ao trocar, recarrega câmbio e ranking histórico daquela liga.
- **Relatório `.md`:** resumo da sessão no idioma da interface, salvo como `relatorio-poe2-AAAAMMDD-HHMM.md` pelo diálogo nativo de salvar.
- **Catálogo de arte embutido:** `item_catalog.json.gz` (dump do ExileData: base/unique → caminho DDS da arte, tamanho exato na stash, classe e variantes como Tournament Mail por implícito). Ícones vêm do espelho `art.pobredux.com` com fallback no `cdn.poe2db.tw` e são cacheados localmente.
- **Atualização automática + What's new:** consulta a última release pública no GitHub pela página pública de releases (`/api/state` -> `update`; sem o limite de consultas da API do GitHub), baixa o `.exe` oficial, confere o SHA-256, troca o executável após fechar e reinicia sozinho. Botão **Buscar atualização** e alerta de nova versão agrupados no canto superior esquerdo do cabeçalho, barra de progresso no modal e aviso na bandeja. Na primeira abertura de cada versão aparece um modal **Novidades** localizado (antes do popup de boas-vindas quando os dois se aplicam).
- **Só local:** painel HTTP em `127.0.0.1` com validação de Host/Origin; sem conta, sem telemetria.

## Configurações

Abra **Configurações** no canto superior direito. Tudo fica salvo localmente em `data\poe2loot.db` (`settings_json`):

| Campo | O que faz |
|---|---|
| Idioma da interface | PT-BR / EN / ES (painel, bandeja, relatório `.md`) |
| Tema | Scorpion / Ember / Marfim / Obsidiana |
| Liga | Preços, câmbio, sessão e pódio histórico da liga |
| Sons de itens | Alto valor, Valor médio, Análises concluídas (liga/desliga, som, Testar) |
| Sons do ranking | Novo 2º/3º lugar, Novo Top 1 (liga/desliga, som, Testar) |
| Volume | 0–100% (de 1 em 1%) para todos os sons |

Outros ajustes ficam em `config.yaml` (embutido; um `config.yaml` ao lado do `.exe` tem prioridade): limiares (`junk_below_exalted: 10`, `high_from_divine: 1`), estratégia de preço, orçamento de buscas, timezone e `user_agent` das APIs. Se publicar/derivar, coloque sua URL ou contato no `user_agent`.

## Resolução de tela e calibração

A posição no mapa depende do layout da grade da stash:

| Resolução do cliente | Comportamento |
|---|---|
| **2560×1440** | Grade embutida medida ao vivo (origem `(22, 214)`, células 70×70 px). Exata. |
| **3440×1440** (ultrawide 21:9) | Grade embutida medida ao vivo a partir de print fullscreen de teste (origem `(21, 167)`, células 70,12×70,12 px — a grade da stash fica ~47 px mais alta que em 2560×1440). Exata. |
| **1920×1080** | Grade embutida **medida ao vivo em um monitor Full HD** (origem `(16.5, 160.5)`, células 52,5×52,5 px — exatamente 0,75× a referência 1440p). Exata. |
| **Outras resoluções** (16:9 como 3840×2160/1600×900, 16:10 como 2560×1600/1920×1200, 21:9 como 2560×1080) | Grade **estimada proporcionalmente pela altura do cliente** (`escala = altura / 1440`, ancorada no topo/esquerda como a referência): ex.: 3840×2160 → ×1,5; 2560×1080 → ×0,75; 2560×1600 → ×1,111. Um aviso no mapa indica que é estimada; preço e tabela funcionam normalmente. |
| **Janelas estreitas/retrato** onde a grade não cabe | Sem grade: os itens continuam sendo precificados, mas ficam **sem posição no mapa** (aviso no mapa). |

Você pode salvar uma grade exata para qualquer resolução — o app passa a usá-la para aquele tamanho de cliente (guardada em `data\poe2loot.db`, chave `calibration_json`):

```bash
curl -X POST http://127.0.0.1:8765/api/calibration ^
  -H "Content-Type: application/json" ^
  -d "{\"client_width\":1920,\"client_height\":1080,\"grid_x\":16.5,\"grid_y\":160.5,\"cell_w\":52.5,\"cell_h\":52.5}"
```

(`grid_x`/`grid_y` = pixel do canto superior esquerdo da grade 12×12 dentro da área cliente do jogo; `cell_w`/`cell_h` = tamanho da célula em pixels; a grade deve ser 12×12 e caber na área cliente. Para inspecionar a calibração atual: `GET http://127.0.0.1:8765/api/state` → bloco `calibration` com `status` = `exact | scaled | missing | unknown`, `detected` e `profiles`.)

Somente a **aba de stash padrão 12×12** é mapeada. Abas Quad / Premium 4× (24×24) e especiais (Currency, Gems…) continuam recebendo preço, mas sem posição no mapa.

## Fontes de dados

| Uso | Fonte |
|---|---|
| Preços e anúncios | **Trade2** oficial (`pathofexile.com/api/trade2`) com rate-limit persistente, cache e anti-price-fixer |
| Câmbio | **PoE2Scout** (`api.poe2scout.com`) |
| Catálogo local (arte + tamanho exato + classe) | **ExileData** (`data.exiledata.dev`), dump do GGPK, gerado por `scripts/build_item_catalog.py` → `src/poe2loot/data/item_catalog.json.gz` (~94 KB: 4.894 bases + 510 uniques + variantes de arte) |
| Arte dos itens | espelho `art.pobredux.com/poe2/<dds>.webp` (fallback `cdn.poe2db.tw/image/<dds>.webp|.png`), cacheada localmente em `item_icons` |

Nenhum dado sai da sua máquina além dessas requisições às APIs. Não há telemetria.

## Limitações conhecidas (v0.8.10 beta)

- **Cliente do jogo em inglês obrigatório:** o parser lê o texto EN do clipboard (`Rarity:`, `Item Class:`, modificadores). Se você copiar um item com o cliente em PT-BR / ES / DE / FR, o app **bloqueia com um popup de aviso que precisa ser confirmado** (e toca um som de alerta do sistema) pedindo para mudar o jogo para English — o item não é capturado e outros idiomas ainda não são interpretados.
- **Calibração da grade** é exata em 2560×1440, 1920×1080 e 3440×1440; outras resoluções (outras 16:9, 16:10, 21:9 como 2560×1080) usam estimativa proporcional pela altura com aviso no mapa, e um perfil manual pode ser salvo por resolução (veja acima).
- **Moedas de barter** (`waystone-N`) não são convertidas → item fica ⚪ sem preço.
- **Itens novos após um patch** podem faltar no catálogo embutido até rodar `scripts/build_item_catalog.py`; o app usa o poe2db e depois o recorte do jogo como fallback.
- O preço é uma sugestão estatística (preço para vender derivado de anúncios válidos, não de vendas concluídas) — confira sempre o link do Trade antes de vender.
- O executável não é assinado e a janela nativa exige WebView2 (fallback para navegador com `--browser`).
- Cópias duplicadas do mesmo item aparecem como linhas separadas (mesmo fingerprint reaproveita o preço em cache).

## Desenvolvimento

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -o addopts="" -q
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\mypy.exe
.\.venv\Scripts\python.exe -m poe2loot.app --headless --no-browser --port 8799   # servidor de teste isolado e silencioso (sem clipboard/sons/pendentes)
.\.venv\Scripts\python.exe scripts\smoke_test.py --exe dist\ScorpioNPriceFilterLoot.exe  # smoke seguro do exe
```

### Gerar o executável (PyInstaller onefile, com metadados de versão)

```powershell
.\.venv\Scripts\python.exe scripts\build_exe.py
```

Gera `dist\ScorpioNPriceFilterLoot.exe` e imprime o SHA-256. Embute `web\static`, `storage\schema.sql`, `data\item_catalog.json.gz` e `config.yaml`, coleta `webview`/`pythonnet`/`clr_loader`/`pystray` e adiciona os metadados de versão do Windows a partir do `pyproject.toml`.

### Atualizar o catálogo de itens após um patch

```powershell
.\.venv\Scripts\python.exe scripts\build_item_catalog.py
```

### Estrutura do projeto

```text
config.yaml                      # liga, limiares, precificação, mercado, visão
pyproject.toml                   # deps (core + dev), config de ruff/mypy/pytest
src/poe2loot/
  app.py                         # app principal: observador passivo, worker de preço, API HTTP, bandeja, WebView2
  item_catalog.py                # catálogo local de arte/tamanho (ExileData)
  item_sizes.py                  # prior de tamanho (catálogo exato + fallback por classe/base)
  sounds.py                      # catálogo de sons: 9 WAVs NeverSink (MIT) + 6 clássicos de síntese
  updater.py                     # atualizacao automatica via GitHub Releases + loader do What's new
  i18n.py                        # textos de bandeja/relatório (PT/EN/ES)
  parser/ market/ pricing/       # parser EN, clientes Trade2/PoE2Scout, motor de preço
  ingest/                        # leitura de clipboard, sonda de janela, visão (tudo passivo)
  storage/                       # schema SQLite + repositórios
  web/static/                    # painel (index.html, app.js, i18n.js, styles.css, assets)
  data/item_catalog.json.gz      # catálogo embutido
  data/sounds/                   # pacote de sons NeverSink PoE 2 (ns_*.wav, MP3s originais, licença MIT)
  data/whats_new.json            # destaques localizados do What's new (pt-BR/en/es)
scripts/build_item_catalog.py    # regenera o catálogo a partir do ExileData
scripts/build_exe.py             # build PyInstaller com metadados de versão
tests/                           # suíte pytest
.github/workflows/               # CI (testes em push/PR) + release em tags
```

## Apoie o projeto — pague um cafezinho

O ScorpioN Price Filter Loot é gratuito, open source (MIT), sem anúncios e sem telemetria. Manter tudo funcionando depois de cada patch, testando resoluções/UI e evoluindo o app custa **tempo e tokens de IA** (e café, claro).

Se ele te poupa tempo no jogo, considere pagar um café:

- **Pix (Brasil):** `434d8a88-9bf0-4222-8ccd-a48f7c627d3d` (chave aleatória/EVP — não expõe CPF nem telefone)
- **PayPal (cafezinho para quem é de fora / cartão internacional ou saldo PayPal):** <https://www.paypal.com/donate/?hosted_button_id=N4QCXY2HMHM64>
- **Bitcoin Lightning (off-chain, taxas baixas):** `centralsense19@walletofsatoshi.com` (Lightning address — também exibido no app com botão de copiar em um clique; LNURL também é aceito)

Dentro do app, o botão **☕ Apoie** (canto superior direito) e o menu da bandeja abrem o modal de apoio com essas opções (Pix, Lightning e PayPal). Obrigado! ❤

## Contribuindo

Issues e PRs são bem-vindos — veja [CONTRIBUTING.md](CONTRIBUTING.md). Um relato de bug fica muito mais útil com: versão, versão do Windows, resolução do monitor, idioma do cliente do jogo, trecho do `logs\app.log` (apague dados pessoais) e o texto bruto copiado do item se o parse falhou. Nunca inclua nomes de conta ou dados privados.

## Licença

O código é distribuído sob a [Licença MIT](LICENSE). Os sons de notificação incluídos vêm do NeverSink's Filter for PoE 2 ("Lootfilter Pingy", MIT, Copyright (c) 2026 NeverSink) — veja [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Path of Exile 2, artes, nomes e demais assets do jogo são marcas/direitos autorais da Grinding Gear Games e não são cobertos por esta licença. Histórico de versões em [CHANGELOG.md](CHANGELOG.md).
