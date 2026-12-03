---
type: Todo
title: "agent-no-spawn.sh splits a command on ; inside quotes and blocks harmless text as an agent start"
timestamp: 2026-12-02 16:35:35
status: todo
source: claude-code
tags: [hooks, bug]
facets:
  project: claude
  project_path: D:/01_programovani/claude
spai_symbol: '.'
lang: en
title_cs: "agent-no-spawn.sh rozděluje příkaz na ; uvnitř uvozovek a blokuje neškodný text jako spuštění agenta"
---

# SPAI-033: agent-no-spawn.sh splits a command on ; inside quotes and blocks harmless text as an agent start

. agent-no-spawn.sh splits a command on ; inside quotes and blocks harmless text as an agent start @claude :hooks:bug:

2026-12-02: a coder spai log with a quoted note containing "; *.cmd CRLF ... claude lookup: ... ~/.local/bin/claude" was denied as an agent start (velin SPAI-006). The segment split must respect shell quoting (single, double, heredoc). Add a test with that note text.
