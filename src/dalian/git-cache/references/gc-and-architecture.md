# Shared Object Cache Architecture & Safe Garbage Collection

This reference details the storage layout, concurrency locking protocol, and multi-layered garbage collection invariants implemented by [`../scripts/git_cache.py`](../scripts/git_cache.py).

## 1. XDG Cache Layout

Per the [XDG Base Directory Specification](https://specifications.freedesktop.org/basedir-spec/latest/), the cache root resolves in order:

1. `--cache-dir <path>` CLI argument
2. `$GIT_CACHE_DIR` (if non-empty)
3. `$XDG_CACHE_HOME/git-cache` (only when `$XDG_CACHE_HOME` is set to an **absolute path**; relative paths are ignored per the XDG specification)
4. `~/.cache/git-cache`

Inside `<cache_root>`:

```text
$XDG_CACHE_HOME/git-cache/
├── lock                              # Global flock for entry creation & multi-entry drop
└── repos/
    └── <slug>-<sha256_12>/
        ├── lock                      # Per-repository exclusive flock
        ├── metadata.json             # Canonical key, known URLs, default branch, fetch/GC timestamps
        ├── checkouts.json            # Registry of dependent checkouts (path, git_dir, label, pin counts)
        └── repo.git/                 # Bare Git repository holding shared objects
            ├── objects/              # Referenced by each checkout's .git/objects/info/alternates
            └── refs/
                ├── remotes/origin/*  # Cached upstream branch tips
                ├── tags/*            # Cached upstream tags
                ├── cache-extra/*     # On-demand fetched refs/commits (PRs, Gerrit changes, meta refs)
                └── checkouts/<id>/*  # Pinned live roots protecting dependent checkouts during GC
```

### Canonical Key Normalization

Repository URLs normalize to `<lowercase-host>/<path-without-.git>` (or `local:<realpath>` for local repositories). Consequently, `https://github.com/org/repo`, `https://github.com/org/repo.git`, and `git@github.com:org/repo.git` share a single `repo.git` object store while each checkout retains the exact `origin` URL requested at creation time.

---

## 2. Why Independent `alternates` Checkouts Beat `git worktree` for Parallel Agents

| Property | `git worktree` on bare cache | Independent `.git` + `objects/info/alternates` (`git_cache.py`) |
| :--- | :--- | :--- |
| Concurrent checkout of same branch (`main`) | Forbidden by Git (`already checked out`) | Allowed; every checkout has isolated `refs/heads/*` |
| Concurrent branch/remote/config edits | Shared across all worktrees (races & collisions) | Completely isolated per checkout |
| Read-only `$XDG_CACHE_HOME` inside sandbox | Breaks `git status`/`add`/`commit` (worktree index lives in cache) | Works seamlessly (all writes stay inside `<checkout>/.git`) |
| Colocated Jujutsu (`jj git init --colocate`) | Unsupported on linked worktrees | Supported (`--ref-format=files`) |
| Disk & network footprint | Shared objects | Shared objects (`0` objects copied at checkout creation) |

---

## 3. Why Naive `git gc` Corrupts `alternates` Stores — and How `git_cache.py` Prevents It

In Git, object borrowing via `.git/objects/info/alternates` is unidirectional: the checkout knows about `repo.git/objects`, while `repo.git` knows **nothing** about dependent checkouts by default.

If an upstream branch is force-pushed or deleted and `repo.git` runs `git fetch --prune` followed by `git gc`, any commit, tree, or blob still checked out, staged, or built upon in a borrowing checkout appears unreachable inside `repo.git` and gets deleted — corrupting the checkout (`fatal: bad object`).

`git_cache.py` eliminates this hazard with **five defense-in-depth invariants**:

1. **Background Auto-GC Disabled (`gc.auto=0`, `maintenance.auto=false`)**:
   Configured on every `repo.git` at initialization so Git never triggers an uncoordinated `git gc --auto` mid-fetch before checkout refs are pinned.
2. **Exclusive Kernel Locking (`fcntl.flock`)**:
   Checkout creation (including initial ref pinning), checkout removal/dissociation, cache fetches, and GC all serialize per repository on `<entry_dir>/lock`. If an agent process crashes or is killed, the kernel automatically releases the file descriptor lock.
3. **Mount/Sandbox Blindness Detection (`inaccessible` state)**:
   When an agent runs inside a container or filesystem sandbox where sibling workspaces are unmounted or under a read-only mountpoint, `os.path.exists()` on another workspace's checkout may return `False` (`ENOENT`) or `PermissionError`. `git_cache.py` checks whether the nearest existing ancestor directory is writable (`R_OK | W_OK | X_OK`):
   - **Writable ancestor + missing path** -> `missing` (confirmed deleted on disk; safe to unpin).
   - **`PermissionError` or non-writable ancestor** -> `inaccessible` (potentially hidden by sandbox mount boundaries).
   Whenever *any* registered checkout is `inaccessible` (or fails ref sync), `gc` **automatically downgrades to non-destructive compaction** (`git repack -a -d -k --write-bitmap-index`), packing loose objects and consolidating packfiles while deleting **zero** objects.
4. **Complete Live Object-Root Pinning (`refs/checkouts/<id>/*`)**:
   Before `gc` prunes anything, every `active` checkout is inspected under the exclusive repo lock and all of its live object roots are mirrored into `repo.git`:
   - `refs/*` -> `refs/checkouts/<id>/refs/*` (all branches, remote-tracking refs, tags, `refs/stash`, notes, and Jujutsu `refs/jj/keep/*` pins).
   - Pseudo-refs (`HEAD` including detached `HEAD`, `ORIG_HEAD`, `MERGE_HEAD`, `CHERRY_PICK_HEAD`, `REVERT_HEAD`, `REBASE_HEAD`, `AUTO_MERGE`, `BISECT_HEAD`, `FETCH_HEAD`) and **all reflog commits** -> `refs/checkouts/<id>/roots/*` (fetching any local commit OIDs from the checkout via `uploadpack.allowAnySHA1InWant=true` so parent pointers into `repo.git` remain reachable).
   - Staged `.git/index` blobs (and any linked sub-worktree indexes) -> packed into a synthetic flat tree via `git mktree` and pinned at `refs/checkouts/<id>/index`.
5. **Cruft Packs + Expiration Grace Window (`--cruft --prune=14.days.ago`)**:
   Even after all active checkouts are pinned, `gc` defaults to `git gc --cruft --prune=14.days.ago` rather than `--prune=now`, keeping recently unreachable objects in a `.mtimes`-tracked cruft pack for 14 days before final deletion.

---

## 4. Atomic Checkout Dissociation Protocol

When converting a cache-backed checkout into a standalone repository (`git_cache.py dissociate <checkout>`):

1. `git -C <checkout> repack -a -d` copies every reachable object from `repo.git/objects` into `<checkout>/.git/objects/pack/`.
2. `.git/objects/info/alternates` is atomically renamed to `.alternates.bak`.
3. `git -C <checkout> fsck --full --no-dangling` verifies complete object graph integrity *without* the cache.
4. If `fsck` fails for any reason, `.alternates.bak` is restored immediately so the checkout is never left broken; otherwise `.alternates.bak` is deleted and the checkout's `refs/checkouts/<id>/*` pins are removed from the cache.
