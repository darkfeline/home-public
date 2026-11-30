---
name: git-cache
description: Use this skill when creating, managing, or cleaning up parallel Git checkouts backed by an XDG-compliant shared object cache, spawning isolated repositories for concurrent agents to work in parallel without re-downloading Git objects, dissociating checkouts from an object cache, or safely garbage-collecting and evicting cached Git objects.
compatibility: Linux and macOS with Python 3.10+ and Git 2.38+
---

# Parallel Git Checkouts & Shared XDG Object Cache

Use [`scripts/git_cache.py`](scripts/git_cache.py) to create isolated Git checkouts for parallel agent work while sharing a single XDG-compliant bare object store (`${XDG_CACHE_HOME:-~/.cache}/git-cache`), and to safely garbage-collect or evict cached objects without corrupting active checkouts.

For storage internals, concurrency locking, and GC safety proofs, read [`references/gc-and-architecture.md`](references/gc-and-architecture.md).

---

## 1. Key Gotchas & Safety Rules (CRITICAL)

1. **Never Run Raw `git gc` / `git prune` / `git repack -ad` Directly on Cache Repos**:
   - Checkouts borrow objects via `.git/objects/info/alternates`. Raw `git gc` inside a cache repository cannot see commits, detached `HEAD`s, reflogs, or staged blobs in dependent checkouts and **will corrupt checkouts** if upstream branches were rebased or deleted.
   - Always run `git_cache.py gc`, which pins every active checkout's refs, pseudo-refs, reflogs, and staged index blobs under an exclusive `flock` before pruning.
2. **Never `rm -rf` a Cache Entry Without Checking Dependent Checkouts**:
   - Deleting `$XDG_CACHE_HOME/git-cache/repos/<entry>` immediately breaks every checkout whose `alternates` file points to it.
   - Always use `git_cache.py drop` (which blocks when active checkouts exist, or converts them to standalone repositories first with `--dissociate-checkouts`).
3. **Prefer `git_cache.py remove` Over Raw `rm -rf` on Finished Checkouts**:
   - `git_cache.py remove <checkout>` checks for uncommitted files, stashes, and unpushed local commits before deleting, and immediately unpins `refs/checkouts/<id>/*` in the cache. (If a checkout was already deleted manually, `git_cache.py gc` automatically cleans up confirmed-deleted checkout pins.)
4. **Sandboxed Execution & Read-Only Mounts**:
   - **Cache mutations (`checkout`, `fetch`, `remove`, `dissociate`, `gc`, `drop`)** write to `$XDG_CACHE_HOME/git-cache` (and `checkout`/`fetch` access the network unless `--fetch=never` is passed). In sandboxed runtimes where `~/.cache` is outside the writable workspace, run these cache management commands outside the sandbox (or set `--cache-dir` / `GIT_CACHE_DIR` inside a writable shared directory).
   - **Routine Git work inside an existing checkout (`git status`, `diff`, `add`, `commit`, `branch`, `rebase`, `log`)** only *reads* from `$XDG_CACHE_HOME/git-cache` and writes exclusively to `<checkout>/.git/`. Unlike `git worktree`, local commits work even when `~/.cache` is mounted read-only.
   - If `git_cache.py gc` runs inside a sandbox that cannot see sibling workspaces (`inaccessible` checkout state), it automatically falls back to non-destructive compaction (`git repack -a -d -k`) so hidden checkouts are never corrupted.
5. **Colocated Jujutsu (`jj`) Checkouts Require `--ref-format=files`**:
   - On systems where Git sets `feature.experimental=true` (defaulting `git init` to `reftable`), pass `--ref-format=files` to `git_cache.py checkout` before running `jj git init --colocate <dest>`.
6. **Non-Interactive by Default**:
   - `git_cache.py` sets `GIT_TERMINAL_PROMPT=0` and `GCM_INTERACTIVE=never` so unauthenticated remotes fail immediately instead of hanging agent terminals. Pass `--json` whenever structured output is needed.

---

## 2. Plan-Validate-Execute Workflows

### A. Create Parallel Checkouts for Concurrent Agents

Resolve the script path relative to this `SKILL.md` directory (`<skill_dir>/scripts/git_cache.py`):

1. **Optional pre-warm** (recommended before fanning out many subagents):
   ```bash
   python3 <skill_dir>/scripts/git_cache.py fetch https://github.com/org/repo.git
   ```
2. **Create isolated checkouts** (safe to invoke concurrently across parallel agents; `--max-age 60` coalesces redundant network fetches automatically):
   ```bash
   # Parallel task branches from default branch
   python3 <skill_dir>/scripts/git_cache.py checkout \
     https://github.com/org/repo.git /path/to/work/agent-1 \
     -b fix-issue-101 --label agent-1

   python3 <skill_dir>/scripts/git_cache.py checkout \
     https://github.com/org/repo.git /path/to/work/agent-2 \
     -b fix-issue-102 --label agent-2
   ```
3. **Special checkout modes**:
   ```bash
   # Offline / zero-network instant checkout from warm cache
   python3 <skill_dir>/scripts/git_cache.py checkout \
     https://github.com/org/repo.git /path/to/work/offline-task \
     --fetch=never -b experiment

   # Fetch & check out special refs (PRs, Gerrit CLs, refs/meta/config, or raw commit SHAs)
   python3 <skill_dir>/scripts/git_cache.py checkout \
     https://example.googlesource.com/project/repo /path/to/work/meta-cfg \
     --ref refs/meta/config --label meta-config

   # Sparse checkout for large monorepos
   python3 <skill_dir>/scripts/git_cache.py checkout \
     https://github.com/org/monorepo.git /path/to/work/subpkg \
     -b update-api --sparse services/api libs/common

   # Jujutsu-ready checkout (forces 'files' ref backend)
   python3 <skill_dir>/scripts/git_cache.py checkout \
     https://github.com/org/repo.git /path/to/work/jj-task \
     --ref-format=files -b feature-x
   ```
4. **Work normally inside each checkout**:
   `origin` points directly to the upstream repository URL (not the local cache), so `git fetch origin`, `git push origin HEAD`, `gh pr create`, and Gerrit `git push origin HEAD:refs/for/main` work as usual.

### B. Clean Up or Dissociate Checkouts After Agent Work Completes

- **Safely delete a completed checkout** (verifies no uncommitted files, stashes, or unpushed commits unless `--force` is given):
  ```bash
  python3 <skill_dir>/scripts/git_cache.py remove /path/to/work/agent-1
  ```
- **Detach a checkout to keep permanently without cache dependency** (repacks borrowed objects locally and verifies `git fsck --full` before removing `alternates`):
  ```bash
  python3 <skill_dir>/scripts/git_cache.py dissociate /path/to/work/agent-2
  ```

### C. Inspect & Garbage-Collect the Shared Object Cache

Follow **Plan -> Validate -> Execute** before reclaiming disk space:

1. **Inspect cache entries, object sizes, and checkout states**:
   ```bash
   python3 <skill_dir>/scripts/git_cache.py --json status
   ```
   Check each checkout's `state`:
   - `active`: live checkout borrowing objects (will be synced & pinned during GC).
   - `missing` / `dissociated`: confirmed deleted or detached (pins will be pruned during GC).
   - `inaccessible`: hidden by permissions or sandbox mount boundaries (triggers non-destructive `repack -k` fallback during GC; run `gc` outside the sandbox if full pruning is needed).
2. **Preview the GC plan (`--dry-run`)**:
   ```bash
   # Pass --scan-dir if any checkouts may have been created manually with `git clone --reference`
   python3 <skill_dir>/scripts/git_cache.py gc --dry-run --scan-dir ~/src
   ```
3. **Execute safe GC** (pins all live checkout refs, detached `HEAD`, reflogs, and staged index blobs, then packs unreachable objects into cruft packs expiring after `14.days.ago` by default):
   ```bash
   python3 <skill_dir>/scripts/git_cache.py gc --scan-dir ~/src

   # Immediate reclamation when disk space is tight (only after verifying zero unregistered checkouts):
   python3 <skill_dir>/scripts/git_cache.py gc --prune=now --scan-dir ~/src
   ```
4. **Evict unused repository caches completely**:
   ```bash
   # Preview unused cache entries older than 7 days with zero remaining checkouts
   python3 <skill_dir>/scripts/git_cache.py drop --unused --min-age-days 7 --dry-run

   # Execute eviction
   python3 <skill_dir>/scripts/git_cache.py drop --unused --min-age-days 7

   # Drop a specific cached repo while automatically dissociating any remaining checkouts
   python3 <skill_dir>/scripts/git_cache.py drop https://github.com/org/repo.git --dissociate-checkouts
   ```

---

## 3. CLI Subcommand Summary

| Subcommand | Purpose | Key Flags |
| :--- | :--- | :--- |
| `checkout <repo> <dest>` | Create parallel alternate-backed checkout | `-b <new>`, `--branch <b>`, `--base <rev>`, `--ref <ref>`, `--detach`, `-n`, `--sparse ...`, `--ref-format`, `--fetch <auto\|always\|never>`, `--max-age <sec>`, `--label <str>` |
| `fetch [<repo>]` | Warm or refresh cached upstream objects | `--all`, `--ref <ref>`, `--no-prune` |
| `status [<repo>]` | List cached repos, sizes, and checkout health | `--json` |
| `register <checkout>` | Register a manually created/moved checkout | `--label <str>` |
| `remove <checkout>` | Verify clean state, delete dir, and unpin refs | `--force`, `--unregister-only` |
| `dissociate <checkout>` | Repack objects locally, `fsck`, remove `alternates` | *(atomic rollback on failure)* |
| `gc [<repo>]` | Sync live checkout pins and safely GC cache | `--prune <date\|now\|never>`, `--scan-dir <dir>`, `--dry-run` |
| `drop [<repo>]` | Delete whole cached repo entry safely | `--unused`, `--min-age-days <N>`, `--dissociate-checkouts`, `--dry-run` |
