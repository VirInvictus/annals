"""annals command-line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TextIO

from . import __version__
from .adoption import load_adoption
from .config import Config, ConfigError, load_config
from .discover import discover
from .gitstats import repo_stats, tag_dates, upstream_changed_logs
from .init import run_init
from .languages import repo_languages
from .parse import Entry, parse_patchnotes, resolve_dates
from .render import (
    Record,
    RepoRecord,
    render,
    render_feed,
    render_ledger,
    render_site,
)


def build(config: Config) -> Record:
    repos, ignored, duplicates = discover(config)
    for dropped, kept_name in duplicates:
        print(
            f"annals: warning: {dropped} resolves to the same repository as "
            f"{kept_name}; collapsed to one row.",
            file=sys.stderr,
        )
    records: list[RepoRecord] = []
    for repo in repos:
        stats = repo_stats(repo.path, config.authors, config.exclude_messages)
        tags = tag_dates(repo.path)
        entries: list[Entry] = []
        dupes = 0
        if repo.has_patchnotes:
            paths = repo.patchnotes_paths or (repo.path / "patchnotes.md",)
            if upstream_changed_logs(repo.path, paths):
                print(
                    f"annals: warning: {repo.name} is behind its local upstream "
                    "tracking ref on release notes. Using the checked-out files.",
                    file=sys.stderr,
                )
            for log_path in paths:
                text = log_path.read_text(encoding="utf-8")
                parsed, file_dupes = parse_patchnotes(repo.name, text)
                resolve_dates(parsed, tags, stats.first if stats else None)
                entries.extend(parsed)
                dupes += file_dupes
            if len(paths) > 1:
                # Multiple logs per repo: sort newest-first by resolved date so
                # entries[0] stays the repo's latest release, and renumber index
                # sequentially so timeline ordering never collides across logs.
                entries.sort(key=lambda e: e.resolved or "", reverse=True)
                for i, e in enumerate(entries):
                    e.index = i
        languages = (
            None if repo.name in config.language_exclude else repo_languages(repo.path)
        )
        records.append(
            RepoRecord(
                name=repo.name,
                entries=entries,
                dupes=dupes,
                stats=stats,
                languages=languages,
                tags=tags,
                has_patchnotes=repo.has_patchnotes,
            )
        )
    anchored = [e.resolved for rec in records for e in rec.entries if e.resolved]
    activity = [r.stats.last for r in records if r.stats and r.stats.last]
    latest = max(activity + anchored) if activity + anchored else _today()
    adoption = (
        load_adoption(
            config.adoption.cache,
            config.adoption.pypi,
            config.adoption.crates,
            config.adoption.mirrors,
        )
        if config.adoption is not None
        else None
    )
    return Record(
        repos=records,
        ignored=ignored,
        generator=f"annals {__version__}",
        authors=config.authors,
        authors_display=config.authors_display,
        latest=latest,
        intro=config.intro,
        descriptions=config.descriptions,
        links=config.links,
        adoption=adoption,
    )


def _today() -> str:
    from datetime import date

    return date.today().isoformat()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="annals",
        description=(
            "Render a workspace work record (ANNALS.md) from patchnotes and"
            " git history."
        ),
    )
    parser.add_argument(
        "--config", type=Path, default=None, help="alternate annals.toml path"
    )
    parser.add_argument(
        "--stdout", action="store_true", help="print the record instead of writing it"
    )
    parser.add_argument(
        "--check", action="store_true", help="exit 1 when ANNALS.md is stale"
    )
    subparsers = parser.add_subparsers(dest="command")
    init_parser = subparsers.add_parser(
        "init", help="write a starter annals.toml by asking a few questions"
    )
    init_parser.add_argument(
        "path",
        nargs="?",
        default=None,
        help="where to write the config (default: ./annals.toml)",
    )
    args = parser.parse_args(argv)

    if args.command == "init":
        return run_init(args.path)

    try:
        config = load_config(args.config)
        record = build(config)
    except ConfigError as exc:
        print(f"annals: {exc}", file=sys.stderr)
        return 2
    text = render(record)

    if args.check:
        return _check(config, text)
    if args.stdout:
        sys.stdout.write(text)
        _summarize(record, sys.stderr)
        return 0
    config.output.write_text(text, encoding="utf-8")
    print(f"annals: wrote {config.output}")
    if config.site is not None:
        site_text = render_site(record, config.site.front_matter)
        config.site.path.parent.mkdir(parents=True, exist_ok=True)
        config.site.path.write_text(site_text, encoding="utf-8")
        print(f"annals: wrote {config.site.path}")
    if config.ledger is not None:
        config.ledger.path.parent.mkdir(parents=True, exist_ok=True)
        config.ledger.path.write_text(
            render_ledger(record, config.ledger), encoding="utf-8"
        )
        print(f"annals: wrote {config.ledger.path}")
    if config.feed is not None:
        config.feed.path.parent.mkdir(parents=True, exist_ok=True)
        feed_text = render_feed(record, config.feed)
        config.feed.path.write_text(feed_text, encoding="utf-8")
        print(f"annals: wrote {config.feed.path}")
    _summarize(record, sys.stdout)
    return 0


def _check(config: Config, text: str) -> int:
    try:
        current = config.output.read_text(encoding="utf-8")
    except FileNotFoundError:
        print(
            f"annals: {config.output} does not exist; run `annals` to generate it",
            file=sys.stderr,
        )
        return 1
    if current == text:
        print("annals: ANNALS.md is current")
        return 0
    print("annals: ANNALS.md is stale; regenerate with `annals`", file=sys.stderr)
    return 1


def _summarize(record: Record, file: TextIO) -> None:
    total = sum(len(r.entries) for r in record.repos)
    dupes = sum(r.dupes for r in record.repos)
    approx = sum(1 for r in record.repos for e in r.entries if e.approx)
    print(
        f"annals: {len(record.repos)} repos · {total} entries · "
        f"{dupes} duplicates collapsed · {approx} approximate dates",
        file=file,
    )
    if record.ignored:
        print(
            f"annals: ignored (no patchnotes.md, not in stats_only): {', '.join(record.ignored)}",
            file=file,
        )


if __name__ == "__main__":
    raise SystemExit(main())
