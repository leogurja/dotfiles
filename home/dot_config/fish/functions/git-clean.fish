function git-clean --description "Delete local branches whose upstream is gone, along with their worktrees"
  git fetch --prune; or return
  git worktree prune

  set -l current (git rev-parse --show-toplevel 2>/dev/null)
  # The first entry is always the main worktree, which can't be removed.
  set -l main (git worktree list --porcelain | string replace -rf '^worktree ' '')[1]

  git for-each-ref --format='%(upstream:track)%09%(refname:lstrip=2)%09%(worktreepath)' refs/heads | while read -l -d \t track branch worktree
    test "$track" = "[gone]"; or continue

    if test -n "$worktree"
      if contains -- "$worktree" "$current" "$main"
        echo "skipping $branch: checked out in $worktree" >&2
        continue
      end
      # Without --force, git refuses to drop uncommitted work.
      if not git worktree remove "$worktree"
        echo "skipping $branch" >&2
        continue
      end
      echo "Removed worktree $worktree"
    end

    git branch -D -- "$branch"
  end
end
