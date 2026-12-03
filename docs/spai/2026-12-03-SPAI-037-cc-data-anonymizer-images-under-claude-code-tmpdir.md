---
type: Todo
title: "cc-data-anonymizer: images under CLAUDE_CODE_TMPDIR pass like the default scratchpad"
timestamp: 2026-12-03 12:41:53
status: done
source: spai
tags: [cc-data-anonymizer, agent, coder]
facets:
  project: claude
  project_path: D:/01_programovani/claude
spai_symbol: 'x'
lang: en
title_cs: "cc-data-anonymizer: obrázky pod CLAUDE_CODE_TMPDIR procházejí stejně jako výchozí scratchpad"
done_evidence: "merged, pushed, installed; live claude -p with CLAUDE_CODE_TMPDIR: image under it READ OK"
---

# SPAI-037: cc-data-anonymizer: images under CLAUDE_CODE_TMPDIR pass like the default scratchpad

x cc-data-anonymizer: images under CLAUDE_CODE_TMPDIR pass like the default scratchpad @claude :cc-data-anonymizer:agent:coder:

## Log
- 2026-12-03 12:42 (spai) Agent brief (:agent:coder:), orchestrator 2026-12-03. Velin will start every session with CLAUDE_CODE_TMPDIR=<cwd>/.claude/tmp (claude puts its scratchpad there).
  WORKDIR=D:/01_programovani/claude/.claude/worktrees/spai-037 (branch agent/spai-037)
  ALLOWED_PATHS=WORKDIR/plugins/cc-data-anonymizer only
  HARD_CONSTRAINTS=no git commit/push; never run a live claude -p and never write spai; edit files only with Edit/Write
  1) media-guard: images under the folder named by CLAUDE_CODE_TMPDIR (read through $.env.get with its literal name) pass without the dialog, like <tmp>/claude/ today (isAllowedImage in shared/paths.ts). Same whole-folder and .. rules.
  2) Tests: an image under CLAUDE_CODE_TMPDIR passes; a lookalike folder and a .. escape do not; unset variable changes nothing. README, media-guard/CLAUDE.md, CHANGELOG, patch version bump.
  GATE=claude plugin test <plugin folder> green, claude plugin validate <plugin folder> clean, tsc (the generated .claude-plugin/types are already copied into your worktree by the orchestrator; if missing, point a tsconfig in WORKDIR/.claude/tmp at D:/01_programovani/claude/plugins/cc-data-anonymizer/.claude-plugin/types).
  Report: changed files, gate output. Commit proposal: feat(cc-data-anonymizer): images under CLAUDE_CODE_TMPDIR pass without consent
- 2026-12-03 12:44 (spai) done: merged, pushed, installed; live claude -p with CLAUDE_CODE_TMPDIR: image under it READ OK
