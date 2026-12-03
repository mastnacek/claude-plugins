// The pipeline end to end with OpenRouter answered from memory: a Czech prompt
// leaves as English with the hidden note, the final answer is translated back
// and drawn in place of the English, and the original prompt is drawn above.

import type { Engine, TestBody } from "claude-code/testing";
import { expect, mock, test } from "claude-code/testing";

const CZ_PROMPT = "oprav prosím chybu v src/app.ts, nefunguje přihlášení";
const EN_PROMPT = "Please fix the bug in src/app.ts, login does not work.";
const EN_ANSWER = "I fixed the login bug in src/app.ts.";
const CZ_ANSWER = "Opravil jsem chybu přihlášení v src/app.ts.";

import type { On } from "claude-code";

// The module has no Node/DOM typings and the engine's mock clock does not drive
// the real background awaits polled below, so declare the one global used.
declare function setTimeout(handler: (value: unknown) => void, ms: number): unknown;

/** What the engine does beneath the plugins, for the events these tests raise. */
function engineBottom(on: On) {
	on("prompt.submit", (_$, e) => ({ text: e.text, context: e.context }));
	on("turn.complete", (_$, e) => ({ text: e.answer }));
	on("ui.log", () => ({ value: undefined }));
	on("ui.toast", () => ({ value: undefined }));
	on("ui.status", () => ({ value: undefined }));
	on("ui.invalidate", () => ({ value: undefined }));
	on("session.id", () => ({ value: "session-1" }));
}

function reply(content: string) {
	return {
		status: 200,
		ok: true,
		headers: {},
		text: JSON.stringify({
			choices: [{ message: { content }, finish_reason: "stop" }],
			usage: { prompt_tokens: 100, completion_tokens: 20, total_tokens: 120, cost: 0.0001 },
		}),
	};
}

test("prompt → EN, answer → CZ, both drawn", async ($, on) => {
	mock.store(on);
	engineBottom(on);
	mock.env(on, { OPENROUTER_API_KEY: "test-key" });
	const clock = mock.clock(on);
	const requests: Array<{ model: string; user: string; system: string }> = [];
	let drawnAnswer = "";
	let tail: string | undefined;
	on("ui.render", { component: "PromptHint" }, async (_$, e, next) => {
		tail = e.props.tail;
		return next(e);
	});
	on("ui.render", { component: "AssistantMessage" }, async (_$, e, next) => {
		drawnAnswer = e.props.text;
		return next(e);
	});

	on("http.fetch", async (_$, e) => {
		if (e.url.includes("chat/completions")) {
			const body = JSON.parse(String(e.init?.body)) as { model: string; messages: Array<{ content: string }> };
			const system = body.messages[0]?.content ?? "";
			const user = body.messages[1]?.content ?? "";
			requests.push({ model: body.model, user, system });
			// Placeholders pass through untouched, as a well-behaved model leaves them.
			const placeholder = /__PI_PROMPT_TRANSLATE_PROTECTED_\d+__/.exec(user)?.[0];
			if (system.includes("to Czech")) return { value: reply(placeholder ? CZ_ANSWER.replace("src/app.ts", placeholder) : CZ_ANSWER) };
			return { value: reply(placeholder ? EN_PROMPT.replace("src/app.ts", placeholder) : EN_PROMPT) };
		}
		if (e.url.includes("/credits")) {
			return { value: { status: 200, ok: true, headers: {}, text: JSON.stringify({ data: { total_credits: 10, total_usage: 8 } }) } };
		}
		if (e.url.includes("cnb.cz")) {
			return { value: { status: 200, ok: true, headers: {}, text: JSON.stringify({ rates: [{ currencyCode: "USD", amount: 1, rate: 23 }] }) } };
		}
		return { value: { status: 404, ok: false, headers: {}, text: "{}" } };
	});

	const submitted = await $.prompt.submit({ text: CZ_PROMPT, origin: { kind: "composer" }, wait: false });
	expect(submitted.text).toBe(EN_PROMPT);
	expect(submitted.context?.some((c) => c.includes("[prompt-translate]")) ?? false, "no English note by default").toBe(false);
	expect(requests[0]?.model).toBe("google/gemini-3.1-flash-lite");
	expect(requests[0]?.system, "boost is the default level").toContain("lightly edit it into a clear prompt");

	await $.turn.complete({ answer: EN_ANSWER, durationMs: 10, isAborted: false, turnId: "t1", reason: "answer" });
	await clock.advance(10);
	// The background translation runs on its own; give its awaits a moment.
	for (let i = 0; i < 50 && requests.length < 2; i++) await new Promise((r) => setTimeout(r, 10));
	for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 5));
	expect(requests).toHaveLength(2);

	const answer = await $.ui.mount({
		plugin: "cc-prompt-translate",
		surface: "terminal",
		component: "AssistantMessage",
		props: { text: EN_ANSWER, isFirstOfReply: true },
	});
	void answer;
	// The props the engine is handed to draw, after the mod rewrote them.
	expect(drawnAnswer, "answer drawn in Czech").toBe(CZ_ANSWER);

	const user = await $.ui.mount({
		plugin: "cc-prompt-translate",
		surface: "terminal",
		component: "UserMessage",
		props: { text: EN_PROMPT, origin: { kind: "composer" }, isExpanded: true },
	});
	expect(await user.find({ type: "Text", text: /nefunguje přihlášení/ }), "original drawn").toBeDefined();
	expect(await user.find({ type: "Text", text: /login does not work/ }), "translation drawn in the same frame").toBeDefined();
	expect(await user.find({ type: "Text", text: /Kč|\$0\./ }), "no cost in the frame").toBeUndefined();

	// The indicator: it goes into the hint's tail ($2 left → "46 Kč", not critical).
	for (const surface of ["terminal", "desktop"] as const) {
		tail = undefined;
		await $.ui.mount({
			plugin: "cc-prompt-translate",
			surface,
			component: "PromptHint",
			props: { isDraft: false, isWorking: false, hint: "? for shortcuts", tail: "[other]" },
		});
		expect(tail, `tail on ${surface}`).toBe("[other] [🇬🇧 46 Kč]");
	}
});

test("an English prompt passes through untranslated", async ($, on) => {
	mock.store(on);
	engineBottom(on);
	mock.env(on, { OPENROUTER_API_KEY: "test-key" });
	let calls = 0;
	on("http.fetch", async () => {
		calls++;
		return { value: { status: 500, ok: false, headers: {}, text: "{}" } };
	});
	const submitted = await $.prompt.submit({
		text: "Please refactor the parser and add tests.",
		origin: { kind: "composer" },
		wait: false,
	});
	expect(submitted.text).toBe("Please refactor the parser and add tests.");
	expect(calls).toBe(0);
});

test("a failed translation sends the original prompt", async ($, on) => {
	mock.store(on);
	engineBottom(on);
	mock.env(on, { OPENROUTER_API_KEY: "test-key" });
	const clock = mock.clock(on);
	on("http.fetch", async () => ({ value: { status: 400, ok: false, headers: {}, text: JSON.stringify({ error: { message: "bad" } }) } }));
	const pending = $.prompt.submit({ text: CZ_PROMPT, origin: { kind: "composer" }, wait: false });
	await clock.advance(2000);
	const submitted = await pending;
	expect(submitted.text).toBe(CZ_PROMPT);
});

test("a translation rejected as too short still counts its cost", async ($, on) => {
	mock.store(on);
	engineBottom(on);
	mock.env(on, { OPENROUTER_API_KEY: "test-key" });
	const clock = mock.clock(on);
	// The test engine keeps no $.state: an in-memory one, so the cost written can be read back.
	const state = new Map<string, { value: unknown; version: number }>();
	const name = (e: { plugin: string; key: string }) => `${e.plugin}:${e.key}`;
	on("state.get", (_$, e) => ({ value: state.get(name(e)) ?? { value: undefined, version: 0 } }));
	on("state.set", (_$, e) => {
		const version = (state.get(name(e))?.version ?? 0) + 1;
		state.set(name(e), { value: (e as { value: unknown }).value, version });
		return { value: { isSet: true as const, version } };
	});
	let calls = 0;
	on("http.fetch", async (_$, e) => {
		if (e.url.includes("chat/completions")) {
			calls += 1;
			return { value: reply("Fix it.") };
		}
		return { value: { status: 200, ok: true, headers: {}, text: JSON.stringify({ data: { total_credits: 10, total_usage: 8 } }) } };
	});
	const long = `${CZ_PROMPT}. ${"Přihlášení selže po zadání hesla, formulář se vyprázdní a nic se nestane. ".repeat(6)}`;
	const pending = $.prompt.submit({ text: long, origin: { kind: "composer" }, wait: false });
	await clock.advance(2000);
	const submitted = await pending;
	expect(submitted.text, "the original goes out").toBe(long);
	expect(calls, "at least one paid call").toBeGreaterThan(0);
	const cost = Number(state.get("cc-prompt-translate:sessionCostUsd")?.value ?? 0);
	expect(Math.round(cost * 1e6), "the paid calls are counted (micro-USD)").toBe(calls * 100);
});

/** The engine hands the plugin `X:` paths on Windows; the files are kept under POSIX keys. */
const norm = (p: string): string => p.replace(/\\/g, "/").replace(/^[A-Za-z]:/, "");

/** Runs two prompts with the log on under `env`; returns the log files written (POSIX keys). */
async function loggedFiles($: Parameters<TestBody>[0], on: On, env: Record<string, string>): Promise<Map<string, string>> {
	mock.store(on, { config: { log: true } });
	engineBottom(on);
	mock.env(on, { OPENROUTER_API_KEY: "test-key", ...env });
	mock.clock(on);
	const files = new Map<string, string>();
	on("fs.exists", (_$, e) => ({ value: files.has(norm(e.path)) }));
	on("fs.read", (_$, e) => ({ value: files.get(norm(e.path)) ?? "" }));
	on("fs.write", (_$, e) => {
		files.set(norm(e.path), e.text);
		return { value: undefined };
	});
	on("session.cwd", () => ({ value: "/work" }));
	on("session.start", (_$, e) => ({ cwd: e.cwd }));
	on("command.register", () => ({ value: { command: "prompt-translate" } }));
	on("http.fetch", async (_$, e) =>
		e.url.includes("chat/completions")
			? { value: reply(EN_PROMPT) }
			: { value: { status: 404, ok: false, headers: {}, text: "{}" } },
	);

	await $.session.start({ cwd: "/work", surface: "terminal", isInteractive: true });
	await $.prompt.submit({ text: CZ_PROMPT, origin: { kind: "composer" }, wait: false });
	await $.prompt.submit({ text: "Please add tests for the parser.", origin: { kind: "composer" }, wait: false });
	for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 5));
	return files;
}

test("with log on, each prompt leaves its lines in the day's log", async ($, on) => {
	const files = await loggedFiles($, on, { HOME: "/home/t" });
	const log = [...files].find(([path]) => path.startsWith("/home/t/.claude/prompt-translate/log/"));
	expect(log?.[0]).toMatch(/\/\d{4}-\d{2}-\d{2}\.jsonl$/);
	const lines = (log?.[1] ?? "").trim().split("\n").map((l) => JSON.parse(l) as Record<string, unknown>);

	// Czech with diacritics: translated; its text is not kept (diacritics decide reliably).
	expect(lines[0]).toMatchObject({ kind: "detect", reason: "diacritics", skipped: false });
	expect(lines[0]?.text).toBeUndefined();
	expect(lines[1]).toMatchObject({ kind: "translation", purpose: "prompt", boost: "boost", think: "low", retries: [], appended: 0 });
	expect(typeof lines[1]?.ms).toBe("number");
	// ASCII English: skipped, its text kept so a wrong skip can be judged.
	expect(lines[2]).toMatchObject({ kind: "detect", reason: "english_detected", skipped: true, text: "Please add tests for the parser." });
	expect(lines).toHaveLength(3);
});

test("an answer already in Czech is not sent for translation", async ($, on) => {
	mock.store(on);
	engineBottom(on);
	mock.env(on, { OPENROUTER_API_KEY: "test-key" });
	const clock = mock.clock(on);
	let chatCalls = 0;
	on("http.fetch", async (_$, e) => {
		if (e.url.includes("chat/completions")) {
			chatCalls++;
			return { value: reply(EN_PROMPT) };
		}
		return { value: { status: 404, ok: false, headers: {}, text: "{}" } };
	});

	await $.prompt.submit({ text: CZ_PROMPT, origin: { kind: "composer" }, wait: false });
	expect(chatCalls, "the prompt was translated").toBe(1);
	await $.turn.complete({ answer: CZ_ANSWER + " Přihlášení teď funguje správně.", durationMs: 10, isAborted: false, turnId: "t1", reason: "answer" });
	await clock.advance(10);
	for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 5));
	expect(chatCalls, "no second call for an answer already in Czech").toBe(1);
});

/** A session with `config` stored, OpenRouter answered from memory; returns the chat calls made so far. */
async function answerSession($: Parameters<TestBody>[0], on: On, config: Record<string, unknown>) {
	mock.store(on, { config });
	engineBottom(on);
	mock.env(on, { OPENROUTER_API_KEY: "test-key" });
	const clock = mock.clock(on);
	const calls: string[] = [];
	let drawn = "";
	on("fs.exists", () => ({ value: false }));
	on("session.cwd", () => ({ value: "/work" }));
	on("session.start", (_$, e) => ({ cwd: e.cwd }));
	on("command.register", () => ({ value: { command: "prompt-translate" } }));
	on("ui.render", { component: "AssistantMessage" }, async (_$, e, next) => {
		drawn = e.props.text;
		return next(e);
	});
	on("http.fetch", async (_$, e) => {
		if (!e.url.includes("chat/completions")) return { value: { status: 404, ok: false, headers: {}, text: "{}" } };
		const body = JSON.parse(String(e.init?.body)) as { messages: Array<{ content: string }> };
		const system = body.messages[0]?.content ?? "";
		calls.push(system.includes("to Czech") ? "answer" : "prompt");
		return { value: reply(system.includes("to Czech") ? CZ_ANSWER : EN_PROMPT) };
	});
	await $.session.start({ cwd: "/work", surface: "terminal", isInteractive: true });
	const finish = async (answer: string) => {
		await $.turn.complete({ answer, durationMs: 10, isAborted: false, turnId: "t", reason: "answer" });
		await clock.advance(10);
		for (let i = 0; i < 40; i++) await new Promise((r) => setTimeout(r, 5));
	};
	const draw = async (text: string) => {
		await $.ui.mount({ plugin: "cc-prompt-translate", surface: "terminal", component: "AssistantMessage", props: { text, isFirstOfReply: true } });
		return drawn;
	};
	const badge = async (text: string) => {
		const mounted = await $.ui.mount({ plugin: "cc-prompt-translate", surface: "terminal", component: "AssistantMessage", props: { text, isFirstOfReply: true } });
		return mounted.find({ type: "Text", text: /Přeloženo/ } as never);
	};
	return { calls, finish, draw, badge };
}

test("a translated answer is drawn under the coloured badge; an English one without it", async ($, on) => {
	const s = await answerSession($, on, {});
	await s.finish(EN_ANSWER);
	const found = (await s.badge(EN_ANSWER)) as { props?: Record<string, unknown> } | undefined;
	expect(found, "badge drawn").toBeDefined();
	expect(found?.props?.inverse, "badge is a coloured block").toBe(true);
	expect(await s.badge("Something untranslated."), "no badge without a translation").toBeUndefined();
});

test("a turn no prompt started (background-task notification): the answer is translated and drawn", async ($, on) => {
	const s = await answerSession($, on, {});
	await s.finish(EN_ANSWER);
	expect(s.calls, "no prompt call, one answer call").toEqual(["answer"]);
	expect(await s.draw(EN_ANSWER), "drawn in Czech").toBe(CZ_ANSWER);
});

test("a turn no prompt started: translateResponses off leaves the answer English", async ($, on) => {
	const s = await answerSession($, on, { translateResponses: false });
	await s.finish(EN_ANSWER);
	expect(s.calls).toEqual([]);
	expect(await s.draw(EN_ANSWER)).toBe(EN_ANSWER);
});

test("a turn with a pending prompt and translateResponses off is not translated", async ($, on) => {
	const s = await answerSession($, on, { translateResponses: false });
	await $.prompt.submit({ text: CZ_PROMPT, origin: { kind: "composer" }, wait: false });
	expect(s.calls, "the prompt was translated").toEqual(["prompt"]);
	await s.finish(EN_ANSWER);
	expect(s.calls, "the answer was not").toEqual(["prompt"]);
	expect(await s.draw(EN_ANSWER)).toBe(EN_ANSWER);
});

test("a turn no prompt started: an answer already in Czech is not translated", async ($, on) => {
	const s = await answerSession($, on, {});
	await s.finish(CZ_ANSWER + " Přihlášení teď funguje správně.");
	expect(s.calls).toEqual([]);
});

test("a turn no prompt started: an answer with a translation is not sent again", async ($, on) => {
	const s = await answerSession($, on, {});
	await s.finish(EN_ANSWER);
	await s.finish(EN_ANSWER);
	expect(s.calls, "one call for two turns ending in the same answer").toEqual(["answer"]);
});

test("log folder: without HOME it is under USERPROFILE", async ($, on) => {
	const files = await loggedFiles($, on, { HOME: "", USERPROFILE: "C:/Users/u" });
	expect([...files.keys()].some((p) => p.startsWith("/Users/u/.claude/prompt-translate/log/"))).toBe(true);
});

test("log folder: CLAUDE_CONFIG_DIR wins", async ($, on) => {
	const files = await loggedFiles($, on, { HOME: "/home/t", CLAUDE_CONFIG_DIR: "/cfg" });
	expect([...files.keys()].some((p) => p.startsWith("/cfg/prompt-translate/log/"))).toBe(true);
	expect([...files.keys()].some((p) => p.startsWith("/home/t/"))).toBe(false);
});

test("log folder: no home at all, no log and no failure", async ($, on) => {
	const files = await loggedFiles($, on, { HOME: "" });
	expect(files.size).toBe(0);
});

async function keyUsedWith($: Parameters<TestBody>[0], on: On, env: Record<string, string>, auth: Record<string, string>): Promise<string | undefined> {
	mock.store(on);
	engineBottom(on);
	mock.env(on, env);
	mock.clock(on);
	on("fs.exists", (_$, e) => ({ value: norm(e.path) in auth }));
	on("fs.read", (_$, e) => ({ value: auth[norm(e.path)] ?? "" }));
	let bearer: string | undefined;
	on("http.fetch", async (_$, e) => {
		if (e.url.includes("chat/completions")) {
			bearer = (e.init?.headers as Record<string, string> | undefined)?.Authorization;
			return { value: reply(EN_PROMPT) };
		}
		return { value: { status: 404, ok: false, headers: {}, text: "{}" } };
	});
	await $.prompt.submit({ text: CZ_PROMPT, origin: { kind: "composer" }, wait: false });
	for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 5));
	return bearer;
}

const PI_AUTH = JSON.stringify({ openrouter: { type: "api_key", key: "pi-key" } });

test("pi's key: found under HOME", async ($, on) => {
	expect(await keyUsedWith($, on, { HOME: "/home/t" }, { "/home/t/.pi/agent/auth.json": PI_AUTH })).toBe("Bearer pi-key");
});

test("pi's key: found under USERPROFILE when HOME is missing", async ($, on) => {
	expect(await keyUsedWith($, on, { USERPROFILE: "C:/Users/u" }, { "/Users/u/.pi/agent/auth.json": PI_AUTH })).toBe("Bearer pi-key");
});

test("pi's key: no home, no key, the prompt goes on untranslated", async ($, on) => {
	expect(await keyUsedWith($, on, {}, { "/Users/u/.pi/agent/auth.json": PI_AUTH })).toBeUndefined();
});

/** A session with `skipPatterns` stored and the log on; returns the chat calls made and the log lines written. */
async function skipSession($: Parameters<TestBody>[0], on: On, skipPatterns: string[], extra: Record<string, unknown> = {}) {
	mock.store(on, { config: { log: true, skipPatterns, ...extra } });
	engineBottom(on);
	mock.env(on, { OPENROUTER_API_KEY: "test-key", HOME: "/home/t" });
	mock.clock(on);
	const files = new Map<string, string>();
	on("fs.exists", (_$, e) => ({ value: files.has(norm(e.path)) }));
	on("fs.read", (_$, e) => ({ value: files.get(norm(e.path)) ?? "" }));
	on("fs.write", (_$, e) => {
		files.set(norm(e.path), e.text);
		return { value: undefined };
	});
	on("session.cwd", () => ({ value: "/work" }));
	on("session.start", (_$, e) => ({ cwd: e.cwd }));
	on("command.register", () => ({ value: { command: "prompt-translate" } }));
	let chatCalls = 0;
	on("http.fetch", async (_$, e) => {
		if (!e.url.includes("chat/completions")) return { value: { status: 404, ok: false, headers: {}, text: "{}" } };
		chatCalls++;
		return { value: reply(EN_PROMPT) };
	});
	await $.session.start({ cwd: "/work", surface: "terminal", isInteractive: true });
	const lines = (): Array<Record<string, unknown>> => {
		const log = [...files].find(([path]) => path.startsWith("/home/t/.claude/prompt-translate/log/"));
		return (log?.[1] ?? "").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l) as Record<string, unknown>);
	};
	return { calls: () => chatCalls, lines };
}

const NOTICE = "DONE coder w2J:p2Q: OK";

test("skipPatterns: a matching prompt is sent unchanged, not detected, not sent to the model", async ($, on) => {
	const s = await skipSession($, on, ["^(DONE|BLOCKED|WAITING|INSIGHT) "]);
	const submitted = await $.prompt.submit({ text: NOTICE, origin: { kind: "composer" }, wait: false });
	for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 5));
	expect(submitted.text).toBe(NOTICE);
	expect(s.calls()).toBe(0);
	expect(s.lines()).toHaveLength(1);
	expect(s.lines()[0]).toMatchObject({ kind: "detect", reason: "skip_pattern", skipped: true });
});

test("skipPatterns: a non-matching prompt is translated as before", async ($, on) => {
	const s = await skipSession($, on, ["^(DONE|BLOCKED|WAITING|INSIGHT) "]);
	const submitted = await $.prompt.submit({ text: CZ_PROMPT, origin: { kind: "composer" }, wait: false });
	for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 5));
	expect(submitted.text).toBe(EN_PROMPT);
	expect(s.calls()).toBe(1);
	expect(s.lines()[0]).toMatchObject({ kind: "detect", reason: "diacritics", skipped: false });
});

test("translateSdk off (default): an sdk prompt is sent unchanged, no model call", async ($, on) => {
	const s = await skipSession($, on, []);
	const submitted = await $.prompt.submit({ text: CZ_PROMPT, origin: { kind: "sdk" }, wait: false });
	for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 5));
	expect(submitted.text).toBe(CZ_PROMPT);
	expect(s.calls()).toBe(0);
});

test("translateSdk on: an sdk prompt is translated, a composer prompt still is", async ($, on) => {
	const s = await skipSession($, on, [], { translateSdk: true });
	const sdk = await $.prompt.submit({ text: CZ_PROMPT, origin: { kind: "sdk" }, wait: false });
	const composer = await $.prompt.submit({ text: CZ_PROMPT, origin: { kind: "composer" }, wait: false });
	for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 5));
	expect(sdk.text).toBe(EN_PROMPT);
	expect(composer.text).toBe(EN_PROMPT);
	expect(s.calls()).toBe(2);
});

test("skipPatterns: an invalid regex is ignored, the valid ones still apply", async ($, on) => {
	const s = await skipSession($, on, ["(unclosed", "^DONE "]);
	const translated = await $.prompt.submit({ text: CZ_PROMPT, origin: { kind: "composer" }, wait: false });
	expect(translated.text).toBe(EN_PROMPT);
	const skipped = await $.prompt.submit({ text: NOTICE, origin: { kind: "composer" }, wait: false });
	for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 5));
	expect(skipped.text).toBe(NOTICE);
	expect(s.calls()).toBe(1);
});

// Prompts with an attached image: the text is translated, the attachments reach the bottom unchanged.
async function submitWithImage(on: On, $: Engine, text: string) {
	mock.store(on);
	mock.env(on, { OPENROUTER_API_KEY: "test-key" });
	let seen: unknown;
	on("prompt.submit", (_$, e) => {
		seen = e.attachments;
		return { text: e.text, context: e.context };
	});
	on("turn.complete", (_$, e) => ({ text: e.answer }));
	on("ui.log", () => ({ value: undefined }));
	on("ui.toast", () => ({ value: undefined }));
	on("ui.status", () => ({ value: undefined }));
	on("ui.invalidate", () => ({ value: undefined }));
	on("session.id", () => ({ value: "session-1" }));
	let calls = 0;
	on("http.fetch", async (_$, e) => {
		if (e.url.includes("chat/completions")) {
			calls++;
			const user = (JSON.parse(String(e.init?.body)) as { messages: Array<{ content: string }> }).messages[1]?.content ?? "";
			const placeholder = /__PI_PROMPT_TRANSLATE_PROTECTED_\d+__/.exec(user)?.[0];
			return { value: reply(placeholder ? EN_PROMPT.replace("src/app.ts", placeholder) : EN_PROMPT) };
		}
		return { value: { status: 404, ok: false, headers: {}, text: "{}" } };
	});
	const attachments = [{ type: "image" as const, mediaType: "image/png", id: "img-1" }];
	const submitted = await $.prompt.submit({ text, origin: { kind: "composer" }, wait: false, attachments } as never);
	for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 5));
	return { submitted, seen, calls: () => calls, attachments };
}

test("a Czech prompt with an image is translated, the image passes", async ($, on) => {
	const r = await submitWithImage(on, $, CZ_PROMPT);
	expect(r.submitted.text).toBe(EN_PROMPT);
	expect(r.calls()).toBe(1);
	expect(r.seen).toEqual(r.attachments);
});

test("an English prompt with an image goes as written, the image passes", async ($, on) => {
	const r = await submitWithImage(on, $, "Please look at this screenshot and fix the layout.");
	expect(r.submitted.text).toBe("Please look at this screenshot and fix the layout.");
	expect(r.calls()).toBe(0);
	expect(r.seen).toEqual(r.attachments);
});
