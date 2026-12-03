---
type: Todo
title: "cc-prompt-translate: translate the text of prompts that carry images (images pass unchanged)"
timestamp: 2026-12-03 12:25:55
status: done
source: spai
tags: [cc-prompt-translate, agent, coder]
facets:
  project: claude
  project_path: D:/01_programovani/claude
spai_symbol: 'x'
lang: en
title_cs: "cc-prompt-translate: přeložte text promptů, které obsahují obrázky (obrázky zůstávají beze změny)"
done_evidence: "merged, pushed, installed 0.9.7; live claude -p: Czech text + PNG -> model got English text and saw the image (blue)"
---

# SPAI-036: cc-prompt-translate: translate the text of prompts that carry images (images pass unchanged)

x cc-prompt-translate: translate the text of prompts that carry images (images pass unchanged) @claude :cc-prompt-translate:agent:coder:

## Log
- 2026-12-03 12:26 (spai) Agent brief (:agent:coder:), orchestrator 2026-12-03. User: a prompt with an image must be translated too; the user writes the details to the picture in the text.
  WORKDIR=D:/01_programovani/claude/.claude/worktrees/spai-036 (branch agent/spai-036)
  ALLOWED_PATHS=WORKDIR/plugins/cc-prompt-translate only
  HARD_CONSTRAINTS=no git commit/push; never run a live claude -p and never write spai (orchestrator does both); no paid translation calls in tests (mock); edit files only with Edit/Write
  CAUSE=features/prompt-to-english/register.tsx: `if (e.attachments?.some((a) => a.type === "image")) return next(e);` skips the whole prompt.

  1) Translate e.text as for any prompt and pass the attachments on unchanged (next({ ...e, text: english }) keeps e.attachments). Check in the claude-code types (prompt.submit) that a text rewrite with image attachments is allowed and the images stay; check command-arguments and the UserMessage frame for the same image skip.
  2) pending is set as usual, so the answer is translated back.
  3) Tests: prompt with an image attachment -> text translated, attachments unchanged; text-only and English-with-image behave as before. README/CLAUDE.md of the slice, CHANGELOG, version bump (patch).
  GATE=claude plugin test <plugin folder> green, claude plugin validate <plugin folder> clean, tsc -p <plugin folder> clean (copy D:/01_programovani/claude/plugins/cc-prompt-translate/.claude-plugin/types into the worktree if missing; gitignored).
  Orchestrator steps after DONE: live claude -p run with an image attachment.
  Report: changed files, gate output. Commit proposal: fix(cc-prompt-translate): prompts with images are translated too
- 2026-12-03 12:30 (spai) done: merged, pushed, installed 0.9.7; live claude -p: Czech text + PNG -> model got English text and saw the image (blue)
