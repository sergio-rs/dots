// OpenCode's side of .claude/hooks/guard-desktop-input, which Claude Code and Codex run by themselves: the command an
// agent is about to run is read by the same script, and what it refuses doesn't run.
import { spawnSync } from "node:child_process"
import { fileURLToPath } from "node:url"

const GUARD = fileURLToPath(new URL("../../.claude/hooks/guard-desktop-input", import.meta.url))

export default {
  id: "guard-desktop-input",
  async setup(ctx) {
    await ctx.tool.hook("execute.before", (event) => {
      if (typeof event.input?.command !== "string") return
      const said = spawnSync("python3", [GUARD], { input: JSON.stringify({ tool_input: event.input }), encoding: "utf8" }).stdout
      if (said) throw new Error(JSON.parse(said).hookSpecificOutput.permissionDecisionReason)
    })
  },
}
