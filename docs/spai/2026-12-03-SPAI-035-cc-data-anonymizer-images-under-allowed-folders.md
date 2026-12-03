---
type: Todo
title: "cc-data-anonymizer: images under allowed folders (default the Claude scratchpad, plus option imageAllow) pass Read without the consent dialog, so agents can view their own smoke snapshots"
timestamp: 2026-12-03 10:36:58
status: done
source: spai
tags: [cc-data-anonymizer, agent, coder]
facets:
  project: claude
  project_path: D:/01_programovani/claude
spai_symbol: 'x'
lang: en
title_cs: "cc-data-anonymizer: obrázky ve povolených složkách (standardně Claude scratchpad, plus volba imageAllow) projdou čtením bez dialogu se souhlasem, takže agenti mohou prohlížet své vlastní smoke snímky"
done_evidence: "merged 7eb9804, pushed, installed 0.10.0; live claude -p: scratchpad png READ OK, png elsewhere DENIED"
---

# SPAI-035: cc-data-anonymizer: images under allowed folders (default the Claude scratchpad, plus option imageAllow) pass Read without the consent dialog, so agents can view their own smoke snapshots

x cc-data-anonymizer: images under allowed folders (default the Claude scratchpad, plus option imageAllow) pass Read without the consent dialog, so agents can view their own smoke snapshots @claude :cc-data-anonymizer:agent:coder:

## Log
- 2026-12-03 10:37 (spai) Agent brief (:agent:coder:), orchestrator 2026-12-03. User approved: images a session itself produced (smoke snapshots) may reach the model.
  WORKDIR=D:/01_programovani/claude/.claude/worktrees/spai-035 (branch agent/spai-035)
  ALLOWED_PATHS=WORKDIR/plugins/cc-data-anonymizer only
  HARD_CONSTRAINTS=no git commit/push; do not touch the installed copy in ~/.claude/plugins; never run a live claude -p and never write spai (orchestrator does both); edit files only with Edit/Write
  CAUSE=features/media-guard/register.ts denies every image Read in agent sessions (CC_ROLE) and -p runs; coders and the orchestrator cannot view the smoke snapshots their tasks produce (kolega insight SPAI-023 @jaroslav).

  1) Images under allowed folders pass media-guard without the dialog (like isAgentState). Allowed by default: the Claude Code scratchpad/temp area, i.e. <system temp>/claude/ (on Windows %TEMP%\claude\, on Linux /tmp/claude-*/ or $TMPDIR/claude...; check what Claude Code really uses, e.g. the scratchpad path in a session). Plus a new userConfig option imageAllow: comma-separated absolute folder prefixes (env vars like %TEMP% / $TMPDIR and ~ expanded), default "".
  2) Matching is on the normalized absolute path (slashes, case-insensitive on Windows), prefix of a whole folder (C:/tmpx must not match C:/tmp), and resolves .. so a path cannot escape the folder. PDFs keep their current text-masking path unchanged.
  3) Tests: default scratchpad image allowed in an agent session; image under an imageAllow folder allowed; image elsewhere still denied/asked as today; ../ escape and prefix-lookalike denied. README, media-guard/CLAUDE.md, CHANGELOG, version bump.
  GATE=claude plugin test <plugin folder> green, claude plugin validate <plugin folder> clean, tsc -p <plugin folder> clean (generated types: copy D:/01_programovani/claude/plugins/cc-data-anonymizer/.claude-plugin/types into the worktree if missing; it is gitignored).
  Report: changed files, gate output, the default allowed folder per OS. Commit proposal: feat(cc-data-anonymizer): images in the scratchpad and imageAllow folders pass without consent
- 2026-12-03 10:41 (spai) done: merged 7eb9804, pushed, installed 0.10.0; live claude -p: scratchpad png READ OK, png elsewhere DENIED
