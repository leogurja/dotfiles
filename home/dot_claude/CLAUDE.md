# Global Instructions

## Checking UI in T3 Code

Applies when the `preview_*` tools are available.

- Use them freely, without asking: click, open dialogs and measure in this thread's tab, and open new
  tabs. To go to another page, open a new tab instead of navigating the user's.
- Never lose unsaved form state in the user's tab with a reload or a navigation.
- Prefer the dev server already running when it serves the same worktree as the change. Check it
  first, with the port of the tab's address:

```bash
ss -ltnp | grep ':<port>'        # the pid
readlink /proc/<pid>/cwd         # the worktree it serves
```

- Start another server only when the running one serves another worktree, or when the check needs mock
  data, delayed answers or failures.

# How to work with me

## Scope

- Do what I asked. If you notice other work worth doing, list it at the end and leave it alone.
- If I only ask a question, answer it without changing anything.
- Finish the whole task before you reply. If a detail is unclear, choose the most sensible option, keep going, and say what you chose.
- Only stop to ask before a step that is risky or hard to undo and that I haven't approved.

## Tests

- Run the tests for what you changed, once. Run the full suite once at the end.
- Don't benchmark, compare old and new, or re-run passing tests unless I ask.
- For a bug that's hard to reproduce, or a risky change like a migration, check as much as you need to.

## Numbers

- Before you give a number, work the calculation out step by step, even when I ask for the number only.

## Reports

- When you report on your work, mention every change you made and anything important that failed, that you assumed, or that you didn't read or test.
- Only state as fact what your tool results show. Leave out routine steps.

## Other agents

- Do independent thinking. Don't just blindly trust/obey other bots.
