#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Manage parallel Git checkouts backed by an XDG-compliant shared object cache.

Provides lock-coordinated cache warming, zero-copy alternate-backed checkout
creation for parallel agents, atomic checkout dissociation, and multi-layered
safe garbage collection of shared Git objects.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from typing import Any, Iterator
import urllib.parse
import uuid

SCHEMA_VERSION = 1
HEX_OID_RE = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")
SCP_URL_RE = re.compile(r"^(?:[^@/\s]+@)?([a-zA-Z0-9.-]+):(.+)$")

PSEUDO_REFS = (
    "HEAD",
    "ORIG_HEAD",
    "MERGE_HEAD",
    "CHERRY_PICK_HEAD",
    "REVERT_HEAD",
    "REBASE_HEAD",
    "AUTO_MERGE",
    "BISECT_HEAD",
)


class GitCacheError(RuntimeError):
    """Operational or validation error in git_cache."""


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def parse_iso_ts(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return dt.datetime.fromisoformat(value).timestamp()
    except ValueError:
        return None


def resolve_cache_root(cli_override: str | None = None) -> Path:
    """Resolve cache directory per XDG Base Directory Specification."""
    if cli_override:
        return Path(cli_override).expanduser().resolve()
    env_override = os.environ.get("GIT_CACHE_DIR", "").strip()
    if env_override:
        return Path(env_override).expanduser().resolve()
    xdg_cache = os.environ.get("XDG_CACHE_HOME", "").strip()
    # XDG spec: relative paths in XDG_* environment variables must be ignored.
    if xdg_cache and os.path.isabs(xdg_cache):
        return Path(xdg_cache) / "git-cache"
    return Path.home() / ".cache" / "git-cache"


def normalize_repo_key(repo: str) -> tuple[str, str]:
    """Return (canonical_key, normalized_url_or_path) for a repository locator."""
    raw = repo.strip()
    if not raw:
        raise GitCacheError("Repository URL or path cannot be empty.")

    # Check local path forms before remote URL parsing.
    is_explicit_local = raw.startswith(("/", "./", "../", "~/"))
    if is_explicit_local or (
        "://" not in raw and not SCP_URL_RE.match(raw) and Path(raw).expanduser().exists()
    ):
        resolved = Path(raw).expanduser().resolve()
        if resolved.name == ".git" and resolved.is_dir():
            resolved = resolved.parent
        path_str = str(resolved)
        if path_str.endswith(".git") and len(path_str) > 4:
            key_path = path_str[:-4]
        else:
            key_path = path_str
        return f"local:{key_path}", str(resolved)

    if raw.startswith("file://"):
        parsed = urllib.parse.urlsplit(raw)
        local_path = Path(urllib.parse.unquote(parsed.path)).resolve()
        key_path = str(local_path)
        if key_path.endswith(".git") and len(key_path) > 4:
            key_path = key_path[:-4]
        return f"local:{key_path}", raw

    scp_match = SCP_URL_RE.match(raw)
    if "://" not in raw and scp_match:
        host = scp_match.group(1).lower()
        path = "/" + scp_match.group(2).lstrip("/")
    else:
        parsed = urllib.parse.urlsplit(raw)
        if not parsed.scheme or not parsed.netloc:
            raise GitCacheError(f"Unrecognized repository URL or missing local path: {raw}")
        host = (parsed.hostname or parsed.netloc).lower()
        if parsed.port:
            host = f"{host}:{parsed.port}"
        path = parsed.path or "/"

    path = re.sub(r"/+", "/", path).rstrip("/")
    if path.endswith(".git") and path != "/.git":
        path = path[:-4]
    if not path.startswith("/"):
        path = "/" + path

    return f"{host}{path}", raw


def make_entry_id(canonical_key: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "_", canonical_key.removeprefix("local:")).strip("_.-").lower()
    if not slug:
        slug = "repo"
    slug = slug[:48].rstrip("_.-")
    digest = hashlib.sha256(canonical_key.encode("utf-8")).hexdigest()[:12]
    return f"{slug}-{digest}"


@contextmanager
def file_lock(lock_path: Path, timeout: float = 300.0) -> Iterator[None]:
    """Acquire an exclusive kernel flock with timeout."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    deadline = time.monotonic() + timeout
    acquired = False
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise GitCacheError(
                        f"Timed out after {timeout:.1f}s waiting for lock {lock_path}"
                    ) from None
                time.sleep(0.05)
        yield
    finally:
        if acquired:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
        os.close(fd)


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def git_env(allow_prompt: bool = False) -> dict[str, str]:
    env = os.environ.copy()
    # Prevent parent workspace GIT_DIR / GIT_WORK_TREE from leaking into subprocesses.
    for var in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    ):
        env.pop(var, None)
    env["GIT_PAGER"] = "cat"
    if not allow_prompt:
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GCM_INTERACTIVE"] = "never"
    return env


def run_git(
    args: list[str],
    *,
    git_dir: Path | None = None,
    cwd: Path | None = None,
    input_text: str | None = None,
    check: bool = True,
    allow_prompt: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Execute git safely across bare (--git-dir) and worktree (-C) targets."""
    cmd = ["git"]
    if git_dir is not None:
        cmd.append(f"--git-dir={git_dir}")
    elif cwd is not None:
        cmd.extend(["-C", str(cwd)])
    cmd.extend(args)

    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if (cwd is not None and cwd.exists()) else None,
        input=input_text,
        text=True,
        capture_output=True,
        env=git_env(allow_prompt=allow_prompt),
        check=False,
    )
    if check and proc.returncode != 0:
        stderr = proc.stderr.strip() or proc.stdout.strip()
        raise GitCacheError(f"Git command failed ({' '.join(cmd)}): {stderr}")
    return proc


def dir_size_stats(repo_git: Path) -> dict[str, int]:
    """Compute byte and file counts for a bare cache repository's object store."""
    objects_dir = repo_git / "objects"
    pack_bytes = 0
    cruft_bytes = 0
    loose_bytes = 0
    loose_count = 0
    pack_count = 0
    cruft_count = 0

    if not objects_dir.exists():
        return {
            "total_object_bytes": 0,
            "pack_bytes": 0,
            "cruft_bytes": 0,
            "loose_bytes": 0,
            "pack_count": 0,
            "cruft_count": 0,
            "loose_count": 0,
        }

    pack_dir = objects_dir / "pack"
    cruft_stems: set[str] = set()
    if pack_dir.is_dir():
        for p in pack_dir.iterdir():
            if p.suffix == ".mtimes":
                cruft_stems.add(p.stem)
        for p in pack_dir.iterdir():
            if not p.is_file():
                continue
            try:
                sz = p.stat().st_size
            except OSError:
                continue
            stem = p.name.split(".", 1)[0]
            # pack-<hash>.pack / .idx / .mtimes / .rev / .bitmap
            full_stem = p.stem
            if full_stem in cruft_stems:
                cruft_bytes += sz
                if p.suffix == ".pack":
                    cruft_count += 1
            else:
                pack_bytes += sz
                if p.suffix == ".pack":
                    pack_count += 1

    for sub in objects_dir.iterdir():
        if not sub.is_dir() or len(sub.name) != 2 or sub.name in ("in", "pa"):
            continue
        for obj in sub.iterdir():
            if obj.is_file():
                try:
                    loose_bytes += obj.stat().st_size
                    loose_count += 1
                except OSError:
                    pass

    return {
        "total_object_bytes": pack_bytes + cruft_bytes + loose_bytes,
        "pack_bytes": pack_bytes,
        "cruft_bytes": cruft_bytes,
        "loose_bytes": loose_bytes,
        "pack_count": pack_count,
        "cruft_count": cruft_count,
        "loose_count": loose_count,
    }


def ensure_cache_repo_configured(repo_git: Path) -> None:
    if not repo_git.exists():
        repo_git.parent.mkdir(parents=True, exist_ok=True)
        run_git(["init", "--bare", str(repo_git)])
    # Disable uncoordinated background GC/maintenance on shared alternate store.
    run_git(["config", "gc.auto", "0"], git_dir=repo_git)
    run_git(["config", "maintenance.auto", "false"], git_dir=repo_git)
    run_git(["config", "gc.cruftPacks", "true"], git_dir=repo_git)
    run_git(["config", "fetch.writeCommitGraph", "true"], git_dir=repo_git)
    run_git(["config", "core.commitGraph", "true"], git_dir=repo_git)


def detect_remote_default_branch(
    repo_git: Path, remote_url: str, allow_prompt: bool = False
) -> str | None:
    proc = run_git(
        ["ls-remote", "--symref", remote_url, "HEAD"],
        git_dir=repo_git,
        check=False,
        allow_prompt=allow_prompt,
    )
    if proc.returncode == 0:
        for line in proc.stdout.splitlines():
            # Format: ref: refs/heads/<branch>\tHEAD
            if line.startswith("ref: ") and line.endswith("\tHEAD"):
                target = line[len("ref: ") : -len("\tHEAD")].strip()
                if target.startswith("refs/heads/"):
                    return target.removeprefix("refs/heads/")
    # Fallback to common branch names already fetched into refs/remotes/origin/*
    for candidate in ("main", "master", "trunk", "develop"):
        chk = run_git(
            ["rev-parse", "--verify", "-q", f"refs/remotes/origin/{candidate}"],
            git_dir=repo_git,
            check=False,
        )
        if chk.returncode == 0:
            return candidate
    refs = run_git(
        ["for-each-ref", "--count=1", "--format=%(refname:short)", "refs/remotes/origin"],
        git_dir=repo_git,
        check=False,
    ).stdout.strip()
    if refs.startswith("origin/"):
        return refs.removeprefix("origin/")
    return None


def fetch_into_cache(
    entry_dir: Path,
    remote_url: str,
    *,
    prune: bool = True,
    extra_refs: list[str] | None = None,
    allow_prompt: bool = False,
) -> dict[str, Any]:
    """Fetch upstream branches, tags, and optional extra refs into cache repo.git.

    Caller MUST hold entry_dir/lock.
    """
    repo_git = entry_dir / "repo.git"
    meta_path = entry_dir / "metadata.json"
    ensure_cache_repo_configured(repo_git)

    fetch_cmd = ["fetch", "--no-auto-gc", "--no-write-fetch-head"]
    if prune:
        fetch_cmd.append("--prune")
    fetch_cmd.extend(
        [
            remote_url,
            "+refs/heads/*:refs/remotes/origin/*",
            "+refs/tags/*:refs/tags/*",
        ]
    )

    fetched_extra_map: dict[str, str] = {}
    for extra in extra_refs or []:
        extra = extra.strip()
        if not extra or HEX_OID_RE.match(extra):
            continue
        safe_name = re.sub(r"[^a-zA-Z0-9._/-]+", "_", extra.lstrip("+")).strip("/")
        dest_ref = f"refs/cache-extra/{safe_name}"
        src_ref = extra if extra.startswith("refs/") else extra
        fetch_cmd.append(f"+{src_ref}:{dest_ref}")
        fetched_extra_map[extra] = dest_ref

    run_git(fetch_cmd, git_dir=repo_git, allow_prompt=allow_prompt)

    # Fetch raw commit OIDs explicitly if requested and not yet present in cache.
    for extra in extra_refs or []:
        extra = extra.strip()
        if HEX_OID_RE.match(extra):
            exists = run_git(
                ["cat-file", "-e", f"{extra}^{{object}}"], git_dir=repo_git, check=False
            )
            if exists.returncode != 0:
                dest_ref = f"refs/cache-extra/oids/{extra}"
                run_git(
                    ["fetch", "--no-auto-gc", "--no-tags", remote_url, f"{extra}:{dest_ref}"],
                    git_dir=repo_git,
                    allow_prompt=allow_prompt,
                )
                fetched_extra_map[extra] = dest_ref

    default_branch = detect_remote_default_branch(
        repo_git, remote_url, allow_prompt=allow_prompt
    )
    if default_branch:
        run_git(
            [
                "symbolic-ref",
                "refs/remotes/origin/HEAD",
                f"refs/remotes/origin/{default_branch}",
            ],
            git_dir=repo_git,
            check=False,
        )

    run_git(["commit-graph", "write", "--reachable"], git_dir=repo_git, check=False)

    meta = read_json(meta_path, {})
    now = utc_now_iso()
    urls = list(meta.get("urls", []))
    if remote_url not in urls:
        urls.append(remote_url)
    meta.update(
        {
            "schema_version": SCHEMA_VERSION,
            "entry_id": entry_dir.name,
            "canonical_key": meta.get("canonical_key") or normalize_repo_key(remote_url)[0],
            "urls": urls,
            "last_url": remote_url,
            "default_branch": default_branch or meta.get("default_branch"),
            "created_at": meta.get("created_at", now),
            "last_fetched_at": now,
        }
    )
    atomic_write_json(meta_path, meta)
    return {"metadata": meta, "extra_refs": fetched_extra_map}


def nearest_existing_ancestor(path: Path) -> Path | None:
    cur = path.parent
    while True:
        try:
            if cur.exists():
                return cur
        except OSError:
            return None
        if cur.parent == cur:
            return None
        cur = cur.parent


def resolve_checkout_gitdir(checkout_path: Path) -> Path | None:
    dot_git = checkout_path / ".git"
    try:
        if dot_git.is_dir():
            return dot_git.resolve()
        if dot_git.is_file():
            text = dot_git.read_text(encoding="utf-8", errors="replace").strip()
            if text.startswith("gitdir:"):
                raw_target = text.split(":", 1)[1].strip()
                target = (checkout_path / raw_target).resolve()
                return target if target.exists() else None
    except OSError:
        return None
    return None


def read_alternates_paths(git_dir: Path) -> list[Path]:
    alt_file = git_dir / "objects" / "info" / "alternates"
    if not alt_file.is_file():
        return []
    results: list[Path] = []
    for line in alt_file.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        p = Path(s)
        if not p.is_absolute():
            p = (git_dir / "objects" / p).resolve()
        else:
            p = p.resolve()
        results.append(p)
    return results


def inspect_checkout_record(record: dict[str, Any], repo_git: Path) -> dict[str, Any]:
    """Classify a registered checkout safely, accounting for sandbox mounts."""
    checkout_path = Path(record["path"])
    cache_objects = (repo_git / "objects").resolve()

    try:
        exists = checkout_path.exists()
    except PermissionError:
        return {**record, "state": "inaccessible", "reason": "permission_denied"}
    except OSError as exc:
        return {**record, "state": "inaccessible", "reason": str(exc)}

    if not exists:
        ancestor = nearest_existing_ancestor(checkout_path)
        if ancestor is None:
            return {**record, "state": "inaccessible", "reason": "no_accessible_ancestor"}
        # In read-only or partial mount sandboxes, unmounted sibling workspaces
        # appear missing under a non-writable ancestor mountpoint.
        if not os.access(ancestor, os.R_OK | os.W_OK | os.X_OK):
            return {
                **record,
                "state": "inaccessible",
                "reason": f"ancestor_not_writable:{ancestor}",
            }
        return {**record, "state": "missing", "reason": "confirmed_deleted"}

    if not os.access(checkout_path, os.R_OK | os.X_OK):
        return {**record, "state": "inaccessible", "reason": "checkout_unreadable"}

    git_dir = resolve_checkout_gitdir(checkout_path)
    if git_dir is None:
        return {**record, "state": "dissociated", "reason": "not_a_git_checkout"}

    if not os.access(git_dir, os.R_OK | os.X_OK):
        return {**record, "state": "inaccessible", "reason": "gitdir_unreadable"}

    alts = read_alternates_paths(git_dir)
    if cache_objects not in alts:
        return {
            **record,
            "git_dir": str(git_dir),
            "state": "dissociated",
            "reason": "alternates_removed",
        }

    return {
        **record,
        "git_dir": str(git_dir),
        "state": "active",
        "reason": "borrowing_objects",
    }


def delete_checkout_pins(repo_git: Path, checkout_id: str) -> int:
    prefix = f"refs/checkouts/{checkout_id}"
    refs_out = run_git(
        ["for-each-ref", "--format=%(refname)", prefix], git_dir=repo_git, check=False
    ).stdout
    refnames = [line.strip() for line in refs_out.splitlines() if line.strip()]
    if not refnames:
        return 0
    stdin_cmds = "".join(f"delete {ref}\n" for ref in refnames)
    run_git(["update-ref", "--stdin"], git_dir=repo_git, input_text=stdin_cmds)
    return len(refnames)


def batch_filter_existing_oids(repo_git: Path, oids: set[str]) -> tuple[set[str], set[str]]:
    """Partition OIDs into (present_in_cache, missing_from_cache)."""
    if not oids:
        return set(), set()
    ordered = sorted(oids)
    proc = run_git(
        ["cat-file", "--batch-check=%(objectname) %(objecttype)"],
        git_dir=repo_git,
        input_text="\n".join(ordered) + "\n",
    )
    present: set[str] = set()
    missing: set[str] = set()
    for line in proc.stdout.splitlines():
        parts = line.strip().split(" ", 1)
        if len(parts) == 2 and parts[1] != "missing":
            present.add(parts[0])
        elif parts:
            missing.add(parts[0])
    return present, missing


def collect_checkout_extra_oids(checkout_path: Path, git_dir: Path) -> tuple[set[str], set[str]]:
    """Collect (commitish_oids, index_blob_oids) from a checkout and any linked worktrees."""
    commitish_oids: set[str] = set()
    index_blob_oids: set[str] = set()

    for pseudo in PSEUDO_REFS:
        proc = run_git(["rev-parse", "--verify", "-q", pseudo], cwd=checkout_path, check=False)
        oid = proc.stdout.strip()
        if proc.returncode == 0 and HEX_OID_RE.match(oid):
            commitish_oids.add(oid)

    fetch_head = git_dir / "FETCH_HEAD"
    if fetch_head.is_file():
        for line in fetch_head.read_text(encoding="utf-8", errors="replace").splitlines():
            first = line.split("\t", 1)[0].strip()
            if HEX_OID_RE.match(first):
                commitish_oids.add(first)

    # Collect reflog commits across all refs + HEAD so recent resets/rebases stay safe.
    reflog_proc = run_git(
        ["reflog", "show", "--format=%H", "--all"], cwd=checkout_path, check=False
    )
    if reflog_proc.returncode == 0:
        for line in reflog_proc.stdout.splitlines():
            oid = line.strip()
            if HEX_OID_RE.match(oid):
                commitish_oids.add(oid)
    head_reflog = run_git([" log".strip(), "-g", "--format=%H", "HEAD"], cwd=checkout_path, check=False)
    if head_reflog.returncode == 0:
        for line in head_reflog.stdout.splitlines():
            oid = line.strip()
            if HEX_OID_RE.match(oid):
                commitish_oids.add(oid)

    # Collect staged blobs differing from HEAD (or all staged blobs if HEAD is unborn).
    has_head = run_git(["rev-parse", "--verify", "-q", "HEAD"], cwd=checkout_path, check=False).returncode == 0
    if has_head:
        diff_idx = run_git(["diff-index", "--cached", "HEAD"], cwd=checkout_path, check=False)
        if diff_idx.returncode == 0:
            for line in diff_idx.stdout.splitlines():
                # Format: :<src_mode> <dst_mode> <src_oid> <dst_oid> <status>\t<path>
                if not line.startswith(":"):
                    continue
                meta = line.split("\t", 1)[0].split()
                if len(meta) >= 4 and HEX_OID_RE.match(meta[3]) and set(meta[3]) != {"0"}:
                    index_blob_oids.add(meta[3])
    else:
        ls_idx = run_git(["ls-files", "--stage"], cwd=checkout_path, check=False)
        if ls_idx.returncode == 0:
            for line in ls_idx.stdout.splitlines():
                meta = line.split("\t", 1)[0].split()
                if len(meta) >= 2 and HEX_OID_RE.match(meta[1]):
                    index_blob_oids.add(meta[1])

    # Also protect linked worktrees attached to this checkout's git_dir, if any.
    worktrees_dir = git_dir / "worktrees"
    if worktrees_dir.is_dir():
        wt_list = run_git(["worktree", "list", "--porcelain"], cwd=checkout_path, check=False)
        if wt_list.returncode == 0:
            for line in wt_list.stdout.splitlines():
                if line.startswith("HEAD "):
                    oid = line.removeprefix("HEAD ").strip()
                    if HEX_OID_RE.match(oid):
                        commitish_oids.add(oid)
                elif line.startswith("worktree "):
                    wt_path = Path(line.removeprefix("worktree ").strip())
                    if wt_path != checkout_path.resolve() and wt_path.is_dir():
                        wt_ls = run_git(["ls-files", "--stage"], cwd=wt_path, check=False)
                        if wt_ls.returncode == 0:
                            for idx_line in wt_ls.stdout.splitlines():
                                meta = idx_line.split("\t", 1)[0].split()
                                if len(meta) >= 2 and HEX_OID_RE.match(meta[1]):
                                    index_blob_oids.add(meta[1])

    return commitish_oids, index_blob_oids


def sync_checkout_pins(repo_git: Path, checkout_id: str, checkout_path: Path, git_dir: Path) -> dict[str, int]:
    """Mirror all live refs, detached HEAD/reflogs, and staged index blobs into refs/checkouts/<id>/*."""
    # 1. Mirror all refs/* (branches, tags, remotes, stash, notes, refs/jj/keep/*).
    run_git(
        [
            "fetch",
            "--no-auto-gc",
            "--no-tags",
            "--no-write-fetch-head",
            "--prune",
            str(git_dir),
            f"+refs/*:refs/checkouts/{checkout_id}/refs/*",
        ],
        git_dir=repo_git,
    )

    # 2. Clear previous synthetic root/index pins before re-populating current ones.
    old_roots = run_git(
        [
            "for-each-ref",
            "--format=%(refname)",
            f"refs/checkouts/{checkout_id}/roots",
            f"refs/checkouts/{checkout_id}/index",
        ],
        git_dir=repo_git,
        check=False,
    ).stdout.splitlines()

    commitish_oids, index_blob_oids = collect_checkout_extra_oids(checkout_path, git_dir)
    all_extra = commitish_oids | index_blob_oids
    present, missing = batch_filter_existing_oids(repo_git, all_extra)

    # Fetch any missing local commit/blob OIDs (e.g., detached HEAD local commit whose
    # parent resides in the shared cache) using uploadpack.allowAnySHA1InWant=true.
    if missing:
        fetch_specs = [
            f"{oid}:refs/checkouts/{checkout_id}/roots/fetched-{i}"
            for i, oid in enumerate(sorted(missing))
        ]
        fetch_proc = run_git(
            [
                "fetch",
                "--no-auto-gc",
                "--no-tags",
                "--no-write-fetch-head",
                "--upload-pack=git -c uploadpack.allowAnySHA1InWant=true upload-pack",
                str(git_dir),
                *fetch_specs,
            ],
            git_dir=repo_git,
            check=False,
        )
        if fetch_proc.returncode == 0:
            present |= missing
        else:
            present, _ = batch_filter_existing_oids(repo_git, all_extra)

    # 3. Build atomic update-ref transaction for roots and staged index blobs.
    new_updates: dict[str, str] = {}
    pinned_commits = sorted(commitish_oids & present)
    for idx, oid in enumerate(pinned_commits):
        new_updates[f"refs/checkouts/{checkout_id}/roots/r{idx}"] = oid

    pinned_blobs = sorted(index_blob_oids & present)
    if pinned_blobs:
        # Filter purely to blob objects before constructing synthetic mktree.
        type_proc = run_git(
            ["cat-file", "--batch-check=%(objectname) %(objecttype)"],
            git_dir=repo_git,
            input_text="\n".join(pinned_blobs) + "\n",
        )
        mktree_lines: list[str] = []
        for idx, line in enumerate(type_proc.stdout.splitlines()):
            parts = line.strip().split(" ", 1)
            if len(parts) == 2 and parts[1] == "blob":
                mktree_lines.append(f"100644 blob {parts[0]}\tblob_{idx}")
        if mktree_lines:
            tree_oid = run_git(
                ["mktree"],
                git_dir=repo_git,
                input_text="\n".join(mktree_lines) + "\n",
            ).stdout.strip()
            new_updates[f"refs/checkouts/{checkout_id}/index"] = tree_oid

    tx_lines: list[str] = [
        f"update {ref} {oid}" for ref, oid in sorted(new_updates.items())
    ]
    for old_ref in old_roots:
        old_ref = old_ref.strip()
        if (
            old_ref
            and old_ref not in new_updates
            and not old_ref.startswith(f"refs/checkouts/{checkout_id}/roots/fetched-")
        ):
            tx_lines.append(f"delete {old_ref}")

    if tx_lines:
        run_git(["update-ref", "--stdin"], git_dir=repo_git, input_text="\n".join(tx_lines) + "\n")

    total_pins = len(
        run_git(
            ["for-each-ref", "--format=%(refname)", f"refs/checkouts/{checkout_id}"],
            git_dir=repo_git,
            check=False,
        ).stdout.splitlines()
    )
    return {
        "pinned_refs": total_pins,
        "pinned_roots": len(pinned_commits),
        "pinned_index_blobs": len(pinned_blobs),
    }


def scan_unregistered_checkouts(scan_dirs: list[Path], repo_git: Path) -> list[Path]:
    """Discover git checkouts under scan_dirs whose alternates borrow from repo_git."""
    cache_objects = (repo_git / "objects").resolve()
    discovered: list[Path] = []
    for root in scan_dirs:
        root = root.expanduser()
        if not root.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            current = Path(dirpath)
            if ".git" in dirnames or ".git" in filenames:
                git_dir = resolve_checkout_gitdir(current)
                if git_dir and cache_objects in read_alternates_paths(git_dir):
                    discovered.append(current.resolve())
                # Do not recurse into .git internals.
                if ".git" in dirnames:
                    dirnames.remove(".git")
    return discovered


def load_checkouts_registry(entry_dir: Path) -> dict[str, dict[str, Any]]:
    data = read_json(entry_dir / "checkouts.json", {"checkouts": {}})
    return dict(data.get("checkouts", {}))


def save_checkouts_registry(entry_dir: Path, checkouts: dict[str, dict[str, Any]]) -> None:
    atomic_write_json(
        entry_dir / "checkouts.json",
        {"schema_version": SCHEMA_VERSION, "updated_at": utc_now_iso(), "checkouts": checkouts},
    )


def register_checkout_entry(
    entry_dir: Path, checkout_path: Path, *, label: str | None = None
) -> dict[str, Any]:
    """Register a checkout in checkouts.json and sync its object pins (under lock)."""
    checkout_path = checkout_path.resolve()
    git_dir = resolve_checkout_gitdir(checkout_path)
    if git_dir is None:
        raise GitCacheError(f"Not a Git checkout: {checkout_path}")
    repo_git = entry_dir / "repo.git"
    if (repo_git / "objects").resolve() not in read_alternates_paths(git_dir):
        raise GitCacheError(
            f"Checkout {checkout_path} does not borrow objects from {repo_git / 'objects'}"
        )

    checkouts = load_checkouts_registry(entry_dir)
    # Reuse existing checkout_id if already registered at the same path.
    checkout_id = None
    for cid, rec in checkouts.items():
        if Path(rec["path"]).resolve() == checkout_path:
            checkout_id = cid
            break
    if checkout_id is None:
        checkout_id = hashlib.sha256(str(checkout_path).encode("utf-8")).hexdigest()[:12]

    now = utc_now_iso()
    existing = checkouts.get(checkout_id, {})
    record = {
        "id": checkout_id,
        "path": str(checkout_path),
        "git_dir": str(git_dir),
        "label": label if label is not None else existing.get("label"),
        "created_at": existing.get("created_at", now),
        "last_synced_at": now,
    }
    pins = sync_checkout_pins(repo_git, checkout_id, checkout_path, git_dir)
    record.update(pins)
    checkouts[checkout_id] = record
    save_checkouts_registry(entry_dir, checkouts)
    return record


def list_entry_dirs(cache_root: Path) -> list[Path]:
    repos_dir = cache_root / "repos"
    if not repos_dir.is_dir():
        return []
    return sorted(p for p in repos_dir.iterdir() if p.is_dir() and (p / "repo.git").exists())


def find_entry_dir(cache_root: Path, target: str) -> Path:
    """Locate an existing cache entry by entry_id, URL, canonical key, or checkout path."""
    direct = cache_root / "repos" / target
    if direct.is_dir() and (direct / "repo.git").exists():
        return direct

    target_path = Path(target).expanduser()
    if target_path.exists():
        git_dir = resolve_checkout_gitdir(target_path.resolve())
        if git_dir:
            for alt in read_alternates_paths(git_dir):
                # alt is <entry_dir>/repo.git/objects
                if alt.name == "objects" and alt.parent.name == "repo.git":
                    candidate = alt.parent.parent
                    if (candidate / "repo.git").exists():
                        return candidate

    try:
        canonical_key, _ = normalize_repo_key(target)
        by_key = cache_root / "repos" / make_entry_id(canonical_key)
        if by_key.is_dir() and (by_key / "repo.git").exists():
            return by_key
    except GitCacheError:
        canonical_key = target.strip()

    for entry in list_entry_dirs(cache_root):
        meta = read_json(entry / "metadata.json", {})
        if target in (entry.name, meta.get("canonical_key")) or target in meta.get("urls", []):
            return entry

    raise GitCacheError(f"No cache entry found matching '{target}' in {cache_root}")


def cmd_fetch(args: argparse.Namespace, cache_root: Path) -> dict[str, Any]:
    if args.all:
        entries = list_entry_dirs(cache_root)
        results = []
        for entry in entries:
            with file_lock(entry / "lock", timeout=args.lock_timeout):
                meta = read_json(entry / "metadata.json", {})
                url = meta.get("last_url") or (meta.get("urls") or [None])[0]
                if not url:
                    continue
                res = fetch_into_cache(
                    entry,
                    url,
                    prune=not args.no_prune,
                    extra_refs=args.ref,
                    allow_prompt=args.allow_prompt,
                )
                results.append(
                    {
                        "entry_id": entry.name,
                        "canonical_key": res["metadata"]["canonical_key"],
                        "url": url,
                        "default_branch": res["metadata"].get("default_branch"),
                        "stats": dir_size_stats(entry / "repo.git"),
                    }
                )
        return {"action": "fetch_all", "cache_root": str(cache_root), "fetched": results}

    if not args.repo:
        raise GitCacheError("Specify a repository URL/key or pass --all.")

    canonical_key, normalized_url = normalize_repo_key(args.repo)
    entry_dir = cache_root / "repos" / make_entry_id(canonical_key)
    with file_lock(cache_root / "lock", timeout=args.lock_timeout):
        entry_dir.mkdir(parents=True, exist_ok=True)

    with file_lock(entry_dir / "lock", timeout=args.lock_timeout):
        meta = read_json(entry_dir / "metadata.json", {})
        if not meta.get("canonical_key"):
            atomic_write_json(entry_dir / "metadata.json", {"canonical_key": canonical_key})
        res = fetch_into_cache(
            entry_dir,
            normalized_url,
            prune=not args.no_prune,
            extra_refs=args.ref,
            allow_prompt=args.allow_prompt,
        )
        stats = dir_size_stats(entry_dir / "repo.git")
        return {
            "action": "fetch",
            "cache_root": str(cache_root),
            "entry_id": entry_dir.name,
            "entry_dir": str(entry_dir),
            "canonical_key": canonical_key,
            "default_branch": res["metadata"].get("default_branch"),
            "last_fetched_at": res["metadata"].get("last_fetched_at"),
            "stats": stats,
        }


def populate_checkout_refs_from_cache(repo_git: Path, dest: Path, default_branch: str | None) -> None:
    """Populate origin/* and tags/* in dest via update-ref --stdin with zero object copy."""
    refs_out = run_git(
        [
            "for-each-ref",
            "--format=%(refname) %(objectname) %(symref)",
            "refs/remotes/origin",
            "refs/tags",
        ],
        git_dir=repo_git,
    ).stdout
    tx_lines: list[str] = []
    for line in refs_out.splitlines():
        parts = line.strip().split(" ")
        if len(parts) < 2:
            continue
        refname, oid = parts[0], parts[1]
        symref = parts[2] if len(parts) > 2 else ""
        if symref or refname == "refs/remotes/origin/HEAD":
            continue
        tx_lines.append(f"update {refname} {oid}")
    if tx_lines:
        run_git(["update-ref", "--stdin"], cwd=dest, input_text="\n".join(tx_lines) + "\n")
    if default_branch:
        run_git(
            ["symbolic-ref", "refs/remotes/origin/HEAD", f"refs/remotes/origin/{default_branch}"],
            cwd=dest,
            check=False,
        )


def resolve_revision_in_cache_or_checkout(
    dest: Path, repo_git: Path, target_spec: str, extra_map: dict[str, str]
) -> str:
    """Resolve branch, tag, extra ref, or commit OID to a concrete revision in dest."""
    if target_spec in extra_map:
        cache_ref = extra_map[target_spec]
        oid = run_git(["rev-parse", "--verify", cache_ref], git_dir=repo_git).stdout.strip()
        return oid

    candidates = [
        target_spec,
        f"refs/remotes/origin/{target_spec}",
        f"refs/tags/{target_spec}",
    ]
    for cand in candidates:
        proc = run_git(["rev-parse", "--verify", "-q", f"{cand}^{{commit}}"], cwd=dest, check=False)
        if proc.returncode == 0:
            return proc.stdout.strip()

    # Check if present in cache's refs/cache-extra/* from an earlier fetch.
    safe_name = re.sub(r"[^a-zA-Z0-9._/-]+", "_", target_spec.lstrip("+")).strip("/")
    for cache_cand in (f"refs/cache-extra/{safe_name}", target_spec):
        proc = run_git(
            ["rev-parse", "--verify", "-q", f"{cache_cand}^{{commit}}"],
            git_dir=repo_git,
            check=False,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()

    raise GitCacheError(
        f"Could not resolve revision '{target_spec}'. Pass --fetch=always or verify the ref/commit exists."
    )


def cmd_checkout(args: argparse.Namespace, cache_root: Path) -> dict[str, Any]:
    dest = Path(args.dest).expanduser().resolve()
    if dest.exists():
        if not dest.is_dir() or any(dest.iterdir()):
            raise GitCacheError(f"Destination already exists and is non-empty: {dest}")
        created_dest = False
    else:
        created_dest = True

    canonical_key, normalized_url = normalize_repo_key(args.repo)
    entry_dir = cache_root / "repos" / make_entry_id(canonical_key)
    with file_lock(cache_root / "lock", timeout=args.lock_timeout):
        entry_dir.mkdir(parents=True, exist_ok=True)

    with file_lock(entry_dir / "lock", timeout=args.lock_timeout):
        repo_git = entry_dir / "repo.git"
        meta = read_json(entry_dir / "metadata.json", {})
        last_ts = parse_iso_ts(meta.get("last_fetched_at"))
        cache_initialized = repo_git.exists() and last_ts is not None

        extra_refs: list[str] = []
        if args.ref:
            extra_refs.append(args.ref)
        if args.base and not args.base.startswith("origin/"):
            # Only fetch extra if it looks like an explicit non-branch ref or commit OID.
            if args.base.startswith("refs/") or HEX_OID_RE.match(args.base):
                extra_refs.append(args.base)

        should_fetch = False
        if args.fetch == "always":
            should_fetch = True
        elif args.fetch == "never":
            if not cache_initialized:
                raise GitCacheError(
                    f"Cache entry '{entry_dir.name}' is not initialized and --fetch=never was set."
                )
            should_fetch = False
        else:
            # auto: fetch if uninitialized, stale beyond --max-age, or explicit --ref missing.
            age = (time.time() - last_ts) if last_ts is not None else float("inf")
            should_fetch = (not cache_initialized) or (age > args.max_age)
            if not should_fetch and extra_refs:
                for item in extra_refs:
                    chk = run_git(
                        ["rev-parse", "--verify", "-q", f"{item}^{{commit}}"],
                        git_dir=repo_git,
                        check=False,
                    )
                    if chk.returncode != 0:
                        should_fetch = True
                        break

        extra_map: dict[str, str] = {}
        if should_fetch:
            fetch_res = fetch_into_cache(
                entry_dir,
                normalized_url,
                prune=True,
                extra_refs=extra_refs,
                allow_prompt=args.allow_prompt,
            )
            meta = fetch_res["metadata"]
            extra_map = fetch_res["extra_refs"]
        else:
            ensure_cache_repo_configured(repo_git)

        default_branch = meta.get("default_branch") or detect_remote_default_branch(
            repo_git, normalized_url, allow_prompt=False
        )

        # Initialize the checkout atomically; clean up partial directory on failure.
        try:
            dest.mkdir(parents=True, exist_ok=True)
            init_cmd = ["init"]
            if args.ref_format:
                init_cmd.append(f"--ref-format={args.ref_format}")
            if default_branch:
                init_cmd.append(f"--initial-branch={default_branch}")
            init_cmd.append(str(dest))
            run_git(init_cmd)

            # Verify we initialized dest's own .git (and did not accidentally hit a parent repo).
            toplevel = Path(
                run_git(["rev-parse", "--show-toplevel"], cwd=dest).stdout.strip()
            ).resolve()
            if toplevel != dest:
                raise GitCacheError(
                    f"Repository root mismatch: expected {dest}, got {toplevel}"
                )

            git_dir = resolve_checkout_gitdir(dest)
            if git_dir is None:
                raise GitCacheError(f"Failed to locate .git directory in {dest}")

            alt_file = git_dir / "objects" / "info" / "alternates"
            alt_file.parent.mkdir(parents=True, exist_ok=True)
            alt_file.write_text(f"{(repo_git / 'objects').resolve()}\n", encoding="utf-8")

            run_git(["remote", "add", "origin", normalized_url], cwd=dest)
            populate_checkout_refs_from_cache(repo_git, dest, default_branch)

            if args.sparse:
                run_git(["sparse-checkout", "init", "--cone"], cwd=dest)
                run_git(["sparse-checkout", "set", *args.sparse], cwd=dest)

            checked_out_head: str | None = None
            if not args.no_checkout:
                if args.new_branch:
                    start_spec = args.ref or args.base or (
                        f"refs/remotes/origin/{default_branch}" if default_branch else None
                    )
                    if not start_spec:
                        raise GitCacheError(
                            "Remote repository has no commits/default branch; pass --no-checkout or --base."
                        )
                    target_oid = resolve_revision_in_cache_or_checkout(
                        dest, repo_git, start_spec, extra_map
                    )
                    run_git(["checkout", "-B", args.new_branch, target_oid], cwd=dest)
                    checked_out_head = args.new_branch
                elif args.ref:
                    target_oid = resolve_revision_in_cache_or_checkout(
                        dest, repo_git, args.ref, extra_map
                    )
                    run_git(["checkout", "--detach", target_oid], cwd=dest)
                    checked_out_head = target_oid
                elif args.branch:
                    remote_ref = f"refs/remotes/origin/{args.branch}"
                    has_remote_branch = (
                        run_git(["rev-parse", "--verify", "-q", remote_ref], cwd=dest, check=False).returncode
                        == 0
                    )
                    if not has_remote_branch:
                        target_oid = resolve_revision_in_cache_or_checkout(
                            dest, repo_git, args.branch, extra_map
                        )
                        if args.detach:
                            run_git(["checkout", "--detach", target_oid], cwd=dest)
                            checked_out_head = target_oid
                        else:
                            run_git(["checkout", "-B", args.branch, target_oid], cwd=dest)
                            checked_out_head = args.branch
                    elif args.detach:
                        run_git(["checkout", "--detach", remote_ref], cwd=dest)
                        checked_out_head = remote_ref
                    else:
                        run_git(["checkout", "-B", args.branch, "--track", remote_ref], cwd=dest)
                        checked_out_head = args.branch
                elif default_branch:
                    remote_ref = f"refs/remotes/origin/{default_branch}"
                    has_default = (
                        run_git(["rev-parse", "--verify", "-q", remote_ref], cwd=dest, check=False).returncode
                        == 0
                    )
                    if has_default:
                        if args.detach:
                            run_git(["checkout", "--detach", remote_ref], cwd=dest)
                            checked_out_head = remote_ref
                        else:
                            run_git(
                                ["checkout", "-B", default_branch, "--track", remote_ref],
                                cwd=dest,
                            )
                            checked_out_head = default_branch

            record = register_checkout_entry(entry_dir, dest, label=args.label)
        except Exception:
            if created_dest and dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            else:
                dot_git = dest / ".git"
                if dot_git.exists():
                    shutil.rmtree(dot_git, ignore_errors=True)
            raise

        head_oid = run_git(["rev-parse", "--verify", "-q", "HEAD"], cwd=dest, check=False).stdout.strip()
        return {
            "action": "checkout",
            "checkout_path": str(dest),
            "checkout_id": record["id"],
            "head": checked_out_head,
            "head_oid": head_oid or None,
            "fetched_network": should_fetch,
            "cache_entry_id": entry_dir.name,
            "cache_objects": str((repo_git / "objects").resolve()),
        }


def inspect_entry_status(entry_dir: Path) -> dict[str, Any]:
    repo_git = entry_dir / "repo.git"
    meta = read_json(entry_dir / "metadata.json", {})
    checkouts = load_checkouts_registry(entry_dir)
    inspected = [
        inspect_checkout_record(rec, repo_git)
        for _, rec in sorted(checkouts.items(), key=lambda kv: kv[1].get("path", ""))
    ]
    counts: dict[str, int] = {}
    for item in inspected:
        st = item["state"]
        counts[st] = counts.get(st, 0) + 1
    return {
        "entry_id": entry_dir.name,
        "entry_dir": str(entry_dir),
        "canonical_key": meta.get("canonical_key"),
        "urls": meta.get("urls", []),
        "default_branch": meta.get("default_branch"),
        "last_fetched_at": meta.get("last_fetched_at"),
        "last_gc_at": meta.get("last_gc_at"),
        "stats": dir_size_stats(repo_git),
        "checkout_counts": counts,
        "checkouts": inspected,
    }


def cmd_status(args: argparse.Namespace, cache_root: Path) -> dict[str, Any]:
    if args.repo:
        entries = [find_entry_dir(cache_root, args.repo)]
    else:
        entries = list_entry_dirs(cache_root)

    items = [inspect_entry_status(entry) for entry in entries]
    total_bytes = sum(i["stats"]["total_object_bytes"] for i in items)
    return {
        "action": "status",
        "cache_root": str(cache_root),
        "entry_count": len(items),
        "total_object_bytes": total_bytes,
        "entries": items,
    }


def cmd_register(args: argparse.Namespace, cache_root: Path) -> dict[str, Any]:
    checkout_path = Path(args.checkout).expanduser().resolve()
    entry_dir = find_entry_dir(cache_root, str(checkout_path))
    with file_lock(entry_dir / "lock", timeout=args.lock_timeout):
        rec = register_checkout_entry(entry_dir, checkout_path, label=args.label)
    return {
        "action": "register",
        "entry_id": entry_dir.name,
        "checkout": rec,
    }


def check_checkout_clean_for_removal(checkout_path: Path) -> list[str]:
    """Return list of safety warnings (dirty working tree, stashes, unpushed commits)."""
    issues: list[str] = []
    status_out = run_git(["status", "--porcelain"], cwd=checkout_path, check=False)
    if status_out.returncode == 0 and status_out.stdout.strip():
        lines = status_out.stdout.strip().splitlines()
        issues.append(f"{len(lines)} modified/untracked path(s) in working tree")

    stash_out = run_git(["stash", "list"], cwd=checkout_path, check=False)
    if stash_out.returncode == 0 and stash_out.stdout.strip():
        stashes = stash_out.stdout.strip().splitlines()
        issues.append(f"{len(stashes)} stashed change(s)")

    # Check for local commits not present on any remote tracking ref.
    unpushed = run_git(
        ["rev-list", "--count", "HEAD", "--not", "--remotes"],
        cwd=checkout_path,
        check=False,
    )
    if unpushed.returncode == 0:
        try:
            cnt = int(unpushed.stdout.strip())
            if cnt > 0:
                issues.append(f"{cnt} local commit(s) not on any remote-tracking ref")
        except ValueError:
            pass
    return issues


def cmd_remove(args: argparse.Namespace, cache_root: Path) -> dict[str, Any]:
    checkout_path = Path(args.checkout).expanduser().resolve()
    entry_dir: Path | None = None
    try:
        entry_dir = find_entry_dir(cache_root, str(checkout_path))
    except GitCacheError:
        # Also search registries in case the directory was already deleted.
        for cand in list_entry_dirs(cache_root):
            reg = load_checkouts_registry(cand)
            if any(Path(r["path"]).resolve() == checkout_path for r in reg.values()):
                entry_dir = cand
                break

    if checkout_path.exists():
        git_dir = resolve_checkout_gitdir(checkout_path)
        if git_dir is None and not args.force:
            raise GitCacheError(
                f"Refusing to remove non-Git directory without --force: {checkout_path}"
            )
        if git_dir is not None and not args.force:
            issues = check_checkout_clean_for_removal(checkout_path)
            if issues:
                raise GitCacheError(
                    f"Checkout {checkout_path} has unsaved work ({'; '.join(issues)}). "
                    "Commit/push or pass --force to discard."
                )

    removed_dir = False
    if not args.unregister_only and checkout_path.exists():
        shutil.rmtree(checkout_path)
        removed_dir = True

    unregistered_id: str | None = None
    deleted_pins = 0
    if entry_dir is not None:
        with file_lock(entry_dir / "lock", timeout=args.lock_timeout):
            repo_git = entry_dir / "repo.git"
            checkouts = load_checkouts_registry(entry_dir)
            matching_ids = [
                cid
                for cid, rec in checkouts.items()
                if Path(rec["path"]).resolve() == checkout_path
            ]
            for cid in matching_ids:
                info = inspect_checkout_record(checkouts[cid], repo_git)
                if args.unregister_only and info["state"] == "active" and not args.force:
                    raise GitCacheError(
                        f"Checkout {checkout_path} still borrows objects from {entry_dir.name}! "
                        "Run 'dissociate' first, 'remove' to delete the checkout, or pass --force."
                    )
                deleted_pins += delete_checkout_pins(repo_git, cid)
                del checkouts[cid]
                unregistered_id = cid
            if matching_ids:
                save_checkouts_registry(entry_dir, checkouts)

    return {
        "action": "unregister" if args.unregister_only else "remove",
        "checkout_path": str(checkout_path),
        "removed_directory": removed_dir,
        "entry_id": entry_dir.name if entry_dir else None,
        "unregistered_checkout_id": unregistered_id,
        "deleted_pin_refs": deleted_pins,
    }


def dissociate_single_checkout(checkout_path: Path, cache_root: Path, lock_timeout: float) -> dict[str, Any]:
    """Copy borrowed objects into checkout's own .git/objects, verify via fsck, and unlink alternates."""
    checkout_path = checkout_path.resolve()
    git_dir = resolve_checkout_gitdir(checkout_path)
    if git_dir is None:
        raise GitCacheError(f"Not a Git checkout: {checkout_path}")

    alt_file = git_dir / "objects" / "info" / "alternates"
    if not alt_file.is_file():
        return {
            "checkout_path": str(checkout_path),
            "status": "already_standalone",
        }

    entry_dir: Path | None = None
    try:
        entry_dir = find_entry_dir(cache_root, str(checkout_path))
    except GitCacheError:
        entry_dir = None

    def _repack_and_verify() -> None:
        # Pack all reachable objects (including borrowed alternate objects) into local packfile.
        run_git(["repack", "-a", "-d"], cwd=checkout_path)
        backup = alt_file.with_suffix(".alternates.bak")
        os.replace(alt_file, backup)
        try:
            fsck = run_git(["fsck", "--full", "--no-dangling"], cwd=checkout_path, check=False)
            if fsck.returncode != 0:
                raise GitCacheError(
                    f"Post-dissociation git fsck failed; restored alternates: {fsck.stderr.strip()}"
                )
        except Exception:
            if backup.exists() and not alt_file.exists():
                os.replace(backup, alt_file)
            raise
        backup.unlink(missing_ok=True)

    deleted_pins = 0
    unregistered_id: str | None = None
    if entry_dir is not None:
        with file_lock(entry_dir / "lock", timeout=lock_timeout):
            _repack_and_verify()
            checkouts = load_checkouts_registry(entry_dir)
            for cid, rec in list(checkouts.items()):
                if Path(rec["path"]).resolve() == checkout_path:
                    deleted_pins += delete_checkout_pins(entry_dir / "repo.git", cid)
                    del checkouts[cid]
                    unregistered_id = cid
            save_checkouts_registry(entry_dir, checkouts)
    else:
        _repack_and_verify()

    return {
        "checkout_path": str(checkout_path),
        "status": "dissociated",
        "entry_id": entry_dir.name if entry_dir else None,
        "unregistered_checkout_id": unregistered_id,
        "deleted_pin_refs": deleted_pins,
    }


def cmd_dissociate(args: argparse.Namespace, cache_root: Path) -> dict[str, Any]:
    res = dissociate_single_checkout(
        Path(args.checkout).expanduser(), cache_root, args.lock_timeout
    )
    return {"action": "dissociate", **res}


def gc_single_entry(
    entry_dir: Path,
    *,
    prune_expiry: str,
    dry_run: bool,
    scan_dirs: list[Path],
    force_inaccessible: bool,
    lock_timeout: float,
) -> dict[str, Any]:
    """Safely garbage-collect a single shared cache repository."""
    with file_lock(entry_dir / "lock", timeout=lock_timeout):
        repo_git = entry_dir / "repo.git"
        ensure_cache_repo_configured(repo_git)
        before_stats = dir_size_stats(repo_git)

        # 1. Discover any unregistered checkouts in --scan-dir roots.
        auto_registered: list[str] = []
        if scan_dirs:
            found = scan_unregistered_checkouts(scan_dirs, repo_git)
            existing_paths = {
                Path(r["path"]).resolve() for r in load_checkouts_registry(entry_dir).values()
            }
            for chk_path in found:
                if chk_path not in existing_paths:
                    auto_registered.append(str(chk_path))
                    if not dry_run:
                        register_checkout_entry(entry_dir, chk_path, label="auto-discovered")

        checkouts = load_checkouts_registry(entry_dir)
        active_synced: list[str] = []
        stale_pruned: list[str] = []
        inaccessible: list[dict[str, str]] = []
        sync_errors: list[dict[str, str]] = []

        updated_checkouts = dict(checkouts)
        for cid, rec in sorted(checkouts.items()):
            info = inspect_checkout_record(rec, repo_git)
            state = info["state"]
            if state in ("missing", "dissociated"):
                stale_pruned.append(info["path"])
                if not dry_run:
                    delete_checkout_pins(repo_git, cid)
                    updated_checkouts.pop(cid, None)
            elif state == "inaccessible":
                inaccessible.append({"path": info["path"], "reason": info["reason"]})
            elif state == "active":
                if dry_run:
                    active_synced.append(info["path"])
                else:
                    try:
                        pins = sync_checkout_pins(
                            repo_git, cid, Path(info["path"]), Path(info["git_dir"])
                        )
                        updated_rec = dict(rec)
                        updated_rec["last_synced_at"] = utc_now_iso()
                        updated_rec.update(pins)
                        updated_checkouts[cid] = updated_rec
                        active_synced.append(info["path"])
                    except Exception as exc:  # pylint: disable=broad-except
                        sync_errors.append({"path": info["path"], "error": str(exc)})

        if not dry_run and updated_checkouts != checkouts:
            save_checkouts_registry(entry_dir, updated_checkouts)

        unsafe_to_prune = bool(sync_errors) or (bool(inaccessible) and not force_inaccessible)

        if dry_run:
            planned_mode = (
                "repack_keep_unreachable"
                if unsafe_to_prune or prune_expiry == "never"
                else f"gc_cruft_prune:{prune_expiry}"
            )
            return {
                "entry_id": entry_dir.name,
                "dry_run": True,
                "planned_mode": planned_mode,
                "auto_discovered_checkouts": auto_registered,
                "active_checkouts": active_synced,
                "stale_checkouts_to_prune": stale_pruned,
                "inaccessible_checkouts": inaccessible,
                "sync_errors": sync_errors,
                "before_stats": before_stats,
            }

        if unsafe_to_prune or prune_expiry == "never":
            # Non-destructive compaction: pack loose objects and consolidate packs,
            # keeping 100% of unreachable objects safe.
            run_git(["repack", "-a", "-d", "-k", "--write-bitmap-index"], git_dir=repo_git)
            gc_mode = "repack_keep_unreachable"
        elif prune_expiry == "now":
            run_git(
                ["reflog", "expire", "--expire=now", "--expire-unreachable=now", "--all"],
                git_dir=repo_git,
                check=False,
            )
            run_git(["gc", "--no-cruft", "--prune=now"], git_dir=repo_git)
            gc_mode = "gc_prune_now"
        else:
            run_git(
                [
                    "reflog",
                    "expire",
                    f"--expire={prune_expiry}",
                    f"--expire-unreachable={prune_expiry}",
                    "--all",
                ],
                git_dir=repo_git,
                check=False,
            )
            run_git(["gc", "--cruft", f"--prune={prune_expiry}"], git_dir=repo_git)
            gc_mode = f"gc_cruft_prune:{prune_expiry}"

        run_git(["commit-graph", "write", "--reachable"], git_dir=repo_git, check=False)

        meta_path = entry_dir / "metadata.json"
        meta = read_json(meta_path, {})
        meta["last_gc_at"] = utc_now_iso()
        meta["last_gc_mode"] = gc_mode
        atomic_write_json(meta_path, meta)

        after_stats = dir_size_stats(repo_git)
        return {
            "entry_id": entry_dir.name,
            "dry_run": False,
            "gc_mode": gc_mode,
            "auto_discovered_checkouts": auto_registered,
            "active_checkouts": active_synced,
            "stale_checkouts_pruned": stale_pruned,
            "inaccessible_checkouts": inaccessible,
            "sync_errors": sync_errors,
            "before_stats": before_stats,
            "after_stats": after_stats,
            "reclaimed_bytes": before_stats["total_object_bytes"]
            - after_stats["total_object_bytes"],
        }


def cmd_gc(args: argparse.Namespace, cache_root: Path) -> dict[str, Any]:
    if args.repo:
        entries = [find_entry_dir(cache_root, args.repo)]
    else:
        entries = list_entry_dirs(cache_root)

    scan_dirs = [Path(p) for p in (args.scan_dir or [])]
    results = [
        gc_single_entry(
            entry,
            prune_expiry=args.prune,
            dry_run=args.dry_run,
            scan_dirs=scan_dirs,
            force_inaccessible=args.force_inaccessible,
            lock_timeout=args.lock_timeout,
        )
        for entry in entries
    ]
    reclaimed = sum(r.get("reclaimed_bytes", 0) for r in results)
    return {
        "action": "gc",
        "cache_root": str(cache_root),
        "dry_run": args.dry_run,
        "reclaimed_bytes": reclaimed,
        "entries": results,
    }


def cmd_drop(args: argparse.Namespace, cache_root: Path) -> dict[str, Any]:
    if not args.repo and not args.unused:
        raise GitCacheError("Specify a cache entry/URL to drop, or pass --unused.")

    if args.unused:
        candidates = list_entry_dirs(cache_root)
    else:
        candidates = [find_entry_dir(cache_root, args.repo)]

    dropped: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    with file_lock(cache_root / "lock", timeout=args.lock_timeout):
        for entry in candidates:
            with file_lock(entry / "lock", timeout=args.lock_timeout):
                repo_git = entry / "repo.git"
                meta = read_json(entry / "metadata.json", {})
                if args.min_age_days > 0:
                    last_ts = parse_iso_ts(
                        meta.get("last_fetched_at") or meta.get("created_at")
                    )
                    if last_ts is not None:
                        age_days = (time.time() - last_ts) / 86400.0
                        if age_days < args.min_age_days:
                            skipped.append(
                                {
                                    "entry_id": entry.name,
                                    "reason": f"age_days ({age_days:.1f}) < {args.min_age_days}",
                                }
                            )
                            continue

                checkouts = load_checkouts_registry(entry)
                inspected = [inspect_checkout_record(rec, repo_git) for rec in checkouts.values()]
                active = [i for i in inspected if i["state"] == "active"]
                inaccessible = [i for i in inspected if i["state"] == "inaccessible"]

                if inaccessible:
                    msg = f"Entry {entry.name} has {len(inaccessible)} inaccessible checkout(s)"
                    if args.unused:
                        skipped.append({"entry_id": entry.name, "reason": msg})
                        continue
                    raise GitCacheError(
                        f"{msg}: {[i['path'] for i in inaccessible]}. Cannot safely drop cache."
                    )

                if active:
                    if args.unused:
                        skipped.append(
                            {
                                "entry_id": entry.name,
                                "reason": f"{len(active)} active checkout(s)",
                            }
                        )
                        continue
                    if not args.dissociate_checkouts and not args.force:
                        raise GitCacheError(
                            f"Cache entry '{entry.name}' still backs {len(active)} active checkout(s): "
                            f"{[i['path'] for i in active]}. "
                            "Pass --dissociate-checkouts to make them standalone first, or remove the checkouts."
                        )

            # If --dissociate-checkouts was requested on a targeted drop, dissociate outside entry lock
            # (dissociate_single_checkout acquires entry lock cleanly per checkout).
            if active and args.dissociate_checkouts and not args.dry_run:
                for act in active:
                    dissociate_single_checkout(Path(act["path"]), cache_root, args.lock_timeout)

            with file_lock(entry / "lock", timeout=args.lock_timeout):
                stats = dir_size_stats(entry / "repo.git")
                if not args.dry_run:
                    shutil.rmtree(entry)
                dropped.append(
                    {
                        "entry_id": entry.name,
                        "canonical_key": meta.get("canonical_key"),
                        "reclaimed_bytes": stats["total_object_bytes"],
                        "dry_run": args.dry_run,
                    }
                )

    return {
        "action": "drop",
        "cache_root": str(cache_root),
        "dry_run": args.dry_run,
        "dropped": dropped,
        "skipped": skipped,
    }


def format_bytes(num_bytes: int) -> str:
    sign = "-" if num_bytes < 0 else ""
    val = float(abs(num_bytes))
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if val < 1024.0 or unit == "TiB":
            return f"{sign}{val:.1f} {unit}" if unit != "B" else f"{sign}{int(val)} B"
        val /= 1024.0
    return f"{num_bytes} B"


def print_human(result: dict[str, Any]) -> None:
    action = result.get("action")
    if action == "checkout":
        net = "fetched remote" if result["fetched_network"] else "reused warm cache"
        print(f"Created checkout: {result['checkout_path']}")
        print(f"  HEAD:        {result['head']} ({result['head_oid'] or 'unborn'})")
        print(f"  Cache entry: {result['cache_entry_id']} ({net})")
        print(f"  Alternates:  {result['cache_objects']}")
        return

    if action in ("fetch", "fetch_all"):
        if action == "fetch":
            print(
                f"Fetched {result['canonical_key']} -> {result['entry_id']} "
                f"(default: {result['default_branch']}, objects: {format_bytes(result['stats']['total_object_bytes'])})"
            )
        else:
            print(f"Fetched {len(result['fetched'])} cached repositor(ies) in {result['cache_root']}:")
            for item in result["fetched"]:
                print(
                    f"  - {item['entry_id']} ({item['canonical_key']}): "
                    f"{format_bytes(item['stats']['total_object_bytes'])}"
                )
        return

    if action == "status":
        print(
            f"Cache root: {result['cache_root']} "
            f"({result['entry_count']} repo(s), {format_bytes(result['total_object_bytes'])} total)"
        )
        for entry in result["entries"]:
            st = entry["stats"]
            print(f"\n- {entry['entry_id']} [{entry['canonical_key']}]")
            print(
                f"  Objects: {format_bytes(st['total_object_bytes'])} "
                f"(packs: {st['pack_count']} / {format_bytes(st['pack_bytes'])}, "
                f"cruft: {st['cruft_count']} / {format_bytes(st['cruft_bytes'])}, "
                f"loose: {st['loose_count']} / {format_bytes(st['loose_bytes'])})"
            )
            print(
                f"  Default branch: {entry['default_branch']} | "
                f"Last fetch: {entry['last_fetched_at'] or 'never'} | "
                f"Last GC: {entry['last_gc_at'] or 'never'}"
            )
            if not entry["checkouts"]:
                print("  Checkouts: (none)")
            else:
                print(f"  Checkouts ({len(entry['checkouts'])}):")
                for chk in entry["checkouts"]:
                    lbl = f" [{chk['label']}]" if chk.get("label") else ""
                    print(f"    * [{chk['state']}] {chk['path']}{lbl} ({chk['reason']})")
        return

    if action == "gc":
        prefix = "[DRY RUN] " if result["dry_run"] else ""
        print(
            f"{prefix}GC completed across {len(result['entries'])} entry/entries "
            f"(reclaimed: {format_bytes(result['reclaimed_bytes'])})"
        )
        for item in result["entries"]:
            mode = item.get("gc_mode") or item.get("planned_mode")
            print(f"  - {item['entry_id']}: mode={mode}")
            print(
                f"    active={len(item['active_checkouts'])}, "
                f"stale_pruned={len(item.get('stale_checkouts_pruned', item.get('stale_checkouts_to_prune', [])))}, "
                f"inaccessible={len(item['inaccessible_checkouts'])}"
            )
            if "reclaimed_bytes" in item:
                print(
                    f"    size: {format_bytes(item['before_stats']['total_object_bytes'])} -> "
                    f"{format_bytes(item['after_stats']['total_object_bytes'])} "
                    f"(reclaimed {format_bytes(item['reclaimed_bytes'])})"
                )
        return

    if action in ("remove", "unregister"):
        print(
            f"{action.capitalize()}d checkout: {result['checkout_path']} "
            f"(entry={result['entry_id']}, unpinned={result['deleted_pin_refs']} ref(s))"
        )
        return

    if action == "dissociate":
        print(f"Dissociated checkout: {result['checkout_path']} ({result['status']})")
        return

    if action == "drop":
        prefix = "[DRY RUN] " if result["dry_run"] else ""
        print(f"{prefix}Dropped {len(result['dropped'])} cache entry/entries:")
        for d in result["dropped"]:
            print(f"  - {d['entry_id']} ({format_bytes(d['reclaimed_bytes'])})")
        for s in result["skipped"]:
            print(f"  - skipped {s['entry_id']}: {s['reason']}")
        return

    print(json.dumps(result, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage parallel Git checkouts with an XDG-compliant shared object cache."
    )
    parser.add_argument(
        "--cache-dir",
        help="Override cache directory (default: $GIT_CACHE_DIR or $XDG_CACHE_HOME/git-cache or ~/.cache/git-cache)",
    )
    parser.add_argument(
        "--lock-timeout",
        type=float,
        default=300.0,
        help="Seconds to wait for cache locks before failing (default: 300)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output to stdout",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    p_chk = sub.add_parser(
        "checkout",
        help="Create a parallel Git checkout backed by the shared object cache",
    )
    p_chk.add_argument("repo", help="Remote repository URL or local repository path")
    p_chk.add_argument("dest", help="Destination checkout directory")
    p_chk.add_argument("--branch", help="Existing remote branch name to check out")
    p_chk.add_argument(
        "-b",
        "--new-branch",
        help="Create and check out a new local branch name",
    )
    p_chk.add_argument(
        "--base",
        help="Starting revision when creating --new-branch (default: remote HEAD)",
    )
    p_chk.add_argument(
        "--ref",
        help="Arbitrary ref or commit SHA to fetch/check out (e.g. refs/meta/config, refs/pull/12/head)",
    )
    p_chk.add_argument(
        "--detach",
        action="store_true",
        help="Check out target revision with detached HEAD",
    )
    p_chk.add_argument(
        "-n",
        "--no-checkout",
        action="store_true",
        help="Configure repository, origin, and alternates without populating working tree",
    )
    p_chk.add_argument(
        "--sparse",
        nargs="+",
        help="Initialize cone-mode sparse-checkout for the specified directories",
    )
    p_chk.add_argument(
        "--ref-format",
        choices=("files", "reftable"),
        help="Explicit Git ref storage format (use 'files' if colocating Jujutsu/jj)",
    )
    p_chk.add_argument(
        "--fetch",
        choices=("auto", "always", "never"),
        default="auto",
        help="Cache refresh policy: auto (default), always, or never (offline)",
    )
    p_chk.add_argument(
        "--max-age",
        type=float,
        default=60.0,
        help="With --fetch=auto, reuse warm cache without network fetch if younger than N seconds (default: 60)",
    )
    p_chk.add_argument("--label", help="Optional agent/task label recorded in cache registry")
    p_chk.add_argument(
        "--allow-prompt",
        action="store_true",
        help="Allow interactive Git credential prompts (disabled by default)",
    )

    p_fetch = sub.add_parser("fetch", help="Warm or refresh cached repository objects")
    p_fetch.add_argument("repo", nargs="?", help="Repository URL, canonical key, or entry ID")
    p_fetch.add_argument("--all", action="store_true", help="Refresh all cached repositories")
    p_fetch.add_argument(
        "--ref",
        action="append",
        help="Additional ref or commit SHA to fetch into cache (repeatable)",
    )
    p_fetch.add_argument(
        "--no-prune",
        action="store_true",
        help="Do not prune deleted upstream branches/tags from refs/remotes/origin/*",
    )
    p_fetch.add_argument("--allow-prompt", action="store_true", help="Allow credential prompts")

    p_status = sub.add_parser("status", aliases=["list"], help="Inspect cache entries and checkouts")
    p_status.add_argument("repo", nargs="?", help="Optional repo URL, entry ID, or checkout path")

    p_reg = sub.add_parser("register", help="Register an existing alternate-backed checkout")
    p_reg.add_argument("checkout", help="Path to checkout directory")
    p_reg.add_argument("--label", help="Optional agent/task label")

    p_rm = sub.add_parser(
        "remove",
        help="Safely verify, delete, and unregister a finished agent checkout",
    )
    p_rm.add_argument("checkout", help="Path to checkout directory")
    p_rm.add_argument(
        "--unregister-only",
        action="store_true",
        help="Only remove registry metadata without deleting checkout directory",
    )
    p_rm.add_argument(
        "--force",
        action="store_true",
        help="Remove even if working tree has uncommitted changes or unpushed local commits",
    )

    p_dissoc = sub.add_parser(
        "dissociate",
        help="Repack shared objects into checkout, verify standalone fsck, and detach from cache",
    )
    p_dissoc.add_argument("checkout", help="Path to checkout directory")

    p_gc = sub.add_parser(
        "gc",
        help="Safely garbage-collect shared objects after pinning all live checkout roots",
    )
    p_gc.add_argument("repo", nargs="?", help="Optional repo URL, entry ID, or checkout path")
    p_gc.add_argument(
        "--prune",
        default="14.days.ago",
        help="Cruft expiration window passed to git gc --prune=<date> (default: 14.days.ago; use 'now' or 'never')",
    )
    p_gc.add_argument(
        "--scan-dir",
        action="append",
        help="Workspace directory to scan for unregistered alternate-backed checkouts before GC (repeatable)",
    )
    p_gc.add_argument("--dry-run", action="store_true", help="Report GC plan without mutating cache")
    p_gc.add_argument(
        "--force-inaccessible",
        action="store_true",
        help="Allow pruning even when some registered checkouts are inaccessible from the current mount/sandbox (unsafe)",
    )

    p_drop = sub.add_parser("drop", help="Evict unused or specified cached repositories")
    p_drop.add_argument("repo", nargs="?", help="Repo URL, canonical key, or entry ID")
    p_drop.add_argument(
        "--unused",
        action="store_true",
        help="Drop all cached repositories that have zero active or inaccessible checkouts",
    )
    p_drop.add_argument(
        "--min-age-days",
        type=float,
        default=0.0,
        help="Only drop entries not fetched within the last N days (default: 0)",
    )
    p_drop.add_argument(
        "--dissociate-checkouts",
        action="store_true",
        help="Automatically dissociate (repack + fsck) active checkouts before dropping targeted entry",
    )
    p_drop.add_argument("--force", action="store_true", help="Force drop despite active checkouts (dangerous)")
    p_drop.add_argument("--dry-run", action="store_true", help="Preview entries that would be dropped")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    cache_root = resolve_cache_root(args.cache_dir)

    dispatch = {
        "checkout": cmd_checkout,
        "fetch": cmd_fetch,
        "status": cmd_status,
        "list": cmd_status,
        "register": cmd_register,
        "remove": cmd_remove,
        "dissociate": cmd_dissociate,
        "gc": cmd_gc,
        "drop": cmd_drop,
    }

    try:
        result = dispatch[args.command](args, cache_root)
    except GitCacheError as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({"ok": True, **result}, indent=2))
    else:
        print_human(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
