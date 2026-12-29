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
