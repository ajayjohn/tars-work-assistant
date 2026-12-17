# Worktrees

When sessions run in isolated git worktrees, stale branches pile up. This mode
lists them and lets the owner merge or prune each one. Attended only:
unattended, stage one queue question per stale branch and change nothing.

## Inventory

`git worktree list --porcelain`, skipping the main worktree. For each other
worktree: commits ahead of `main` (`git rev-list --count main..<branch>`),
last commit date, and whether workspace Markdown files differ from `main`.

A worktree is safe to prune when it has no commits ahead of `main` and no
activity in the last seven days.

Show one numbered list (branch, commits ahead, last activity, safe or not)
with the actions: merge N, prune N, prune all safe, skip.

## Actions

- Merge: show the commit delta first, then `git merge <branch>` from the main
  checkout; on success offer `git worktree remove <path>`.
- Prune: `git worktree remove <path>`. A worktree with commits ahead of `main`
  needs its own explicit confirmation.
- Afterwards: `git worktree prune`.

Never reset, force-push or rewrite history; merge and worktree removal only.
Report counts merged, pruned and skipped.
