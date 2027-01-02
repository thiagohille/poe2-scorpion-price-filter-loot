# Guia do Usuário — ScorpioN Price Filter Loot (PoE 2)

> **English version:** [USER_GUIDE.md](USER_GUIDE.md) · **README:** [README.pt-BR.md](../README.pt-BR.md) · [README.md](../README.md)

Guia completo para instalar, usar, entender e resolver problemas do **ScorpioN Price Filter Loot**: uma ferramenta local e **100% manual/passiva** para precificar o loot da sua stash em **Path of Exile 2** (Exalted, Chaos e Divine), com mapa 12×12, rankings, tabela de itens e relatório `.md`.

> **100% manual e conduzido por você — nada é automatizado.** Você organiza a stash, passa o mouse e aperta `Ctrl+Alt+C` você mesmo, lê os modificadores/filtros e o preço sugerido no app, decide o que anunciar, lista manualmente no site oficial do Trade e vende por gold o que classificar como **Junk**. O app nunca envia inputs ao jogo e nunca joga por você.

> **Aviso importante:** este projeto **não é afiliado, patrocinado nem aprovado pela Grinding Gear Games (GGG)**. Path of Exile 2 e todos os seus assets pertencem à GGG. Leia com atenção a seção [Segurança, legalidade e Termos de Uso](#segurança-legalidade-e-termos-de-uso) antes de usar.

---

## Índice

1. [A ideia do projeto](#1-a-ideia-do-projeto)
2. [Para quem é e quais os benefícios](#2-para-quem-é-e-quais-os-benefícios)
3. [Segurança, legalidade e Termos de Uso](#3-segurança-legalidade-e-termos-de-uso)
4. [Requisitos](#4-requisitos)
5. [Download e instalação](#5-download-e-instalação)
6. [Início rápido (5 passos)](#6-início-rápido-5-passos)
7. [Fluxo de uso detalhado](#7-fluxo-de-uso-detalhado)
8. [Entendendo o painel](#8-entendendo-o-painel)
9. [Como o preço é calculado](#9-como-o-preço-é-calculado)
10. [Configurações](#10-configurações)
11. [Resolução de tela e calibração da grade](#11-resolução-de-tela-e-calibração-da-grade)
12. [Relatório `.md`](#12-relatório-md)
13. [Sons e alertas](#13-sons-e-alertas)
14. [Arte dos itens e catálogo](#14-arte-dos-itens-e-catálogo)
15. [Idiomas](#15-idiomas)
16. [Onde ficam seus dados (privacidade)](#16-onde-ficam-seus-dados-privacidade)
17. [Solução de problemas e perguntas frequentes](#17-solução-de-problemas-e-perguntas-frequentes)
18. [Limitações conhecidas](#18-limitações-conhecidas)
19. [Atalhos, linha de comando e uso avançado](#19-atalhos-linha-de-comando-e-uso-avançado)
20. [Como reportar um problema](#20-como-reportar-um-problema)
21. [Créditos, licença e marcas](#21-créditos-licença-e-marcas)
22. [Apoie o projeto](#22-apoie-o-projeto)

---

## 1. A ideia do projeto

Depois de uma run em Path of Exile 2, o jogador costuma encher várias abas de stash com loot e perde muito tempo decidindo o que vale a pena vender, guardar ou descartar — consultando preço item por item no Trade oficial.

O **ScorpioN Price Filter Loot** reduz esse trabalho a um gesto:

1. Você despeja o loot na sua **aba de stash padrão 12×12**.
2. Para cada item que quer avaliar, passa o mouse sobre ele no jogo e aperta **`Ctrl+Alt+C`** (a cópia do item do próprio jogo).
3. O app lê o clipboard **uma única vez**, identifica o item e a célula da stash, consulta o mercado público e mostra em ~1–3 s:
   - o **preço sugerido** em Exalted, Chaos e Divine;
   - a **faixa de preço** (p25–p75) e a **confiança** da estimativa;
   - a **classificação**: 🔴 lixo (< 10 Ex), 🟡 valor médio (10 Ex a < 1 Div) ou 🟢 alto valor (≥ 1 Div);
   - o item desenhado no **mapa 12×12** da stash, com a arte oficial;
   - um **link direto** para a busca no Trade oficial.
4. Ao final, você olha o painel, ouve os alertas dos itens valiosos, vê os rankings (sessão e histórico da liga) e baixa um **relatório `.md`** da sessão.

O nome “Dump & Sleep” resume a filosofia: você despeja o loot e deixa o app fazer o trabalho chato de triagem e referência de preço — **sem automatizar nada no jogo**. Toda ação no jogo (copiar o item, listar no Trade, vender, comprar) continua sendo 100% sua.

---

## 2. Para quem é e quais os benefícios

**Para quem é:**

- jogadores de Path of Exile 2 que enchem a stash de loot após as runs e querem saber rapidamente o que é lixo, o que tem valor médio e o que é jackpot;
- quem joga em ligas (challenge league), Standard ou Hardcore e quer referência de preço na liga correta;
- quem gosta de acompanhar o valor acumulado da sessão e o ranking dos melhores itens encontrados.

**Benefícios:**

- **Economia de tempo:** você não precisa abrir o site do Trade, digitar mods e comparar anúncios item por item; o app já sugere preço, faixa e confiança e abre a busca oficial com um clique.
- **Triagem visual imediata:** o mapa 12×12 com as artes oficiais e as cores por faixa mostram num relance onde estão os itens valiosos daquela stash.
- **Mais segurança na decisão:** faixa p25–p75, confiança, limpeza de anúncios suspeitos (anti-price-fixer) e link para conferir no Trade antes de vender.
- **Alertas:** sons diferentes para itens de alto valor, valor médio, ranking e fim das análises — você pode deixar o app rodando enquanto organiza a stash.
- **Histórico e relatório:** ranking Top 3 da sessão e Top 3 histórico da liga (persistente entre sessões) + relatório `.md` com resumo financeiro e tabela completa.
- **Visual e idiomas:** quatro temas (Scorpion, Ember, Marfim, Obsidiana), interface em Português, Inglês e Espanhol, 15 sons configuráveis (9 NeverSink + 6 clássicos).
- **Privacidade e controle:** roda 100% local, sem conta, sem login, sem telemetria, sem envio de dados pessoais; usa apenas APIs públicas com cache e rate-limit.
- **Passivo e transparente:** o código é aberto (MIT) e não envia nenhum input ao jogo.

---

## 3. Segurança, legalidade e Termos de Uso

Esta seção explica, de forma direta e honesta, **o que o app faz**, **o que ele não faz** e **quais são os limites de uso** perante os Termos de Uso da Grinding Gear Games (GGG).

### 3.1 O que o app faz

- Observa o **número de sequência do clipboard** do Windows a cada ~0,12 s. Quando você pressiona **`Ctrl+Alt+C` manualmente** no jogo, o clipboard muda e o app lê o texto copiado **uma única vez**.
- Lê a **posição do cursor** e o **retângulo da janela do jogo** (posição e tamanho da área cliente) para saber sobre qual célula da stash você está.
- Faz **um screenshot único da janela do jogo**, imediatamente após a sua tecla, apenas para localizar o destaque verde da pegada do item na grade 12×12 e recortar a arte do item.
- Consulta as APIs públicas do **Trade oficial** (`pathofexile.com/api/trade2`) e do **PoE2Scout** (`api.poe2scout.com`), além de baixar arte de itens do catálogo público, sempre com cache local e respeitando rate limits.
- Guarda os dados localmente em SQLite (`data\poe2loot.db`) e logs em `logs\app.log`, ao lado do executável.
- Sobe um servidor HTTP local em `127.0.0.1:8765` que serve apenas o painel para você (valida `Host` e `Origin`; não aceita conexões externas).

### 3.2 O que o app **não** faz (nunca)

- **Não envia teclado nem mouse ao jogo** — nenhum clique, nenhum movimento de cursor, nenhuma tecla sintética.
- **Não lista, compra, vende nem troca itens** — nada de automação de Trade ou de stash.
- **Não faz hover automático, varredura periódica ou screenshots contínuos** — a leitura de tela acontece somente uma vez, disparada pela sua tecla manual.
- **Não lê memória do jogo, arquivos do jogo, logs do cliente, pacotes de rede nem processos do jogo** (apenas consulta o nome do processo/janela para achar o retângulo da janela).
- **Não instala macros, não injeta código, não modifica o cliente do jogo**.
- **Não envia dados para servidores nossos** — não há telemetria, conta ou backend próprio.

### 3.3 Por que isso importa para os Termos de Uso da GGG

Os Termos de Uso da GGG (em especial a cláusula sobre software de terceiros/automação, conhecida como 7c) proíbem “automated software” ou bots que interajam com o cliente para automatizar ações do jogo. Documentações e orientações públicas da GGG sobre ferramentas de terceiros costumam distinguir:

- **ferramentas passivas de leitura** (overlays, price checkers) que apenas leem clipboard/tela **quando o usuário aciona manualmente** uma tecla — categoria na qual este app se enquadra;
- **macros e automação** que disparam ações sozinhos, por timer, em loop ou sem invocação manual — proibidos, e **não existem neste projeto**.

O app foi desenhado desde o início para ficar do lado **passivo/manual**:

| Regra de conformidade | Como o app cumpre |
|---|---|
| Leitura de clipboard somente por ação manual | O clipboard só é lido quando o número de sequência muda — ou seja, quando **você** aperta `Ctrl+Alt+C` no jogo |
| Leitura de tela pontual | **Um** screenshot da janela do jogo por tecla manual, só para achar o destaque verde e recortar a arte |
| Nenhum input ao jogo | Não há código de envio de mouse/teclado no app (o código legado de automação das fases iniciais foi removido do repositório público) |
| Nenhuma automação de listagem | Listar, vender, comprar e negociar são 100% manuais; o app só sugere preço e abre o link do Trade |
| Sem leitura de memória/arquivos do jogo | Só usa clipboard, posição do cursor, retângulo da janela e APIs públicas |

### 3.4 Riscos e responsabilidades (leia!)

- **A GGG não endossa nem “aprova” ferramentas de terceiros oficialmente.** Não existe risco zero: os Termos de Uso podem mudar a qualquer momento e a interpretação sobre ferramentas de terceiros é da GGG.
- **Você usa por sua conta e risco.** Se a GGG alterar as regras ou solicitar que ferramentas assim sejam descontinuadas, pare de usar e respeite a decisão.
- **Não use junto com macros/automação.** Qualquer script que aperte `Ctrl+Alt+C` sozinho, mova o mouse ou faça varredura automática descaracteriza o uso passivo e pode violar os Termos de Uso. A tecla deve ser pressionada **manualmente por você**, uma vez por item.
- **Não é aconselhamento jurídico.** Esta seção resume o entendimento do projeto; consulte os Termos de Uso vigentes no site oficial da GGG e, se necessário, orientação jurídica.
- **Sem vínculo com a GGG.** Este é um projeto de fã, sem afiliação, patrocínio ou aprovação da Grinding Gear Games. “Path of Exile 2” e todos os assets do jogo são marcas/direitos autorais da GGG.

### 3.5 Boas práticas ao usar

- Use somente a **aba de stash padrão 12×12** para o mapa (Quad/Premium 4× e abas especiais não são mapeadas).
- Mantenha o **cliente do jogo em inglês** (o parser lê o texto copiado em EN).
- Verifique o **link do Trade** antes de vender; o preço sugerido é uma referência estatística, não uma garantia de venda.
- Não compartilhe seu banco local (`data\poe2loot.db`) nem logs com dados pessoais em issues públicas.
- Ao divulgar o projeto, descreva-o sempre como **ferramenta passiva/manual de price check**, nunca como “bot” ou “automação”.

---

## 4. Requisitos

| Item | Requisito |
|---|---|
| Sistema | Windows 10 ou 11, 64 bits |
| Jogo | Path of Exile 2 em modo **borderless** ou janela (o app lê a área cliente da janela) |
| Janela nativa | Microsoft Edge **WebView2 Runtime** (já vem no Windows 11; no Windows 10 instale o runtime ou use `--browser` para abrir no navegador padrão) |
| Aba de stash | **Aba padrão 12×12** para o mapa/posição; Quad/Premium 4× (24×24) e abas especiais continuam precificando, mas sem posição no mapa |
| Idioma do cliente | **Inglês (EN)** para o parser de itens |
| Resolução | **2560×1440, 1920×1080 e 3440×1440** têm grade exata embutida; outras **16:9** (3840×2160…), **16:10** e **21:9** (2560×1080) usam escala proporcional; proporções diferentes precisam de calibração manual ou ficam sem posição no mapa |
| Internet | Necessária para preços (Trade2), câmbio (PoE2Scout) e arte dos itens (catálogo/CDN); o app funciona offline para visualizar o que já está em cache |

---

## 5. Download e instalação

### 5.1 Baixar

1. Acesse a página de **Releases** do repositório no GitHub.
2. Baixe `ScorpioNPriceFilterLoot.exe` e, se disponível, `ScorpioNPriceFilterLoot.exe.sha256`.
3. (Opcional, recomendado) Confira o SHA-256 no PowerShell:

```powershell
Get-FileHash .\ScorpioNPriceFilterLoot.exe -Algorithm SHA256
# compare o hash com o que aparece no arquivo .sha256 / nas notas da release
```

### 5.2 SmartScreen e antivírus

O executável ainda **não é assinado digitalmente**, então o Windows pode mostrar “O Windows protegeu seu PC” na primeira execução:

1. Clique em **Mais informações**.
2. Clique em **Executar assim mesmo**.

Alguns antivírus podem sinalizar o build por heurística, porque é um executável PyInstaller de arquivo único que lê o clipboard e faz capturas de tela sob demanda. Isso **não** significa que o app faz automação: o código é público (MIT) e você pode compilar você mesmo com `scripts/build_exe.py` se preferir. Se seu antivírus bloquear, adicione uma exclusão para a pasta do app ou compile do código-fonte.

### 5.3 Instalar / onde colocar

Não há instalador: o app é **portátil**.

- Coloque `ScorpioNPriceFilterLoot.exe` em uma pasta sua (ex.: `C:\Games\ScorpioNPriceFilterLoot\`). Evite `Program Files` (permissão de escrita) e OneDrive/Downloads sincronizados.
- Ao executar pela primeira vez, o app cria ao lado do `.exe`:
  - `data\poe2loot.db` — banco local (sessões, itens, rankings, configurações, câmbio, cache);
  - `logs\app.log` — log de execução;
  - `data\sounds\` — WAVs dos alertas gerados sob demanda;
  - `data\app.lock` — trava de instância única.
- O `config.yaml` embutido no `.exe` é usado por padrão. Se você criar um `config.yaml` **ao lado do `.exe`**, ele tem prioridade (útil para ajustar limiares, orçamento ou `user_agent`).
- Para **desinstalar**, basta fechar o app (menu da bandeja → Sair) e apagar a pasta. Para guardar o histórico, faça backup de `data\poe2loot.db`.

### 5.4 Primeira execução

- O app cria o **ícone na bandeja do Windows** (perto do relógio) e abre a **janela nativa** com o painel.
- Na primeira vez aparece o popup **Bem-vindo / Como usar** com os 5 passos; marque “Não mostrar novamente” se quiser.
- Na **primeira abertura de cada nova versão** aparece antes um popup **Novidades (What's new)** com o resumo da versão; ele só é exibido uma vez por versão (veja a seção 10.1).
- O status no topo deve mostrar **“Ouvindo o clipboard”**.
- O câmbio é buscado no PoE2Scout **na abertura** e atualizado automaticamente a cada 15 minutos.
- Para reabrir o painel depois de minimizar: clique no ícone da bandeja (ou dê dois cliques). O menu da bandeja tem **Abrir painel**, **Nova sessão** e **Sair**.
- **Atenção:** fechar a janela nativa (X) **encerra o app** (o ícone da bandeja some). Durante o jogo, **minimize** a janela em vez de fechá-la; para encerrar de vez, use **Sair** no menu da bandeja ou feche a janela.

---

## 6. Início rápido (5 passos)

1. Deixe o app aberto (minimizado) e o jogo em **borderless/janela** com o cliente em **inglês**.
2. No jogo, abra a **aba de stash padrão 12×12**.
3. Passe o mouse sobre um item e aperte **`Ctrl+Alt+C`** (cópia do item do jogo).
4. Em ~1–3 s o item aparece no painel com arte, preço sugerido, faixa e classificação; itens de valor médio/alto tocam o som configurado.
5. Ao terminar, veja o **mapa**, os **rankings**, os **cards de resultado** e baixe o **relatório `.md`**. Na barra das stashes, use **+** para adicionar outra stash na mesma sessão (o botão fica sempre no mesmo lugar), **Limpar stash** para reaproveitar a atual e **Nova sessão** para começar outra leva.

---

## 7. Fluxo de uso detalhado

### 7.1 Copiar itens (o gesto principal)

- Posicione o mouse **sobre o item** na stash (o jogo destaca a pegada em verde).
- Aperte **`Ctrl+Alt+C`** — no Path of Exile 2 isso copia o texto do item para o clipboard.
- O app detecta a mudança do clipboard, lê o texto **uma vez** e registra o item na **stash ativa** da sessão atual.
- O item entra como **⏳ Analisando** e é colocado na fila de precificação; em ~1–3 s vira 🔴/🟡/🟢/⚪.
- Se você copiar o **mesmo item de novo na mesma célula**, o registro é atualizado (não duplica). Se mover o item de célula e copiar de novo, a nova posição substitui registros antigos que se sobreponham na mesma stash.
- Se você copiar o mesmo item em **outra stash** (Stash 2, por exemplo), ele é registrado separadamente naquela stash.

> **Dica:** o app não precisa de hotkey global própria nem de foco especial; ele monitora o clipboard passivamente. Você pode estar com o jogo em foco — é justamente o esperado.

### 7.2 O que acontece se o cliente estiver em outro idioma

Se você copiar um item com o cliente em PT-BR/ES/DE/FR, o app não consegue interpretar o texto. Em vez de ignorar em silêncio, ele **bloqueia com um popup de aviso que só fecha ao clicar em Entendi** e toca um **som de alerta do sistema**:

> "Item copiado em pt-BR. Este app só lê e mapeia itens com o cliente do jogo em inglês (English). O item NÃO foi capturado. Mude o idioma do jogo para English e copie o item novamente."

Troque o idioma do jogo para **English** e copie novamente. O som do alerta pode ser trocado/desligado em Configurações → Avisos do app.

### 7.3 Fila, análise e rate limit

- A fila de análise é processada em segundo plano. Itens aguardando aparecem como **⏳ Analisando**; falhas aparecem com o motivo (⚠️).
- O Trade oficial tem limites de requisições. O app **respeita e persiste** o rate limit: se o Trade responder 429, o processamento **pausa e retoma sozinho**, e o card “Sem preço” mostra `⏳ N em análise · aguardando limite do Trade MM:SS`.
- Itens já precificados em qualquer sessão são reaproveitados pelo cache por fingerprint (não gastam API de novo).
- O orçamento padrão é de **500 buscas por sessão** (`config.yaml` → `market.budget.search_per_session`).
- Quando o **último item pendente** da sessão termina, toca o som de **“Análises concluídas”** (configurável).

### 7.4 Stashes da sessão

- A sessão nasce com a **Stash 1**. O contador de páginas é só seu (o app não sabe qual aba do jogo está aberta; você usa a mesma stash padrão no jogo).
- Ao analisar outra stash na mesma leva, clique em **+** para criar **Stash 2, 3…** (a nova já fica ativa) e continue copiando. O botão **+** permanece fixo no mesmo lugar enquanto as abas rolam horizontalmente.
- **Limpar stash** (com modal de confirmação) apaga os itens **apenas da stash ativa**; a página continua existindo e o ranking histórico não muda.
- **Nova sessão** (com modal de confirmação; disponível na barra das stashes e em Itens capturados) encerra a sessão atual e cria outra: itens e stashes voltam para **Stash 1** vazia; o **ranking histórico da liga** é preservado.

### 7.5 Ao final da run

- Confira no painel: mapa, rankings, tabela de itens e cards de resultado.
- Baixe o **relatório `.md`** (botão “Baixar relatório .md”): abre o diálogo “Salvar como” do Windows e sugere `relatorio-poe2-AAAAMMDD-HHMM.md`.
- Clique em **Nova sessão** quando for começar outra leva (depois de baixar o relatório, se quiser guardá-lo).
- Se quiser guardar um item específico, use o link **“abrir Trade ↗”** na tabela para abrir a busca oficial já filtrada e conferir preços/estatísticas manualmente.

---

## 8. Entendendo o painel

Ordem da página: **Cabeçalho → Câmbio → Stashes da sessão → Mapa 12×12 + Rankings/Itens → Cards de resultados → Rodapé**.

### 8.1 Cabeçalho

- **Status pill** (canto superior esquerdo): “Ouvindo o clipboard” quando o app está conectado; muda para “Reconectando…” se o servidor local não responder.
- **Logo e título:** **Price Filter Loot** (by ScorpioN · 100% manual) + botões **☕ Apoie**, **Como usar** e **⚙ Configurações**.
- **Botões:** **Como usar** (reabre o popup de boas-vindas) e **⚙ Configurações** (abre o modal de configurações).
- **Buscar atualização:** botão **⬆ Buscar atualização** no canto superior esquerdo do cabeçalho (agrupado com o alerta de atualização, longe de Configurações); verifica o GitHub, mostra o modal de atualizações e, quando há versão nova, destaca o botão e exibe um alerta compacto junto dele com **Atualizar agora**, **Detalhes** e dispensar (seção 10.1).

### 8.2 Barra de câmbio

- Três chips com os ícones oficiais das moedas:
  - **1 Divine ≈ X Ex (≈ Y Chaos)**
  - **1 Chaos ≈ Z Ex (≈ W Divine)**
  - **1 Exalted = 1 Ex** (moeda base, 1:1)
- Título com a liga atual e fonte (**PoE2Scout**).
- Botão **↻ Atualizar** (busca câmbio fresco na hora; ignora cache) e, abaixo, `Auto: a cada 15 min · próxima em MM:SS`.
- O câmbio é atualizado **ao abrir o app**, a cada **15 minutos** e ao trocar de liga.

### 8.3 Stashes da sessão

- Título, dica `(use + para adicionar outra stash na mesma sessão)`, botões **Stash 1/2…**, **Limpar stash** e **+**.
- A stash ativa fica destacada; o mapa à esquerda mostra “Mapa · Stash N”.

### 8.4 Mapa 12×12

- Cada célula representa uma célula da aba de stash padrão (12×12). Itens capturados aparecem com a **arte oficial** e um contorno colorido pela faixa:
  - 🔴 vermelho = lixo; 🟡 amarelo = valor médio; 🟢 verde = alto valor; ⚪ cinza = sem preço; 🟣 roxo = analisando.
- Itens multi-célula (ex.: armadura 2×3, botas 2×2, arma 2×4) ocupam o retângulo correto; o recorte/arte se ajusta ao tamanho exato do catálogo.
- O mapa mostra apenas os itens da **stash ativa**. Itens sem posição (resolução não calibrada ou captura sem célula) aparecem na tabela, mas não no mapa.
- Ao passar o mouse sobre um item no mapa, aparece um **tooltip temático** com miniatura, nome/base/raridade/ilvl, faixa, preço sugerido + equivalências, tamanho (ex.: 2×4), stash/célula, faixa p25–p75 e confiança.
- Legenda abaixo do mapa: Lixo, Médio, Alto, Sem preço, Analisando.

### 8.5 Ranking Top 3 da Liga (histórico)

- Os **3 itens mais valiosos** já vistos na liga atual (preço sugerido), persistidos no banco **entre sessões**.
- Só é atualizado quando um item é precificado com sucesso; o **Nova sessão** não apaga.
- Novo Top 1 / novo 2º ou 3º lugar podem tocar sons específicos (configuráveis).

### 8.6 Ranking Top 3 da Sessão de Análises

- Os **3 itens mais valiosos da sessão atual**; reinicia em **Nova sessão**.
- Layout de pódio 2º–1º–3º com medalhas, arte oficial, nome/base e preço.

### 8.7 Itens capturados

Tabela compacta com colunas: **Faixa · Item · Preço sugerido · Confiança · Trade**.

- **Faixa:** ícone SVG (lixeira = Lixo, moeda = Médio, saco de dinheiro = Alto, `?` = Sem preço, ampulheta = Analisando) + rótulo traduzido. Também há estado de erro (texto do motivo no tooltip/linha).
- **Item:** miniatura 64×64 + nome (cor de raridade), base/raridade/ilvl e `Stash N · (col,row) · WxH`.
- **Preço sugerido:** valor na moeda de exibição (Ex abaixo de 1 Div, Div a partir de 1 Div) + equivalências em Ex/Chaos/Div + faixa p25–p75 (quando houver amostra).
- **Confiança:** radar de 3 bolinhas + rótulo:
  - 🟢🟢🟢 **Alta**: 10+ anúncios válidos e dispersão `(p75−p25)/mediana ≤ 0,5` (ou commodity com taxa de referência do PoE2Scout);
  - 🟡🟡⚪ **Média**: 5+ anúncios válidos com dispersão entre 0,5 e 1,0;
  - 🔴⚪⚪ **Baixa**: menos de 5 anúncios válidos após a limpeza ou dispersão > 1,0 (preços muito dispersos);
  - `—` para itens pendentes/sem confiança. Passe o mouse para ver a explicação.
- **Trade:** botão/link **“abrir Trade ↗”** que abre a busca oficial filtrada para aquele item.
- Itens sem preço aparecem com **Sem preço** (⚪) e o motivo (ex.: moeda de barter não convertível, sem anúncios, etc.).

### 8.8 Cards de resultados

Abaixo do grid, na ordem: **Total estimado** (em Ex + equivalência Chaos/Divine), **Lixo** (< 10 Ex), **Valor médio**, **Alto valor** (≥ 1 Div) e **Sem preço** (com contagem de pendentes/erros, contagem regressiva de rate limit ou “✓ tudo analisado”).

### 8.9 Aviso de calibração no mapa

Quando a resolução do cliente não é uma das grades exatas (2560×1440, 1920×1080, 3440×1440), pode aparecer um aviso acima do mapa:

- **“Resolução WxH detectada · grade do mapa estimada por escala a partir de 2560x1440…”** — grade proporcional (status `scaled`);
- **“Resolução WxH sem calibração do mapa (referência 2560x1440)…”** — sem posição no mapa (status `missing`).

Veja [Resolução de tela e calibração](#11-resolução-de-tela-e-calibração-da-grade).

### 8.10 Rodapé

`ScorpioN PoE 2 Price Filter Loot - 2026 · v0.9.1` (o ano é fixo; a versão vem de `/api/state` e acompanha a versão do app).

---

## 9. Como o preço é calculado

O preço sugerido é uma **estimativa estatística** baseada em anúncios reais do Trade oficial, não um valor garantido de venda. O Trade mostra **preços pedidos** (anúncios ativos), não preços de vendas concluídas; por isso o app limpa a amostra e sugere um valor **para vender**, mais perto do terço inferior da faixa, em vez do preço de vitrine mediano.

1. **Identificação do item:** o parser em inglês extrai classe, raridade, nome, base, ilvl, propriedades (incluindo dano físico/elemental e chance de crítico da arma, que não são tratados como mods), requisitos e modificadores (incluindo tiers e faixas de rolagem). Para itens mágicos/normais sem linha de base, o catálogo tenta inferir a base pelo nome.
2. **Montagem da busca:** o app escolhe a estratégia por família:
   - **unique** (nome + base, depois base); **rare** (primeiro pela mesma base do item — `type` + raridade + modificadores com pesos por slot e similaridade de ~80%; life leech pesa mais que mana leech em armas —, com faixa de defesa total de ~75%-133% para peças com defesa e faixa de DPS total de ~75%-133% para armas com dano; só cai para a categoria ampla se a mesma base não tiver nenhum anúncio utilizável); **waystone** (por tier); **tablet** (tratado como raro); **commodity** (moedas via taxa de referência do PoE2Scout ou mercado); **gema** (tipo + nível). Se a busca estrita retorna pouco, o motor relaxa filtros em escada (ex.: 4 mods → 3 → 2 @ 60% → base). Mods locais de armadura/arma (ex.: `+# to Armour`, `#% increased Armour`, `#% increased Attack Speed`) usam o stat `(Local)` correspondente do Trade2 para casar com os anúncios.
3. **Coleta:** busca no Trade2 com `status: any` (inclui anúncios de vendedores offline, como o Mercado do jogo), ordenada por preço e com colapso por conta; baixa até 2 lotes de 10 anúncios amostrados ao longo dos ~50 primeiros resultados (do mais barato ao mais caro dessa faixa, não só os 10 mais baratos). Caches de busca/listagem duram 10 minutos.
4. **Limpeza anti-price-fixer / anúncios suspeitos:**
   - colapsa anúncios do mesmo vendedor (fica só o mais barato da conta);
   - ignora anúncios com mais de **5 dias** quando há amostra recente suficiente (senão mantém com aviso e força confiança baixa);
   - descarta outliers por IQR × 1,5 (corta tanto iscas muito baixas quanto pedidos irreais muito altos);
   - em raros com ranking de força o piso anti-price-fixer por mediana/p25 não é aplicado (ele descartava anúncios baratos legítimos, ex.: 1 Ex em itens fracos); nas demais famílias (ex.: únicas) aplica piso de **2% do p25** para descartar anúncios-isca absurdamente baixos (ex.: 1 Ex num item de 100 Ex). O IQR × 1,5 continua removendo outliers extremos.
5. **Preço sugerido (estratégia `balanced`, padrão):** para itens raros, o app pontua os mods de cada anúncio comparável com os mesmos pesos por slot e calcula um **rank de força suavizado** do item na amostra. O preço parte do **p25** e sobe até 25% do caminho até a mediana proporcionalmente a esse rank (`preço = p25 + 25% × rank × (mediana − p25)`): item mais fraco fica no p25; item forte chega ao clássico `p25 + 25% × (mediana − p25)`. Assim o preço fica sempre dentro da faixa p25–p75 e não herda o topo de anúncios melhores. Sem força disponível (ex.: anúncios sem mods explícitos), usa `p25 + 25% × (mediana − p25)`. `quick_sale` usa p25 e `patient` usa p75 (configuráveis em `config.yaml`).
6. **Faixa p25–p75:** são os percentis 25 e 75 da **amostra limpa** de anúncios (25% dos anúncios válidos ficam abaixo do p25 e 25% acima do p75) — é a dispersão real do mercado, não uma margem inventada. Use-a para escolher entre vender rápido (perto do p25), justo (sugerido) ou esperar (perto do p75).
7. **Conversão:** moeda base Exalted; o câmbio da sessão (PoE2Scout) converte para Chaos e Divine; valores = 1 Divine são exibidos em Divine, abaixo disso em Exalted, com equivalências nas três moedas.
8. **Confiança:** calculada apenas da amostra final limpa (`n` e dispersão), nunca do número de relaxamentos de busca: alta (10+ anúncios e dispersão ≤ 0,5), média (5+ e dispersão ≤ 1,0) ou baixa (menos de 5 anúncios ou dispersão > 1,0). Se a amostra recente for insuficiente e anúncios antigos forem mantidos, a confiança é forçada para baixa.
9. **Falhas / sem preço:** anúncios em moedas de barter (ex.: `waystone-10`) não são convertidos → o item fica **Sem preço**; itens sem anúncios suficientes também. O motivo aparece junto ao item.

> **Importante:** preços de PoE 2 mudam rápido (especialmente no começo de liga). Use o botão **abrir Trade** para conferir os anúncios atuais antes de vender ou comprar.

## 10. Configurações

Clique em **⚙ Configurações** no canto superior direito. As alterações são salvas em `data\poe2loot.db` (`settings_json`) e valem só neste PC.

| Configuração | Valores | O que faz |
|---|---|---|
| **Idioma da interface** | Português (Brasil), English, Español | Traduz painel, bandeja e relatório `.md`; nomes/bases/raridades dos itens continuam em inglês |
| **Tema do painel** | Scorpion (roxo + azul neon, padrão), Ember (marrom/dourado), Marfim (claro), Obsidiana (escuro) | Pré-visualização ao vivo; fechar sem salvar reverte |
| **Liga para avaliação de preços** | Lista carregada do Trade oficial (ex.: liga atual, Standard, Hardcore, HC liga) | Usada nos preços, câmbio, sessão e pódio histórico; ao trocar, o câmbio é recarregado |
| **Alto valor (🟢)** | liga/desliga, seletor de som, **Testar** | Alerta sonoro para itens ≥ 1 Div |
| **Valor médio (🟡)** | liga/desliga, seletor de som, **Testar** | Alerta sonoro para itens entre 10 Ex e < 1 Div |
| **Análises concluídas** | liga/desliga, seletor de som, **Testar** | Toque único quando o último item pendente termina |
| **Novo 2º/3º lugar** | liga/desliga, seletor de som, **Testar** | Som quando um item entra/sube no Top 3 do ranking da liga |
| **Novo Top 1 da liga** | liga/desliga, seletor de som, **Testar** | Som especial de campeão quando há novo 1º lugar absoluto |
| **Volume geral** | 0–100% (passos de 1%) | Aplicado a todos os sons |

- O clique/som que você ouve no instante do `Ctrl+Alt+C` é do **próprio jogo**; o app só toca os sons configurados depois de precificar/ranking.
- A liga padrão vem do `config.yaml` (`Conquerors of Wraeclast` na versão atual); se o jogo receber uma liga nova, atualize a liga no painel.
- **Ajustes avançados (`config.yaml`):** limiares de classificação (`pricing.junk_below_exalted`, `pricing.high_from_divine`), estratégia (`balanced`/`quick_sale`/`patient`), similaridade e top_k de mods, amostras mínimas, idade máxima de anúncio, orçamento de buscas, timezone e `user_agent` das APIs. Coloque um `config.yaml` ao lado do `.exe` para sobrescrever o embutido; use `config.local.yaml` na pasta do projeto em desenvolvimento para segredos/overrides locais (não versionar).

### 10.1 Atualizações automáticas e "What's new"

O app pode se atualizar sozinho usando apenas as **releases públicas do GitHub** (`thiagohille/poe2-scorpion-price-filter-loot`):

- **Verificação automática:** ao abrir (em background, alguns segundos depois) e a cada 6 horas o app consulta a última release; o resultado fica em cache por 6 horas. Se houver versão nova, aparece um **alerta compacto no canto superior esquerdo do cabeçalho**, agrupado com o botão **Buscar atualização**, com **Atualizar agora**, **Detalhes** e um botão para dispensar o aviso (o botão ganha um destaque), além de uma notificação na bandeja do Windows.
- **Buscar atualização manual:** clique em **⬆ Buscar atualização** no canto superior esquerdo do cabeçalho (ou abra o modal de atualizações). Ele mostra a versão atual, a última versão e a data da última verificação. Também é possível reconsultar pelo botão **Buscar atualização** dentro do modal.
- **Baixar e instalar:** ao clicar em **Atualizar agora**, o app baixa o asset `ScorpioNPriceFilterLoot.exe` da release, confere o **SHA-256** contra o arquivo `.sha256` publicado junto, mostra o progresso, gera um script auxiliar do PowerShell, fecha o app, substitui o `.exe` (com backup `.old` para rollback), inicia a nova versão e apaga o backup.
- **Reinício confiável (v0.8.10+):** antes de iniciar a nova versão o script limpa as variáveis internas do PyInstaller (`_PYI_*`/`_MEIPASS*`) e define `PYINSTALLER_RESET_ENVIRONMENT=1`, aguardando o processo filho e o bootloader pai encerrarem. Isso evita o erro “Failed to load Python DLL” que podia aparecer ao finalizar uma atualização em versões anteriores (nesses casos bastava clicar OK e reabrir o app, que já estava atualizado).
- **Segurança:** só aceita URLs `https://github.com/<repo>/releases/download/...`; aborta se o SHA-256 não conferir, se o arquivo não começar com `MZ` (executável Windows) ou se exceder o limite de tamanho. Seus dados em `data\poe2loot.db`, `config.yaml` externo e ícones/sons não são afetados.
- **Modo desenvolvimento / falhas:** a instalação automática só funciona no executável (`.exe`); no modo Python/browser o modal informa e oferece o link para baixar no GitHub. Sem internet, rate limit do GitHub ou erro de rede, o modal mostra a mensagem e permite tentar de novo.
- **What's new:** na **primeira abertura de cada versão** (controle em `app_state.last_seen_version`), aparece o modal **Novidades** com os destaques daquela versão no idioma da interface (dados em `data/whats_new.json`, embutido no `.exe`), com link para a release e botão **Entendi**. Se o popup **Como usar** também estiver pendente, o **Novidades** aparece primeiro; ao fechar, o **Como usar** abre em seguida.
- **Configuração (`config.yaml` -> `update:`):** `enabled` (liga/desliga), `auto_check` (verificação automática), `repo` (dono/repositório GitHub), `check_interval_hours` (padrão 6), `timeout_seconds` (padrão 15). Desligar `auto_check` mantém o botão manual.

---

## 11. Resolução de tela e calibração da grade

A posição do item no mapa 12×12 depende de onde a grade da stash aparece na **área cliente** do jogo (a janela sem barras). A grade de referência foi medida ao vivo em **2560×1440**:

- origem `(grid_x, grid_y) = (22, 214)` pixels na área cliente;
- célula `70×70` pixels (`12×12` células).

### 11.1 Como o app escolhe a grade

| Resolução do cliente | O que o app faz | Status |
|---|---|---|
| **2560×1440** | Usa a grade exata medida ao vivo (origem `(22, 214)`, célula `70×70`) | `exact` |
| **3440×1440** (ultrawide 21:9) | Grade exata medida ao vivo a partir de print fullscreen de teste (origem `(21, 167)`, célula `70,12×70,12`; a stash fica ~47 px mais alta que em 2560×1440) | `exact` |
| **1920×1080** | Usa a grade exata **medida ao vivo em um monitor Full HD** (origem `(16.5, 160.5)`, célula `52.5×52.5` — exatamente ×0,75 da referência) | `exact` |
| **Outras resoluções** (outras 16:9, **16:10** como 1920×1200/2560×1600, **21:9** como 2560×1080) | **Escala proporcional pela altura do cliente**: `escala = altura / 1440`, com a grade ancorada no topo/esquerda como a referência. Ex.: 3840×2160 → ×1,5 → `(33, 321)`, célula `105×105`; 2560×1080 → ×0,75 → `(16,5, 160,5)`, célula `52,5×52,5`; 2560×1600 → ×1,111 → célula `77,78×77,78` | `scaled` (mostra aviso no mapa) |
| **Perfil manual salvo** para aquela resolução | Usa exatamente os valores salvos | `exact` |

**Sobre a proporção:** a interface do jogo escala com a **altura** da janela, mas a posição vertical da stash pode variar conforme a proporção (em 3440×1440 ela fica ~47 px mais alta que em 2560×1440). Por isso o app usa grades exatas medidas ao vivo para 2560×1440, 1920×1080 e 3440×1440, e `escala = altura / 1440` como **estimativa** (`scaled`, com aviso no mapa) para as demais resoluções em que a grade cabe na tela (outras 16:9, 16:10 e 21:9 como 2560×1080). As ressalvas são:

- **Escala de UI / popup size / mods visuais:** opções do jogo ou overlays que mudem o tamanho da UI podem deslocar a grade; nesse caso use um perfil manual.
- **Se o aviso `scaled` aparecer em 16:10 ou em 21:9 (ex.: 2560×1080):** confira se as posições batem; se houver deslocamento, salve uma calibração manual (seção 11.2) ou envie um print fullscreen da stash aberta para medirmos e embutirmos a grade exata daquela resolução.
- **Janelas estreitas/retrato** onde a grade não cabe: itens continuam sendo precificados, mas sem posição no mapa.
- **Validação real:** 1920×1080 (proporção ×0,75) e **3440×1440 (21:9)** foram medidos ao vivo e embutidos como grades exatas (status `exact`); em 3440×1440 a grade fica em `(21, 167)` com células `70,12×70,12` (mais alta que a referência 1440p). 3840×2160 (4K, 16:9) e 2560×1080 (21:9) seguem como estimativa (`scaled`) até serem validados. Sempre confira o aviso no mapa: se aparecer `scaled`, a posição é estimada; se aparecer aviso de resolução sem calibração, use a calibração manual.

### 11.2 Como salvar uma calibração manual (avançado)

Com o app rodando, envie um `POST` para `http://127.0.0.1:8765/api/calibration`:

```powershell
$body = @{
  client_width  = 1920
  client_height = 1080
  grid_x        = 16.5
  grid_y        = 160.5
  cell_w        = 52.5
  cell_h        = 52.5
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8765/api/calibration" `
  -ContentType "application/json" -Body $body
```

- `grid_x`/`grid_y`: pixel do canto superior esquerdo da grade 12×12 dentro da **área cliente** do jogo (coordenadas relativas à janela, começando em 0,0 no canto superior esquerdo da área cliente).
- `cell_w`/`cell_h`: largura/altura de uma célula em pixels.
- A grade precisa ter 12×12 e caber dentro da área cliente; a resposta traz `calibration_saved` e o estado atual.
- Para consultar o estado: `GET http://127.0.0.1:8765/api/state` → campo `calibration` (`status`, `detected`, `reference`, `profiles`).
- O perfil fica salvo em `data\poe2loot.db` (`app_state.calibration_json`) e passa a valer para aquela resolução.

**Resumo para Full HD e 4K:** 1920×1080 (×0,75) e 3840×2160 (×1,5) já funcionam por proporção. O aviso no mapa fica visível até que uma grade exata seja medida/embutida para aquela resolução.

---

## 12. Relatório `.md`

- O botão **Baixar relatório .md** abre o diálogo **Salvar como** na janela nativa (WebView2) e sugere o nome `relatorio-poe2-AAAAMMDD-HHMM.md` (data/hora local).
- Funciona na sessão atual, **antes ou depois** de clicar em Nova sessão (o relatório é gerado na hora do clique).
- Conteúdo (no idioma da interface):
  - título “Relatório da Sessão” / “Session Report” / “Informe de la Sesión”, liga, data/hora, resumo financeiro em Ex/Chaos/Div e contagens;
  - grupos por faixa (🔴 Lixo, 🟡 Médio, 🟢 Alto valor) com nome/base/raridade, tamanho, stash/célula, preço sugerido, faixa p25–p75, confiança e link do Trade;
  - itens sem preço/pendentes e erros.
- Você pode abrir o `.md` em qualquer editor, no Visual Studio Code, no GitHub ou converter para PDF/HTML se quiser compartilhar. Antes de compartilhar, confira se não há dados pessoais (o relatório só tem dados da sua sessão de jogo).
- No modo `--browser` (sem WebView2), o download é feito pelo próprio navegador.

---

## 13. Sons e alertas

O catálogo tem **15 sons**: 9 amostras reais do pacote **"Lootfilter Pingy"** do **NeverSink's Filter for PoE 2** (licença MIT, Copyright © 2026 NeverSink; tags de álbum/artista "Lootfilter Pingy" / Vestige Ouroboros) — que incluem os 6 padrões — mais 6 opções clássicas de síntese própria. Os nomes exibidos no app foram escolhidos para combinar com o fluxo do assistente (entre parênteses, o papel original no filtro NeverSink). Os MP3 originais ficam em `src/poe2loot/data/sounds/upstream/` e são decodificados sem alteração para WAV 44,1 kHz estéreo 16-bit (`ns_*.wav`); os clássicos são sintetizados em Python (mono 16-bit). O volume é aplicado pelo app e tocado via `winsound` no Windows. Créditos e licença completa em `THIRD_PARTY_NOTICES.md` (e `LICENSE-NeverSink.txt` / `SOURCES.txt` na pasta de sons).

**NeverSink PoE 2 (padrões + opcionais):**

| Som | Nome exibido | Papel no pacote / padrão do app |
|---|---|---|
| `ns_veryvaluable` | **Lendário** (Muito Valioso no filtro) | valor máximo (tier S) — **padrão do Top 1 da liga** |
| `ns_maybevaluable` | **Tesouro** (Possível Valioso no filtro) | alto valor (tier A) — **padrão de alto valor** |
| `ns_uniques` | **Elite** (Únicos no filtro) | valor notável (tier B) — **padrão do 2º/3º lugar** |
| `ns_currency` | **Ouro** (Moeda no filtro) | moedas comuns (tier C) — **padrão de valor médio** |
| `ns_highmaps` | **Alarme** (Mapas de Alto Tier no filtro) | waystones valiosos — **padrão de avisos do app** |
| `ns_leveling` | **Varredura** (Nivelamento no filtro) | ping curto de leveling — **padrão de "análises concluídas"** |
| `ns_maps` | **Bússola** (Mapas no filtro) | waystones comuns — opcional |
| `ns_chancing` | **Sorte** (Base de Chance no filtro) | bases para Orb of Chance — opcional |
| `ns_placeholder` | **Sussurro** (Placeholder no filtro) | som de teste do pacote — opcional |

**Clássicos de síntese (opcionais para personalização):**

| Som | Nome exibido | Descrição |
|---|---|---|
| `sparkle` | Brilho | ping cristalino curto (C6-G6-C7-E7) |
| `medium` | Cristal | chime de duas notas E5→B5 (madeira + vidro) |
| `tritone` | Três Notas | três notas ascendentes C6-E6-G6 |
| `bell` | Sino | sino moderno A5 com corpo e cauda |
| `podium` | Pódio | motivo ascendente G-C-E-G com sino |
| `champion` | Campeão | fanfarra C-E-G com acorde final amplo |

- Cada evento tem liga/desliga, seletor de som e botão **Testar** nas Configurações; qualquer um dos 15 sons pode ser escolhido para qualquer evento. O grupo **Avisos do app** controla o som de alerta disparado quando algo não pode ser feito (padrão: **Alarme**).
- A ordem dos sons ao precificar um item é **faixa → ranking → análises concluídas**, com pequenos atrasos para não cortar um som no outro.
- Volume geral de 0% a 100% em passos de 1%; o PCM é escalado em Python e cacheado em `data\sounds\` ao lado do `.exe` (`<kind>_v3_<pct>.wav`).
- Os demais sons de síntese das versões anteriores (Moeda, Celebração, Orbe Divino, Arpejo, Chuva de Moedas, Alerta, Gota, Kalimba, Vibrafone, Cascata e Pulso) foram removidos do catálogo.

---

## 14. Arte dos itens e catálogo

- O app embute `item_catalog.json.gz` (~94 KB) gerado a partir do dump **ExileData** (`data.exiledata.dev`): **4.894 bases + 510 uniques** com nome EN → caminho DDS da arte oficial, **tamanho exato na stash** (ex.: 2×3, 1×1), classe e **variantes de arte por implícito** (ex.: Tournament Mail `a/b/c` — fogo/frio/raio; o app escolhe a variante certa lendo a linha de implícito do item copiado).
- A arte é baixada do espelho `art.pobredux.com/poe2/<dds>.webp` (com fallback em `cdn.poe2db.tw`) e cacheada localmente na tabela `item_icons`, servida em `/api/icon/<token>` com cache de 1 dia.
- Se a arte de um item não for encontrada, o app usa o recorte da tela do jogo (quando disponível) ou o Ícone do poe2db como último recurso.
- Após um **patch novo** do jogo, itens novos podem faltar no catálogo: rode `scripts/build_item_catalog.py` (requer internet) para regenerar o arquivo; o app também tenta buscar a arte no poe2db automaticamente.
- O catálogo também define o **tamanho exato** usado para posicionar o retângulo do item no mapa.

---

## 15. Idiomas

- **Interface:** Português (Brasil), English, Español — seletor nas Configurações; vale para painel, bandeja, popup de boas-vindas, sons (nomes) e relatório `.md`.
- **Itens:** nomes, bases, raridades e modificadores permanecem em **inglês** (o parser e o Trade usam o cliente EN).
- **Parser:** apenas textos de item em **inglês**. Texto em PT-BR/ES/DE/FR é detectado e gera o popup bloqueante de aviso + som de alerta.
- O idioma da interface é salvo nas configurações locais; não altera o idioma do jogo.

---

## 16. Onde ficam seus dados (privacidade)

- **Tudo é local** (ao lado do `.exe`):
  - `data\poe2loot.db` — sessões, itens, preços em cache, rankings, configurações, câmbio, cache de mercado, arte em cache;
  - `logs\app.log` — log de execução;
  - `data\sounds\` — WAVs gerados;
  - `data\app.lock` — trava de instância única.
- **Servidor local:** `http://127.0.0.1:8765` (aceita apenas `Host` local e bloqueia POSTs cross-site; não escuta na rede).
- **Requisições externas:** apenas aos serviços necessários para preço/arte:
  - `pathofexile.com/api/trade2` (Trade oficial);
  - `api.poe2scout.com` (câmbio);
  - `data.exiledata.dev` (usado pelo script de catálogo, não pelo app em execução);
  - CDNs de arte (`art.pobredux.com`, `cdn.poe2db.tw`).
- **Sem telemetria, sem login, sem envio de dados pessoais.** O `User-Agent` enviado é genérico (`PoE2-Scorpion-PriceFilterLoot/0.8 ...`), conforme boas práticas de identificação das APIs.
- **Backup:** copie `data\poe2loot.db` com o app fechado.
- **Resetar dados:** feche o app e apague/mova o arquivo `data\poe2loot.db` (perde sessões, rankings e configurações). Para começar só uma nova leva, use **Nova sessão** no painel.

---

## 17. Solução de problemas e perguntas frequentes

**O Windows mostrou “O Windows protegeu seu PC”.**
É o SmartScreen porque o `.exe` não é assinado. Clique em **Mais informações → Executar assim mesmo** ou compile você mesmo.

**O antivírus bloqueou/removeu o `.exe`.**
Builds PyInstaller de arquivo único que leem clipboard/tela às vezes são sinalizados por heurística. Adicione uma exclusão para a pasta do app, baixe novamente do Releases oficial e confira o SHA-256, ou compile com `scripts/build_exe.py`.

**Abriu uma aba no navegador em vez da janela nativa.**
O WebView2 Runtime pode não estar instalado (comum no Windows 10) ou há outra instância do app rodando. Instale o **Microsoft Edge WebView2 Runtime** ou use `--browser` de propósito. Se o app já estiver aberto, clicar de novo no `.exe` só abre o painel existente.

**Nada acontece quando aperto Ctrl+Alt+C no jogo.**
Verifique:
1. o status no topo está “Ouvindo o clipboard”? (se “Reconectando…”, o processo pode ter travado; reinicie);
2. o texto foi copiado de verdade? Teste colar (Ctrl+V) em um bloco de notas — deve começar com `Item Class:` ou `Rarity:`;
3. o **cliente do jogo está em inglês**? Se aparecer o popup “Item copiado em pt-BR…”, clique em **Entendi**, troque o idioma do jogo para English e copie o item de novo;
4. o item realmente está em uma stash com o mouse sobre ele? O `Ctrl+Alt+C` só existe com o item sob o cursor;
5. veja `logs\app.log` ao lado do `.exe` para detalhes.

**Toda vez que aperto Ctrl+C (cópia normal) nada é capturado — é normal?**
Sim. O app só aceita textos que pareçam itens do PoE 2 (em inglês) e ignora qualquer outro clipboard.

**Apareceu o aviso amarelo “grade do mapa estimada por escala…” no mapa.**
Sua resolução não é uma das grades exatas (2560×1440, 1920×1080, 3440×1440); a grade foi estimada pela altura do cliente. Se as posições estiverem corretas, tudo bem; se estiverem deslocadas, salve um perfil manual (veja a seção 11.2). O preço e a tabela funcionam independentemente do mapa.

**Apareceu “Resolução WxH sem calibração do mapa”.**
Sua janela tem proporção estreita/retrato ou o tamanho detectado não é suportado (a grade estimada não cabe na tela). Os itens continuam sendo precificados, mas sem posição no mapa. Para ter mapa, salve uma calibração manual por `POST /api/calibration` (seção 11.2).

**O item aparece na tabela mas não no mapa.**
Provavelmente foi copiado sem posição detectada (resolução não calibrada, jogo em outra tela/janela fora do padrão, ou cursor fora da grade). O preço continua válido. Ao copiar novamente com o cursor sobre o item na grade, a posição é atualizada.

**Itens em aba Quad/Premium 4× ou abas especiais (Currency, Gems) não aparecem no mapa.**
Correto: o mapa é desenhado para a grade da **aba padrão 12×12**. Nessas abas o item ainda é precificado e listado na tabela; só a posição no mapa não é mapeada.

**O item ficou “Sem preço” (⚪).**
Pode ser moeda de barter não convertível (`waystone-N`), item sem anúncios suficientes na liga, item muito específico, ou rate limit. Veja o motivo na linha e use **abrir Trade** para conferir. O card “Sem preço” mostra se há itens ainda em análise/aguardando limite do Trade.

**Apareceu “aguardando limite do Trade MM:SS” no card Sem preço.**
O Trade oficial limitou as requisições. O app respeita o limite, dorme o tempo indicado e retoma automaticamente; a contagem regressiva aparece no card. Não é preciso reiniciar; evite copiar dezenas de itens muito rápido no começo de liga.

**O preço parece errado (muito baixo ou muito alto).**
O preço sugerido é um valor para vender calculado sobre anúncios válidos após a limpeza anti-price-fixer — para raros, ajustado pela força dos mods do item na amostra (itens fracos ficam no p25 e o preço sempre fica dentro da faixa p25-p75; a busca inclui anúncios online e offline como o Mercado do jogo); anúncios são preços pedidos, não vendas concluídas. Itens raros com mods incomuns podem ter pouca amostra (confiança baixa/média). Confira sempre a faixa p25-p75 e o link do Trade. Se a liga estiver errada, troque em Configurações. Se o câmbio estiver estranho, clique em **↻ Atualizar**.

**Baixei o relatório `.md` e o arquivo não apareceu.**
Na janela nativa, o clique abre o diálogo **Salvar como**; confirme a pasta escolhida (por padrão, Downloads/Documentos). No modo `--browser`, o download vai para a pasta de downloads do navegador. Se o botão não abrir nada, verifique se o app é a versão atual (o suporte a download no WebView2 foi corrigido na v0.6) e veja `logs\app.log`.

**Quero trocar idioma/tema/liga.**
Abra **⚙ Configurações**; escolha e clique em **Salvar configurações**. O tema pré-visualiza na hora; fechar sem salvar reverte.

**Como faço para começar uma nova leva de itens?**
Clique em **Nova sessão** (na barra das stashes ou em Itens capturados) e confirme. Para só limpar a stash atual e continuar na mesma sessão, use **Limpar stash**.

**O app pode ficar aberto o dia todo na bandeja?**
Sim. Ele só reage a mudanças no clipboard e atualiza o câmbio a cada 15 min.

**Meu ranking histórico sumiu?**
Ele é por liga (`podium_history`). Confira se a liga selecionada é a mesma; **Nova sessão** não apaga o ranking histórico, mas apagar `data\poe2loot.db` apaga.

**Onde reporto um bug ou sugiro melhoria?**
Veja a seção [20. Como reportar um problema](#20-como-reportar-um-problema).

---

## 18. Limitações conhecidas

- **Cliente do jogo em inglês obrigatório** para o parser; outros idiomas apenas geram aviso.
- **Mapa 12×12 só para a aba padrão**; Quad/Premium 4× e abas especiais não têm posição mapeada.
- **Calibração:** 2560×1440, 1920×1080 e 3440×1440 exatas (medidas ao vivo); demais resoluções (outras 16:9, 16:10 e 21:9 como 2560×1080) por estimativa proporcional; proporções estreitas/retrato precisam de calibração manual e, sem ela, ficam sem posição no mapa. UI scale do jogo diferente do padrão pode exigir calibração manual.
- **Moedas de barter** (`waystone-N`) não são convertidas → item sem preço.
- **Itens recém-lançados** podem faltar no catálogo até rodar `scripts/build_item_catalog.py` (ou usar fallback do poe2db/recorte).
- **Duplicatas:** copiar o mesmo item em células diferentes gera linhas separadas (o preço é reaproveitado pelo cache).
- **Preço é estimativa estatística**; sempre confira o link do Trade.
- **Sem assinatura de código** no `.exe` (SmartScreen/antivírus podem reclamar).
- **WebView2** necessário para a janela nativa; fallback para navegador com `--browser`.
- **Rate limit do Trade** pode atrasar itens em horários de pico/início de liga.
- **Relatório `.md`** é texto; não há exportação CSV/XLSX nativa nesta versão.

---

## 19. Atalhos, linha de comando e uso avançado

Uso normal: duplo clique no `.exe`.

Opções de linha de comando (para diagnóstico/desenvolvimento):

```powershell
.\ScorpioNPriceFilterLoot.exe --browser                 # abre o painel no navegador padrão em vez do WebView2
.\ScorpioNPriceFilterLoot.exe --port 8799               # usa outra porta local (padrão 8765)
.\ScorpioNPriceFilterLoot.exe --config C:\caminho\config.yaml
.\ScorpioNPriceFilterLoot.exe --headless --no-browser   # teste isolado/silencioso: sem janela/bandeja, clipboard, sons ou pendentes automáticos
```

CLI de desenvolvimento (com o ambiente Python instalado):

```powershell
.\.venv\Scripts\python.exe -m poe2loot doctor --offline        # diagnóstico do ambiente/config
.\.venv\Scripts\python.exe -m poe2loot parse <arquivo.txt>     # testa o parser em um texto de item
.\.venv\Scripts\python.exe -m poe2loot price --file <item.txt> # precifica offline/online via CLI
.\.venv\Scripts\python.exe -m poe2loot rates                   # consulta câmbio no PoE2Scout
```

APIs locais do painel (para integrações/scripts):
`GET /api/state`, `GET /api/report.md`, `GET /api/icon/<token>`, `POST /api/settings`, `POST /api/rates/refresh`, `POST /api/stash/select`, `POST /api/stash/add`, `POST /api/stash/clear`, `POST /api/session/new`, `POST /api/sound/test`, `POST /api/calibration`. Todas exigem `Host` local e POSTs de mesma origem.

---

## 20. Como reportar um problema

Abra uma **issue** no GitHub usando o template de bug. Inclua:

- versão do app (rodapé ou `/api/state` → `version`) e como executou (`.exe` nativo, `--browser` ou `python -m poe2loot.app`);
- versão do Windows, resolução do monitor, modo de exibição do jogo (borderless/janela) e **idioma do cliente**;
- tipo de aba de stash usada (padrão 12×12, Quad, especial);
- o que você fez, o que aconteceu e o que esperava (prints/gravação ajudam muito);
- trecho relevante de `logs\app.log` (apague dados pessoais);
- se o problema for de parse/preço, o texto bruto copiado do item.

**Não cole** nomes de conta, e-mails, tokens ou dados pessoais. Para falhas de segurança (ex.: servidor local), use o canal privado de **Security Advisories** do repositório.

---

## 21. Créditos, licença e marcas

- **Projeto:** ScorpioN Price Filter Loot (PoE 2) — ideia, design, marca e direção: **ScorpioN**; desenvolvimento assistido por IA.
- **Licença do código:** **MIT** (veja [LICENSE](../LICENSE)).
- **Assets do jogo:** Path of Exile 2, nomes, artes, ícones e marcas pertencem à **Grinding Gear Games** e **não** são cobertos pela licença MIT. Este projeto não é afiliado, patrocinado nem endossado pela GGG.
- **Dados e serviços:** agradecimentos à comunidade por manter serviços públicos como **PoE2Scout** (`api.poe2scout.com`), **ExileData** (`data.exiledata.dev`) e os espelhos de arte; e à GGG pelas APIs públicas do Trade.
- **Versão deste guia:** v0.9.1 (beta público).

> **Lembrete final:** use a ferramenta de forma **passiva e manual**, pressionando `Ctrl+Alt+C` você mesmo, item por item. Não combine com macros, scripts ou qualquer automação. Boa sorte nas drops! 🎁

---

## 22. Apoie o projeto

O app é **gratuito, sem anúncios, sem conta e sem telemetria**. Manter o app funcionando depois de cada patch do jogo, testar resoluções e mudanças de UI, responder issues e evoluir o código custa **tempo e tokens de IA** (além dos cafés, claro).

Se ele te poupou tempo (e alguns Exalted), considere apoiar o projeto:

- **Pix (Brasil):** `434d8a88-9bf0-4222-8ccd-a48f7c627d3d` (chave aleatória/EVP) — aparece no modal do app com botão **Copiar**. Prefira uma **chave aleatória (EVP)** para não expor CPF, CNPJ ou telefone; o app também aceita chave de e-mail, CPF/CNPJ ou telefone.
- **PayPal (cafezinho para quem é de fora / cartão internacional ou saldo PayPal):** <https://www.paypal.com/donate/?hosted_button_id=N4QCXY2HMHM64> — botão PayPal no modal abre o link no navegador padrão. Em conta PayPal Brasil, recebimentos internacionais têm taxa e conversão de moeda; confirme as taxas no painel do PayPal.
- **Bitcoin Lightning (off-chain, taxas baixas):** `centralsense19@walletofsatoshi.com` (Lightning address da carteira Wallet of Satoshi; o LNURL `lnurl1dp68gurn8ghj7ampd3kx2ar0veekzar0wd5xjtnrdakj7tnhv4kxctttdehhwm30d3h82unvwqhkxetww3exzmrnv4h8xef38yuevf2u` da mesma carteira também funciona). O endereço aparece no modal do app com botão **Copiar**. A doação acontece na Lightning Network, sem transação on-chain e com taxas baixas; abra no app da carteira ou cole o endereço em uma carteira compatível.

No painel, o botão **☕ Apoie** fica no canto superior direito (e o link também aparece no rodapé); o menu da bandeja do Windows tem **☕ Apoie este projeto**. O modal mostra as opções configuradas: **Pix** e **Lightning** com botão Copiar, e **PayPal** (abre no navegador padrão). O app não processa pagamentos nem recebe nenhum dado seu — a doação acontece inteiramente no site da plataforma escolhida.

Obrigado pelo apoio! ❤
