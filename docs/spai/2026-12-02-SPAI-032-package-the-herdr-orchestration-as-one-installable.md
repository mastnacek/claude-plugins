---
type: Idea
title: "Package the herdr orchestration as one installable plugin"
timestamp: 2026-12-02 10:59:42
status: idea
source: claude-code
tags: [orchestration, plugin]
facets:
  project: claude
  project_path: D:/01_programovani/claude
spai_symbol: '?'
lang: en
title_cs: "Zabalit orchestraci herdr jako jeden instalovatelný plugin"
---

# SPAI-032: Package the herdr orchestration as one installable plugin

? Package the herdr orchestration as one installable plugin @claude :orchestration:plugin:

Today the orchestration is loose files in this repo (docs/herdr-orchestrace.md, scripts/agent.sh, scripts/kolega*.sh, kolega-read.py, prompts/*.md, .claude/hooks/*.sh) plus ~/.claude/CLAUDE.md and the herdr and spai skills. Everything points at fixed paths D:/01_programovani/claude/...; 8 other repos copied the files and drifted (SPAI-031).

Idea: one plugin in this marketplace with the scripts, hooks, role prompts and the procedure as a skill. Install once, works in every repo; SPAI-031 then mostly means deleting the old copies.

## To decide
- [ ] What stays outside (herdr plugins herdr-kolega, herdr-spai, sidebar; cc-agent-watchdog, cc-prompt-translate, cc-data-anonymizer)
- [ ] How the plugin finds its own scripts instead of fixed paths (CLAUDE_PLUGIN_ROOT)
- [ ] Hooks that must apply only to agents (CC_ROLE) vs. the orchestrator

## Log
- 2026-12-02 11:00 (spai) Requirement (user, 2026-12-02): must be portable so colleagues can install and use it later. Remove personal and machine bits: fixed paths (D:/01_programovani, C:/Users/jaroslav, spai.exe, herdr-kolega.exe), the Mistr address and translation setup (stay personal), home backlog path; list dependencies (herdr, spai, python, git bash on Windows); install guide for a new user.
- 2026-12-02 11:28 (spai) Requirements (user, 2026-12-02): (1) audit our herdr usage against everything herdr offers; (2) add a mode without herdr where each agent runs in its own real terminal window (wt on Windows, default terminal on Linux), user arranges windows; (3) both modes behave as alike as possible: same commands, roles, hooks, reports, SPAI tasks; only the backend differs; (4) always deterministically correct: state and messages come from hooks and files, never from screen scraping or timing guesses; atomic file writes with sequence numbers and acknowledgements; waits on explicit events with timeouts and a clear error; rules enforced by hooks, not prompts; one shared contract test suite run against both backends.
- 2026-12-02 11:41 (spai) Test 2026-12-02 (Windows Terminal window, claude 2.1.334): (a) a session started from inside a Claude session inherits CLAUDE_CODE_* markers (CLAUDE_CODE_CHILD_SESSION, _SESSION_ID, _MESSAGING_SOCKET ...): transcript saving is off and it never registers; the launcher must remove all CLAUDE_CODE_* vars first. (b) Clean start registers right away (claude agents --json: name, sessionId, status idle/busy). (c) SendMessage to the window session and its SendMessage reply both work (3 of 3, in order). (d) notify_when_idle notice did not reach the orchestrator: the peer runs in a different permission class (prompting vs auto), so the notice goes to the user; same class needed, or use hook state files. (e) BLOCKED not observed: auto mode approved Write and curl. State for BLOCKED/DONE: keep agent-notify hook, write a state file instead of herdr agent prompt.
- 2026-12-02 11:41 (spai) Correction to test (d): the notify_when_idle notice DID reach the orchestrator, just later than the reply message (idle at 11:40, delivered after my report). Idle notice works across permission classes here; it is one-shot, so subscribe again with every task message.
- 2026-12-02 11:49 (spai) Token test 2026-12-02, same tiny task on Haiku. Agent side, A herdr (agent prompt + read screen): 2 model calls, cache_read 109773, cache_write 44197, output 151 (~67k input-token equivalents). B messages (SendMessage task, agent replies by SendMessage): 4 calls (extra ToolSearch for the deferred SendMessage + the send), cache_read 232941, cache_write 47575, output 962 (~88k equiv, +31%). Fixed overhead ~20k equiv per reply, small on real tasks. Orchestrator side B is smaller: ~1.3k chars (send result + reply + idle notice) vs ~3k chars of screen text in A, and A needs re-reads when the answer scrolled. Option B2: agent does not reply by SendMessage; orchestrator uses idle notice + last assistant text from the transcript -> agent cost equals A. Baseline context per call ~77k tokens (plugins, skills, MCP) dominates both.
- 2026-12-02 11:58 (spai) Test 2026-12-02 part 2: (1) BLOCKED is deterministic: claude agents --json status "waiting" (distinct from idle/busy) and the Notification hook fires with notification_type permission_prompt; no idle notice while waiting. (2) Order: 5 messages sent back to back arrived 1,2,3,4,5 (transcript timestamps). (3) Trust dialog: a session in an untrusted folder does not register and cannot be confirmed remotely in a plain window; a NEW subfolder of an already trusted folder (the repo) starts with no dialog and registers. So worktrees must live inside a trusted folder.
- 2026-12-02 12:02 (spai) Decision (user, 2026-12-02): agent worktrees live inside the repo at .claude/worktrees/<task> (Claude Code convention; verify exact path of claude --worktree before the design), in both modes. Reason: a subfolder of a trusted repo starts with no trust dialog (tested), no global trust of a parent folder, works for colleagues after clone. Follow-ups: add .claude/worktrees/ to .gitignore; exclude it from rg, tests, tsc and the IDE; cleanup order unchanged.
- 2026-12-02 12:32 (spai) Direction chosen (user, 2026-12-02): new app Velin (D:/01_programovani/velin), Java 25 + SWT full port of the Designer agent window, later maybe egui. Velin owns all agent processes (claude -p stream-json) and gives the orchestrator a velin agent CLI. Backlog: SPAI-001..007 @velin.
