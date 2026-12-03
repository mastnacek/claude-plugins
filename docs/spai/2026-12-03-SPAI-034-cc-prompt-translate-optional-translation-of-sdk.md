---
type: Todo
title: "cc-prompt-translate: optional translation of SDK prompts (origin sdk), so Velín sessions (claude -p stream-json) get translated"
timestamp: 2026-12-03 09:55:08
status: done
source: spai
tags: [cc-prompt-translate, velin, agent, coder]
facets:
  project: claude
  project_path: D:/01_programovani/claude
spai_symbol: 'x'
lang: en
title_cs: "cc-prompt-translate: optional translation of SDK prompts (origin sdk), so Velín sessions (claude -p stream-json) get translated"
done_evidence: "merged 34b02a0, pushed, installed 0.9.6; translateSdk on --global; live claude -p stream-json test translated the prompt"
---

# SPAI-034: cc-prompt-translate: optional translation of SDK prompts (origin sdk), so Velín sessions (claude -p stream-json) get translated

x cc-prompt-translate: optional translation of SDK prompts (origin sdk), so Velín sessions (claude -p stream-json) get translated @claude :cc-prompt-translate:velin:agent:coder:

## Původní znění

cc-prompt-translate: optional translation of SDK prompts (origin sdk), so Velín sessions (claude -p stream-json) get translated

## Log
- 2026-12-03 09:55 (spai) Agent brief (:agent:coder:), orchestrator 2026-12-03.
  WORKDIR=D:/01_programovani/claude/.claude/worktrees/spai-034 (branch agent/spai-034)
  ALLOWED_PATHS=WORKDIR/plugins/cc-prompt-translate only
  HARD_CONSTRAINTS=no git commit/push; do not touch the installed copy in ~/.claude/plugins; no paid translation calls (tests mock the model); edit files only with Edit/Write
  CAUSE=features/prompt-to-english/register.tsx skips every prompt whose e.origin.kind is not composer/bridge; Velin runs claude -p stream-json, so its prompts arrive as origin kind 'sdk' and are never translated.

  1) Add a config option (e.g. translateSdk, default OFF so current behaviour is unchanged) that also accepts origin kind 'sdk' in prompt-to-english. Wire it like the other options (config defaults, settings command, README/CLAUDE.md notes, CHANGELOG, version bump).
  2) Check the other slices that filter on origin (answer-to-target, command-arguments, indicator ...) and say whether they need the same option; change only what the SDK path needs.
  3) Tests: sdk prompt with option off -> passed through untranslated; option on -> translated (mocked translate); composer behaviour unchanged.
  GATE=the plugin's own test suite green (claude plugin test <plugin folder>), claude plugin validate <plugin folder> clean, tsc -p <plugin folder> clean.
  Report: changed files, gate output, and the exact settings to enable the option for a single run.
- 2026-12-03 09:56 (spai) Kolega insight SPAI-025 @jaroslav reports the same problem; close it together with this one.
- 2026-12-03 10:00 (spai) Agent brief (:agent:tester:), orchestrator 2026-12-03. Live check of the coder's change, nothing to edit in the repo.
  PLUGIN=D:/01_programovani/claude/.claude/worktrees/spai-034/plugins/cc-prompt-translate (v0.9.6, option translateSdk)
  SCRATCH=a new empty folder under $env:TEMP (create it yourself); every test run uses it as cwd
  HARD_CONSTRAINTS=read only in the repo; do not touch ~/.claude/plugins, ~/.claude/settings.json or the global prompt-translate config (no --global, no /prompt-translate in an interactive session); no Velin; at most 4 claude -p runs (each pays one small translation)

  1) In SCRATCH write .claude/prompt-translate.json = {"translateSdk": true}.
  2) Run claude -p --input-format stream-json --output-format stream-json --verbose --debug --plugin-dir PLUGIN, with the installed copy disabled for this run only (--settings '{"enabledPlugins":{"cc-prompt-translate@mastnacek":false}}'; if that flag does not disable it, say so and find another per-run way, never edit global files). Send one user message: "Zopakuj doslova moji zpravu, nic jineho: dnes je krasny den a kocka spi na okne". Expected: the model answer is English (it received the English translation); debug log shows the plugin loaded and the translation.
  3) Same run without the config file (option off) -> the answer stays Czech.
  4) Confirm the installed plugin was not loaded twice (debug log).
  Report: commands, the answer of each run, the relevant debug lines, PASS/FAIL per step.
- 2026-12-03 10:01 (spai) Live test by orchestrator (hook allows claude -p only to it): translateSdk on -> model got 'today is a beautiful day and the cat is sleeping on the window' (English); off -> Czech unchanged; debug log: installed copy disabled, --plugin-dir copy overrides it, loaded once. tsc green (generated types copied, gitignored). PASS, waiting for the user's go to merge.
- 2026-12-03 10:12 (spai) done: merged 34b02a0, pushed, installed 0.9.6; translateSdk on --global; live claude -p stream-json test translated the prompt
