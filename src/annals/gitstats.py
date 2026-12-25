"""Read-only git statistics for member repos."""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RepoStats:
    commits: int
    first: str | None
    last: str | None
    monthly: dict[str, int]


def _git(path: Path, *args: str) -> str:
    result = subprocess.run(
        ("git", "-C", str(path), *args),
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
    )
    return result.stdout


def upstream_changed_logs(path: Path, logs: tuple[Path, ...]) -> bool:
    """Check local tracking refs only. Missing upstreams cannot prove staleness."""
    try:
        return bool(
            _git(
                path,
                "log",
                "-1",
                "--format=%H",
                "HEAD..@{upstream}",
                "--",
                *(str(log) for log in logs),
            )
        )
    except OSError, subprocess.CalledProcessError:
        return False


def repo_stats(
    path: Path,
    authors: tuple[str, ...] = (),
    exclude_messages: tuple[str, ...] = (),
) -> RepoStats | None:
    """Commit counts and author-date histogram from git log.

    None when the path is not a git repo or has no matching commits. Author
    date (%as) on purpose: it reflects when the work was written, not when a
    rebase landed it. `authors` is a set of git --author patterns (OR); the
    filter keeps fork histories from counting upstream commits. An empty
    tuple counts every commit on HEAD. `exclude_messages` drops commits
    whose subject (%s) matches any regex pattern.
    """
    try:
        fmt = "%as%x1f%s" if exclude_messages else "%as"
        args = ["log", f"--format={fmt}"]
        for author in authors:
            args += ["--author", author]
        out = _git(path, *args)
    except subprocess.CalledProcessError, FileNotFoundError:
        return None
    if exclude_messages:
        patterns = tuple(re.compile(p) for p in exclude_messages)
        dates: list[str] = []
        for line in out.splitlines():
            day, sep, subject = line.partition("\x1f")
            if sep and not any(p.search(subject) for p in patterns):
                dates.append(day)
    else:
        dates = out.split()
    if not dates:
        return None
    monthly: dict[str, int] = {}
    for d in dates:
        month = d[:7]
        monthly[month] = monthly.get(month, 0) + 1
    return RepoStats(
        commits=len(dates), first=dates[-1], last=dates[0], monthly=monthly
    )


def tag_dates(path: Path) -> dict[str, str]:
    """Tag name -> creatordate (ISO short) for every tag; empty when none."""
    try:
        out = _git(
            path,
            "for-each-ref",
            "refs/tags",
            "--format=%(refname:short)|%(creatordate:short)",
        )
    except subprocess.CalledProcessError, FileNotFoundError:
        return {}
    tags: dict[str, str] = {}
    for line in out.splitlines():
        name, sep, date = line.partition("|")
        if sep and date:
            tags[name] = date
    return tags
