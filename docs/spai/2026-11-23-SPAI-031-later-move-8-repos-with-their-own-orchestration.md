---
type: Todo
title: "Later: move 8 repos with their own orchestration copies to the canonical agent.sh without losing their specifics"
timestamp: 2026-11-23 06:18:07
status: todo
source: claude-code
facets:
  project: claude
  project_path: D:/01_programovani/claude
spai_symbol: '.'
lang: en
title_cs: "Později: přesunout 8 repozitářů s jejich vlastními kopiemi orchestrace na kanonický agent.sh bez ztráty jejich specifik"
---

# SPAI-031: Later: move 8 repos with their own orchestration copies to the canonical agent.sh without losing their specifics

. Later: move 8 repos with their own orchestration copies to the canonical agent.sh without losing their specifics @claude

Repos: dejaview, dejaview-tui, dejaview-neomezene, fakan_rust, rust-ui-harness, LN_REA/ibm-lsp, LN_REA/odp-map, LN_REA/odp-safesync. Each has its own docs/herdr-orchestrace.md, scripts/agent.sh (copy of 2026-11-12) and full prompts/coder.md/tester.md that may hold repo-specific rules. Per repo, only when the user says so: extract specifics into prompts/<role>.local.md, then replace agent.sh and the doc with the thin wrapper and a reference like anon and spai. Until then the global CLAUDE.md tells orchestrators to follow the repo's own copies. :workflow:later:
