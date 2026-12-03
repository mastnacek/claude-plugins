// paths.ts — pure: folders where agents and the harness keep their own state (session
// transcripts, todos, shell snapshots). Reading them is not reading the person's files:
// they are neither asked about nor masked (their masked prompts are already what they hold).

const AGENT_STATE =
	/[/\\]\.claude[/\\](?:projects|todos|shell-snapshots|session-env|statsig|file-history|ide)[/\\]|[/\\]\.(?:herdr|config[/\\]herdr)[/\\]/i;

const PDF = /\.pdf$/i;
const IMAGE = /\.(png|jpe?g|gif|bmp|webp|tiff?)$/i;

export const isPdf = (path: string): boolean => PDF.test(path);
export const isImage = (path: string): boolean => IMAGE.test(path);
/** PDFs and images are handled only by media-guard; the text paths (scan, mask) never see them. */
export const isMedia = (path: unknown): boolean => typeof path === "string" && (PDF.test(path) || IMAGE.test(path));

export function isAgentState(path: string): boolean {
	return AGENT_STATE.test(path);
}

/** Absolute path with / slashes, "." and ".." resolved, no trailing slash; lower-cased on Windows (drive letter or UNC). */
export function normalizePath(path: string): string {
	const slashed = path.replace(/\\/g, "/").replace(/^\/([a-z])\//i, "$1:/"); // MSYS /c/x -> c:/x
	const isWindows = /^[a-z]:|^\/\//i.test(slashed);
	const root = /^[a-z]:\/|^\/\/|^\//i.exec(slashed)?.[0] ?? "";
	const parts: string[] = [];
	for (const part of slashed.slice(root.length).split("/")) {
		if (part === "..") parts.pop();
		else if (part !== "" && part !== ".") parts.push(part);
	}
	const out = root + parts.join("/");
	return isWindows ? out.toLowerCase() : out;
}

/** True when `path` lies inside one of `folders` (whole-folder prefix, ".." resolved). */
export function isUnder(path: string, folders: readonly string[]): boolean {
	const p = normalizePath(path);
	return folders.some((folder) => {
		const f = normalizePath(folder).replace(/\/$/, "");
		return f !== "" && p.startsWith(`${f}/`);
	});
}

/**
 * True when an image may pass without consent: inside the Claude Code scratchpad
 * (`<tmp>/claude/`, on Linux `<tmp>/claude-<uid>/`; tmp = TEMP/TMPDIR/TMP, `/tmp`), the folder named by
 * CLAUDE_CODE_TMPDIR, or an `imageAllow` folder
 * (comma-separated; `%VAR%`, `$VAR`, `${VAR}` and `~` expanded from `env`).
 */
export function isAllowedImage(path: string, imageAllow: string, env: Readonly<Record<string, string | undefined>>): boolean {
	const roots = [env.TEMP, env.TMPDIR, env.TMP, "/tmp"].filter((t): t is string => !!t).map(normalizePath);
	const p = normalizePath(path);
	if (roots.some((t) => p.startsWith(`${t}/claude/`) || new RegExp(`^${t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}/claude-[^/]+/`).test(p))) return true;
	if (env.CLAUDE_CODE_TMPDIR && isUnder(path, [env.CLAUDE_CODE_TMPDIR])) return true;
	const home = env.HOME ?? env.USERPROFILE;
	const expand = (s: string) =>
		s.replace(/%(\w+)%|\$\{?(\w+)\}?/g, (m, a, b) => env[a ?? b] ?? m).replace(/^~(?=[/\\]|$)/, home ?? "~");
	return isUnder(
		path,
		imageAllow
			.split(",")
			.map((s) => expand(s.trim()))
			.filter((s) => s !== ""),
	);
}
