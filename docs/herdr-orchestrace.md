# Orchestrace agentů v herdr — kanonický postup

**Jediné místo pro postup orchestrace** pro všechna repa (claude, spai, anon, …). Repa mají
jen krátký `docs/herdr-orchestrace.md` s odkazem sem a se svými specifiky (brána, testovací
data). Platí, kdykoli sezení běží v herdr (`HERDR_ENV=1`). Uživatel mluví jen s tebou; ty jsi
**orchestrátor** a práci rozdáváš agentům v jejich vlastních panelech, ne subagentům (`Agent`).

| role | panel | spuštění | dělá |
|---|---|---|---|
| **orchestrátor** | vlevo, celá výška | — | rozpad práce na zadání (SPAI), kontrola výsledku a brány, **jediný commit, sloučení a push**, komunikace s uživatelem |
| **programátor** | vpravo nahoře | `scripts/agent.sh coder` (Sonnet, `CODE_MODE=1` volitelně) | píše kód ve svém worktree; zprávu commitu jen navrhne |
| **tester** | vpravo pod programátorem | `scripts/agent.sh tester` (Haiku) | ověřuje podle scénáře nad testovacími daty; kód nemění |
| **kolega** | vpravo dole, malý (hlídač skrytě na pozadí) | `scripts/kolega.sh`, startuje sám s agenty (§ Kolega) | čte přepisy všech sezení, hodnotí postup, hlásí postřehy |

Najednou nejvýš jeden programátor, jeden tester a jeden revizor.

## Spouštění agentů

- **Windows:** shell panelu je PowerShell a holý `bash` spustí WSL. Agenta spouštěj přes Git Bash
  a předej mu scratchpad:
  `herdr pane run <pane> "$env:AGENT_SCRATCH='<scratchpad>'; & 'C:\Program Files\Git\bin\bash.exe' scripts/agent.sh coder"`.
- **Agent ohlásí konec sám:** nastav při startu `$env:ORCH_PANE='<panel orchestrátora>'` (do téhož
  příkazu jako `AGENT_SCRATCH`). Hook `agent-notify.sh` (Stop + Notification) pak pošle do toho
  panelu zprávu a ukáže toast; bez `ORCH_PANE` mlčí. Formáty zpráv: `DONE <role> <panel>: <první řádek
  odpovědi>`, `BLOCKED <role> <panel>: BLOCKED: …` (agent napsal řádek `BLOCKED:`), `WAITING <role>
  <panel>: <zpráva>` (čeká na schválení / nečinnost); u BLOCKED, WAITING a INSIGHT i zvuk. Kolega pošle
  jen `INSIGHT <SPAI-ID> @jaroslav: <název>`, když v tahu zapsal poznámku se štítkem `:fundamental:`
  (`ORCH_PANE` bere z volajícího, jinak z jeho `HERDR_PANE_ID`, běží-li `kolega.sh` v panelu orchestrátora).
  Hook nikdy neblokuje tah (vždy exit 0, volání herdr max. 5 s, chyby v `$TEMP/agent-notify.log`).
- `scripts/agent.sh` dá agentovi `CC_ROLE`, model a pravidla role z **`D:/01_programovani/claude/prompts/<role>.md`**
  (jedna sada pro všechna repa) + `prompts/<role>.local.md` repa, je-li. Agenty spouštěj vždy
  přes něj, nikdy holým `claude`. Git zápis agentům zakazuje hook / watchdog repa.
- **Každá nová práce začíná v čistém sezení:** `/exit` a znovu `agent.sh`.
- **Z Git Bash posílej lomítkové příkazy s `MSYS_NO_PATHCONV=1`** — jinak `"/exit"` dorazí jako
  `C:/Program Files/Git/exit` a agent běží dál. Před `pane run` ověř, že v panelu je shell
  (`herdr pane process-info`).
- Nová složka vyvolá dialog důvěry: `send-keys Down`, pak `Enter` (opakovat i pro `--add-dir`).
- ID panelu ber z JSON odpovědi `pane split` (`.result.pane.pane_id`), nikdy z odhadu.

## Panely

```
┌──────────────────────┬──────────────────────┐
│                      │ programátor (Sonnet) │
│ orchestrátor (Opus)  ├──────────────────────┤
│   celá výška         │ tester / pozorovatel │
└──────────────────────┴──────────────────────┘
```

- Nové panely vždy `--no-focus` a rozdělením panelu vpravo, nikdy tvého (zůstáváš na celou výšku).
- `herdr pane move` uvnitř jedné karty nefunguje; jde to přes dočasnou kartu
  (`move --new-tab`, pak `move --tab <karta> --split down --target-pane <cíl> --ratio 0.75`)
  a dočasnou kartu zavři.
- Šířku panelů neměň. Zavírej jen panely, které jsi otevřel.

## Worktree

- Programátor pracuje ve vlastním worktree: `git worktree add -b agent/<úkol> ../<repo>-<úkol>`
  (v Git Bash cesta `D:/…`, ne `/d/…`).
- Agenta spouštěj **ve worktree** (`cd <worktree>` v `pane run`), ne v hlavním checkoutu:
  `agent.sh` bere hooky ze složky, ve které běží.
- **Sloučení a úklid jsou dva kroky** (SPAI-020, kolegův poznatek SPAI-004 @jaroslav):
  1. Sloučení: commit ve worktree, `git merge --no-ff`, brána v hlavním checkoutu, `git log`.
  2. Úklid až potom a v tomto pořadí: **nejdřív ukonči sezení agenta ve worktree** (`/exit` přes
     `MSYS_NO_PATHCONV=1 herdr pane send-text`) **a přesuň shell panelu jinam**
     (`herdr pane run <panel> "cd D:/01_programovani/claude"`): pracovní složku drží i shell,
     ne jen sezení. Pak `git worktree remove` + `git worktree prune` + `git branch -d`. Běžící sezení drží
     složku a Windows ji nesmaže („Permission denied“); zbytek smaž `rm -rf`, až proces skončí.
- Sdílený `CARGO_TARGET_DIR` klame bránu (přeskočí překlad jiného stromu): ve worktree vlastní target.

## Zadání = záznam SPAI

Každé zadání agentovi je **záznam SPAI** v backlogu hlavního repa (ne worktree).

1. **Zápis:** `spai add "<řádek>\n<tělo>" --project <hlavní repo> --source orchestrator`.
   Řádek `. <cíl jednou větou> :agent:coder:` (`:tester:`, `:review:`), anglicky. Tělo:
   hlavička konstant (`WORKDIR`, `SCRATCH`, `ALLOWED_PATHS`, `GATE`, `HARD_CONSTRAINTS`,
   `REMOTE_ALLOW`), cíl, rozsah a co je mimo, testy, kritérium hotovo, návrh commitu.
   **Každé zadání, které mění chování viditelné uživateli, má oddíl `## SMOKE`:** živý scénář
   přes celý řetězec (skutečná binárka / nainstalovaný plugin, vymyšlená data ve scratchpadu),
   kroky jako od uživatele a očekávaný výsledek každého. Testy řezu ani zelená brána ho
   nenahrazují (2026-11-20..22: třikrát „hotovo“ se zelenou bránou a chybou v živém běhu).
   **Kroky SMOKE, které potřebují agenta (spustit claude, testera, panel), pouští orchestrátor,
   nikdy programátor** — v zadání je označ „orchestrátor:“. Agentům spouštění agentů technicky
   zakazuje `agent.sh` (`--disallowedTools Agent` + hook `.claude/hooks/agent-no-spawn.sh`).
   **Vypínač guardu:** `NO_AGENT_GUARD=1 agent.sh coder` vypne hook `agent-no-spawn.sh` v tom
   sezení. Použij jen pro sezení, které opravuje samotný guard (jinak guard blokuje vlastní
   opravu). Nastavuje ho výhradně orchestrátor při startu agenta; hook ho čte z prostředí
   svého procesu, ne z textu příkazu, takže `NO_AGENT_GUARD=1 claude -p x` napsané agentem
   zůstane zamítnuté. Výchozí stav: nikdy nenastaveno. Totéž pro git guard v repu herdr:
   `NO_GIT_GUARD=1` (viz AGENTS.md tam).
   Navazující úkoly řetěz přes `--after <ID>`; plán celé práce zapiš najednou.
2. **Odeslání:** `spai set <ID> working`, pak agentovi jen
   „Read SPAI-012 @<projekt> (`spai show SPAI-012 --project <hlavní repo> --json`) and carry it out fully now.“
   Jen „Do SPAI-012: spai show …“ nestačí — Haiku si záznam jen přečte.
   Hned po odeslání (až po promptu, ne před ním) `scripts/task-link.sh <ID> <hlavní repo> <panel>` zapíše do logu úkolu
   sezení a přepis agenta i přepis orchestrátora (env `CLAUDE_SESSION`, jinak nejnovější
   `*.jsonl` v adresáři projektu aktuální složky). Z nich pak `scripts/workflow-grade.py <ID>
   --project <hlavní repo>` ohodnotí řádky klíče `check = "script"` a zapíše
   `docs/workflow-hodnoceni/<ID>.jsonl`. S `--llm` ohodnotí i řádky `check = "llm"` jedno volání
   `claude -p --model sonnet --tools ""` bez nástrojů, jen z výňatků (binárka z env
   `WORKFLOW_GRADE_CLAUDE`); `not_met` bez řádku důkazu se mění na `unknown`. **Platí `met`,
   `na`, `not_met` od Sonnetu; `unknown` rozhoduje orchestrátor** (kalibrace SPAI-025: 5/8
   shoda s referencí Fable, žádné falešné `met`). Kalibrace: `--hand <jsonl>` vypíše shodu s ručním hodnocením
   po řádcích; hodnotiteli se věří, až se shoduje na dvou ručně oznámkovaných úkolech.
3. **Konec:** po sloučení `spai set <ID> done --evidence "<commit>, <brána>"`; zahozené
   `cancelled`. Výtky a předání `spai log <ID> "<text>"`.
4. Agent záznamy nemění. Scratchpad je pro sondy, logy, testovací kopie a patche.

## Čekání a kontrola

- **Agent s hookem (coder, tester) se ohlásí sám** (viz Spouštění agentů, `ORCH_PANE`). Pro agenty
  bez hooku (pi, agy) a když `ORCH_PANE` chybí zůstává záloha:
- **Čekání: `D:/01_programovani/claude/scripts/agent-wait.sh <panel>` na pozadí** hned po
  odeslání zadání. Konec tahu pozná z přepisu agenta (poslední zpráva asistenta `end_turn`, novější
  než přepis při startu skriptu), ne jen z panelu; u agentů bez přepisu čte obsah panelu.
  Vypíše jeden řádek: `done <panel> <přepis>:<řádek>` (exit 0), `blocked <panel>` (exit 2),
  `timeout <panel>` (exit 1). Žádné `sleep` navíc.
- `blocked` = agent čeká na dialog: přečti panel a **ukaž ho uživateli**, neodpovídej za něj.
- Pokud `--wait` vyprší, prompt neposílej znovu naslepo — nejdřív `agent get` a `agent read`.
- Závěrečnou zprávu čti z přepisu: nejnovější `~/.claude/projects/<cesta-cwd>/*.jsonl`.
- **Výsledek ověř sám:** `git status` a `git diff --stat` ve worktree (soubory jen z
  `ALLOWED_PATHS`), celou bránu pusť sám, tvrzení zprávy ověř v datech. Vadný výsledek vrať
  s konkrétní výtkou (`spai log`), neopravuj ho potichu.
- **Před sloučením projde `SMOKE`:** scénář pusť ty nebo tester (tabulka krok → výsledek →
  OK/FAIL). Výstup, který by čtení orchestrátora zkreslil (vlastní plugin maskuje), zakóduj
  (rot13) nebo čti z testerova panelu. Bez `SMOKE` OK se neslučuje.
- Po sloučení release build a instalace, uklidit worktree, větev a panel.

## Zadání testerovi

**Tester testy jen spouští, nikdy je nepíše.** Testy, i reprodukční test chyby (nejdřív
červený, pak oprava), píše programátor nebo orchestrátor; tester je spustí před opravou a po ní.
Scénář = kroky jako od uživatele a očekávaný výsledek každého; tester odpoví tabulkou
krok → výsledek → OK/chyba. Testuje nad **kopií** dat ve scratchpadu, nikdy nad skutečnými.
Příkazy pluginu (`/…`) a dialogy v jeho okně obsluhuješ ty; rozhraní čteš z panelu.

## Kolega (pair programmer)

Role **kolega**: druhý agent jen ke čtení sleduje orchestrátora i všechny agenty (programátor,
tester, fable) a hlásí postřehy. Zadání role: `prompts/kolega.md`.

- **Spouští se sám:** `scripts/agent.sh` při startu každého agenta zavolá `scripts/kolega.sh`
  (idempotentní; `NO_KOLEGA=1` ho vypne). Orchestrátor ho může spustit i ručně na začátku práce.
- **Agent kolegy:** `scripts/kolega.sh --agent agy|pi|claude` (výchozí `claude`, nebo `KOLEGA_AGENT`).
  `claude`: `--model sonnet`, nástroje Read, Grep, Glob, Bash pod hookem `kolega-guard.sh` (viz
  níž), cwd `~/.claude/projects`, bez MCP serverů, `CC_ROLE=kolega` (watchdog ho bere jako
  agenta), `NO_KOLEGA=1` (nespustí dalšího kolegu).
  `agy`: `--dangerously-skip-permissions --mode plan`, `deny command(*)` (agy narazil na limit).
  `pi`: model z `KOLEGA_PI_MODEL` (bez něj výchozí model pi), `--exclude-tools bash,edit,write`;
  `agy` a `pi` čtou dál `~/.claude/projects`, `D:/01_programovani` a scratchpad. Panel se jmenuje „kolega (<agent>)“; hlídač nemá panel,
  běží skrytě na pozadí (`Start-Process -WindowStyle Hidden`), výpis v `watch.log` stavové
  složky pluginu.
- **Hlídač řízený událostmi** (plugin `kolega.observer`, repo herdr, `plugins/herdr-kolega`):
  herdr při změně stavu agenta (`pane.agent_status_changed`: blocked, done, idle), nálezu agenta
  (`pane.agent_detected`) a konci panelu (`pane.exited`) spustí `herdr-kolega event`, který připíše
  řádek do fronty ve `HERDR_PLUGIN_STATE_DIR`. Na pozadí běží `herdr-kolega watch --pane
  <kolega> --debounce-s 4`: shluky událostí sloučí (4 s klidu, nejvýš 16 s), `blocked` pošle hned,
  počká na `herdr agent wait <kolega> --until idle --until done` a pošle jednu pobídku. Pobídka
  říká u každého sezení roli, panel, **důvod** (blokováno, tah dokončen, nové sezení, sezení
  ukončeno), přepis a **řádky ke čtení** (kurzor na přepis; poprvé posledních 400). Agenty jiné než
  Claude (pi …) nemají přepis: pobídka uvede panel a `herdr agent read`. Události kolegova panelu se
  ignorují. Záloha: 60 min bez události a přepis narostl → jedna pobídka.
- **Zapojení:** `kolega.sh` použije plugin, jen když je zapojen (`herdr plugin link` v repu herdr,
  `cargo build --release`) a binárka existuje (`KOLEGA_PLUGIN_BIN`); jinak spustí záložní
  `scripts/kolega-watch.sh` (polling po `--interval`, výchozí 10 min). Akce pluginu `start` volá
  `kolega.sh` (`KOLEGA_SCRIPT`).
- **Jen čtení, vynucené hookem (`claude`):** `.claude/hooks/kolega-guard.sh` (PreToolUse,
  matcher `.*`, aktivní jen při `CC_ROLE=kolega`; `kolega.sh` ho předává jedním `--settings`).
  - *Čtené kořeny:* `~/.claude/projects/**` a `~/.pi/agent/sessions/**`. Read, Grep, Glob (včetně
    `path` a absolutního vzoru) a každá cesta v příkazu musí být uvnitř; repozitáře, docs ani prompty ne.
  - *Bash/PowerShell:* jen pipeline (`|`, `&&`, `||`, `;`) z `rg grep jq head tail wc ls sed -n cat
    sort uniq cut`, `python <repo>/scripts/kolega-read.py <přepis> <od> <do> [--chars N]`
    (čtečka řádků JSONL, které Read ani Grep neukážou) a `spai add|log|similar|show|list|search`
    s `--project` = domovský backlog (`C:/Users/jaroslav`). Zamítá přesměrování, `tee`, `-exec`,
    `-delete`, substituce, `$`, zpětný apostrof, `..` v cestách, neznámé volby a vše ostatní (git,
    rm, mv, curl, jiný python). Zpráva o zamítnutí říká, co je povoleno.
  - *Ostatní nástroje* (Write, Edit, NotebookEdit, Agent, WebFetch, WebSearch, `mcp__*`): zamítnuty.
    Chyba hooku nebo nečitelný vstup = zamítnutí.
  - *Vypínač:* `NO_KOLEGA_GUARD=1` v prostředí procesu hooku (stejný princip jako `NO_AGENT_GUARD`;
    nikdy z textu příkazu), jen pro opravu guardu.
- **Kde jsou poznatky:** kolega zapisuje přes `spai` do **domovského backlogu**
  (`C:/Users/jaroslav`), anglicky, štítek `:kolega:insight:` + druh, úroveň a jistota; každý důkaz
  má řádek `session <id> <cesta>:<řádek> "citace"`. Orchestrátor je prochází:
  `spai list --project C:/Users/jaroslav --tag insight`, ověří proti přepisům a schválené zapracuje.
- **Je to kolega, ne autorita:** každý postřeh ověř v přepisu a podle konvencí; uživateli řekni,
  co platí, co jen zčásti a co ne. Platné zapiš do SPAI `:workflow:`. Agy posílá přepisy Googlu.

## Poznatky o postupu práce

**Jediné místo:** záznamy SPAI v backlogu tohoto repa (`D:/01_programovani/claude/docs/spai/`),
poznámka `- <poznatek> :workflow:` se zdrojem (agy, uživatel, orchestrátor) a důkazem v těle.
Schválený poznatek se zapracuje sem nebo do `prompts/<role>.md` a záznam dostane
`done --evidence "<commit>"`. Nikdy ne do souborů pluginu nebo projektu, kterého se netýká.

## Eskalace na Fable — rozhoduje uživatel

`claude --model fable` jen na návrh těžko měnitelného rozhraní, revizi bezpečnostně kritického
kódu nebo problém, který programátor nevyřešil ani na druhý pokus. **Nikdy ho nespouštěj sám:**
navrhni co, proč a jak velké; spusť až po výslovném souhlasu, ve vlastním panelu.
