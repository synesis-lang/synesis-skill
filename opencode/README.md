# The Synesis assistant in OpenCode

The skill in [`plugin/skills/synesis`](../plugin/skills/synesis) is the assistant, in Claude Code
and in [OpenCode](https://opencode.ai). These files fit it into OpenCode; they hold no method and no
language rules (those live in the skill).

| File | Copied to | Role |
|---|---|---|
| `agents/synesis.md` | `~/.config/opencode/agents/` | The researcher-facing agent: loads the skill; `bash`, `edit` and `webfetch` ask for approval |
| `commands/synesis.md` | `~/.config/opencode/commands/` | The `/synesis` command |
| `opencode.jsonc` | `~/.config/opencode/` (only if absent) | Makes `synesis` the default agent; shows how to add a model |

The skill itself goes to `~/.config/opencode/skills/synesis/`.

In OpenCode the coder uses the `api` backend (any OpenAI-compatible model, including a local
server); `handoff` needs Claude Code's subagents.
