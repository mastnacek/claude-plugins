#!/usr/bin/env bash
# kolega-ensure.sh — UserPromptSubmit hook orchestrátora: běží v tomto tabu herdr panel „kolega“?
# Když ne, spustí scripts/kolega.sh na pozadí (idempotentní) a řekne to orchestrátorovi.
# Jen v herdr (HERDR_ENV=1) a jen v sezení orchestrátora (bez CC_ROLE; agenti a kolega ho mají).
# Vypínač: NO_KOLEGA=1 (kolegu jsi zavřel schválně a nechceš ho zpět).
[[ "${HERDR_ENV:-}" == 1 && -z "${CC_ROLE:-}" && "${NO_KOLEGA:-}" != 1 ]] || exit 0
command -v herdr >/dev/null 2>&1 || exit 0
cat >/dev/null  # vstup hooku nepotřebujeme

export PYTHONUTF8=1
running="$(herdr pane list --workspace "${HERDR_WORKSPACE_ID:-}" 2>/dev/null | python -c "
import sys, json
tab = sys.argv[1]
try:
    panes = json.load(sys.stdin)['result']['panes']
except Exception:
    print('?'); sys.exit()
print('yes' if any((p.get('label') or '').startswith('kolega') and (not tab or p.get('tab_id') == tab) for p in panes) else 'no')
" "${HERDR_TAB_ID:-}")"
[[ "$running" == no ]] || exit 0  # běží, nebo nejde zjistit: nic nedělej

canon="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
log="${TMP:-/tmp}"; log="${log//\\//}/kolega/ensure.log"; mkdir -p "$(dirname "$log")"
# Na pozadí: kolega.sh čeká na start claude až desítky sekund, prompt nesmí blokovat.
( ORCH_PANE="${ORCH_PANE:-$HERDR_PANE_ID}" nohup bash "$canon/scripts/kolega.sh" >"$log" 2>&1 </dev/null & )
printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"UserPromptSubmit","additionalContext":"Kolega was not running in this herdr tab; kolega-ensure.sh is starting scripts/kolega.sh in the background. Tell the user in one line."}}'
