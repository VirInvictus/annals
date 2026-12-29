"""Workspace discovery: classify directories under the workspace root."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import Config, ConfigError


@dataclass(frozen=True)
class Repo:
    name: str
    path: Path
    has_patchnotes: bool
    stats_only: bool
    patchnotes_paths: tuple[Path, ...] = ()


def discover(config: Config) -> tuple[list[Repo], list[str], list[tuple[str, str]]]:
    """Return (tracked repos sorted by name, ignored directory names,
    (dropped, kept) name pairs for entries resolving to an already kept
    repository path).

    A directory with a patchnotes.md (or configured [patchnotes] paths) is a
    release repo; a stats_only name is tracked for commit activity alone;
    anything else is reported as ignored so an owned repo is never silently
    missed. An excluded name is never read, and neither is an entry
    resolving into an excluded real directory (a symlink alias into it,
    whatever its own name). An excluded name that is itself a symlink
    excludes only that name, and exclusion never propagates from outside
    the workspace or from the workspace root itself, so no single exclude
    entry can empty the record.

    Two entries resolving to the same real path (a symlink alias) collapse
    to one repo so the record never renders the same repository twice: the
    configured name ([patchnotes]/[stats_only]) wins, then the real
    directory over a symlink alias, then sort order. The dropped names are
    returned paired against the survivor so the caller can warn; they never
    silently disappear.
    """
    ws_real = config.workspace.resolve()
    excluded_paths: list[Path] = []
    for name in config.exclude:
        entry = config.workspace / name
        resolved = entry.resolve()
        # Propagate exclusion through real directories only: a symlink's
        # own name excludes just that name, and a path resolving outside
        # the workspace (or to the workspace root) would otherwise empty
        # the whole record through one ancestor match.
        if (
            entry.is_symlink()
            or not resolved.exists()
            or resolved == ws_real
            or not resolved.is_relative_to(ws_real)
        ):
            continue
        excluded_paths.append(resolved)
    repos: list[Repo] = []
    ignored: list[str] = []
    for child in sorted(config.workspace.iterdir(), key=lambda p: p.name):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if child.name in config.exclude:
            continue
        if any(child.resolve().is_relative_to(path) for path in excluded_paths):
            continue
        if child.name in config.stats_only:
            repos.append(Repo(child.name, child, has_patchnotes=False, stats_only=True))
        elif child.name in config.patchnotes:
            paths: list[Path] = []
            repo_root = child.resolve()
            for rel in config.patchnotes[child.name]:
                candidate = child / rel
                if not candidate.is_file() or not candidate.resolve().is_relative_to(
                    repo_root
                ):
                    raise ConfigError(
                        f"[patchnotes] {child.name!r} release log not found: {rel}"
                    )
                paths.append(candidate)
            repos.append(
                Repo(
                    child.name,
                    child,
                    has_patchnotes=True,
                    stats_only=False,
                    patchnotes_paths=tuple(paths),
                )
            )
        elif (child / "patchnotes.md").is_file():
            repos.append(
                Repo(
                    child.name,
                    child,
                    has_patchnotes=True,
                    stats_only=False,
                    patchnotes_paths=(child / "patchnotes.md",),
                )
            )
        else:
            ignored.append(child.name)
    kept: list[Repo] = []
    kept_at: dict[str, int] = {}
    dropped_by_path: dict[str, list[str]] = {}
    for repo in repos:
        real = str(repo.path.resolve())
        at = kept_at.get(real)
        if at is None:
            kept_at[real] = len(kept)
            kept.append(repo)
            continue
        winner = kept[at]
        if _collapse_rank(repo, config) < _collapse_rank(winner, config):
            kept[at] = repo
            dropped_by_path.setdefault(real, []).append(winner.name)
        else:
            dropped_by_path.setdefault(real, []).append(repo.name)
    # Keep the documented name order even when a late alias displaced an
    # earlier entry, and pair every dropped name against the survivor that
    # actually renders.
    kept.sort(key=lambda r: r.name)
    duplicates = [
        (dropped, winner.name)
        for winner in kept
        for dropped in dropped_by_path.get(str(winner.path.resolve()), ())
    ]
    return kept, ignored, duplicates


def _collapse_rank(repo: Repo, config: Config) -> tuple[int, int, str]:
    """Collapse preference: configured names first, real directories over
    symlink aliases, then sort order."""
    configured = repo.name in config.patchnotes or repo.name in config.stats_only
    return (0 if configured else 1, 1 if repo.path.is_symlink() else 0, repo.name)
