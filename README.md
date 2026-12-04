# Master Skills Community

A shared coding workflow for Codex and Claude Code, a thin launcher for the official clients, and an optional session guard. The workflow covers scoping changes, following project conventions, verifying results, and cleaning up task-owned browser and desktop resources.

## Use the skill

Clone this repository. Copy the `master-skills/` folder into your project's `.agents/skills/` for Codex or `.claude/skills/` for Claude Code. Start a new session and ask the client to use the `master-skills` skill. You can also provide [SKILL.md](master-skills/SKILL.md) directly to another coding assistant.

## Run a client

With Python 3.9+ and the official client installed and signed in, run the launcher from the project you want to work on. Replace the path with your checkout.

```sh
python3 /path/to/master-skills-community/run.py codex
python3 /path/to/master-skills-community/run.py claude
```

Arguments after the client name pass through to that client. The launcher uses your existing model, approval, and permission settings.

## Optional session guard

Register `python3 /absolute/path/to/master-skills-community/hooks/session_guard.py codex` as a command hook for `SessionStart`, `PreToolUse`, `PostToolUse`, and `Stop` if your Codex client supports those hooks. For Claude Code, use the same command with `claude` as its argument and also register `PostToolUseFailure`. Add the hooks alongside your existing hooks and review them using your client's normal trust controls.

The guard loads the shared workflow at session start and keeps a per-session checklist under `~/.local/state/master-skills-community/`. Its UI cleanup checks apply to supported BrowserOS tab inventories and Hush app inventories. It relies on these tools' reported state and never closes resources itself.

Run the guard tests with `python3 -m unittest discover -s hooks`.

## License

[MIT](LICENSE)
