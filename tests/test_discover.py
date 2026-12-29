"""Discovery tests: duplicate-path collapse and directory classification."""

from __future__ import annotations

from pathlib import Path

from annals.config import Config
from annals.discover import discover


def _config(ws: Path, **overrides) -> Config:
    return Config(workspace=ws, output=ws.parent / "ANNALS.md", **overrides)


def _release(ws: Path, name: str) -> None:
    """A plain release repo: directory + root patchnotes.md, no git needed."""
    (ws / name).mkdir(parents=True)
    (ws / name / "patchnotes.md").write_text(
        "## v1.0.0 (2026-01-01)\n", encoding="utf-8"
    )


def test_alias_of_configured_repo_collapses(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    _release(ws, "alpha")
    (ws / "beta").symlink_to(ws / "alpha")
    config = _config(ws, patchnotes={"alpha": ("patchnotes.md",)})
    repos, ignored, duplicates = discover(config)
    assert [r.name for r in repos] == ["alpha"]
    assert ignored == []
    assert duplicates == [("beta", "alpha")]


def test_configured_alias_beats_plain_directory(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    _release(ws, "alpha")
    (ws / "beta").symlink_to(ws / "alpha")
    config = _config(ws, patchnotes={"beta": ("patchnotes.md",)})
    repos, ignored, duplicates = discover(config)
    assert [r.name for r in repos] == ["beta"]
    assert ignored == []
    assert duplicates == [("alpha", "beta")]


def test_unconfigured_alias_keeps_real_directory(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    _release(ws, "alpha")
    (ws / "beta").symlink_to(ws / "alpha")
    repos, ignored, duplicates = discover(_config(ws))
    assert [r.name for r in repos] == ["alpha"]
    assert ignored == []
    assert duplicates == [("beta", "alpha")]


def test_stats_only_alias_wins_when_configured(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / "alpha").mkdir(parents=True)
    (ws / "beta").symlink_to(ws / "alpha")
    config = _config(ws, stats_only=frozenset({"beta"}))
    repos, ignored, duplicates = discover(config)
    assert [r.name for r in repos] == ["beta"]
    assert ignored == ["alpha"]
    assert duplicates == []


def test_symlink_loses_when_both_names_configured(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / "alpha").mkdir(parents=True)
    (ws / "beta").symlink_to(ws / "alpha")
    config = _config(ws, stats_only=frozenset({"alpha", "beta"}))
    repos, ignored, duplicates = discover(config)
    assert [r.name for r in repos] == ["alpha"]
    assert ignored == []
    assert duplicates == [("beta", "alpha")]


def test_multilog_alias_without_config_is_ignored(tmp_path: Path) -> None:
    """A multi-log repo has no root patchnotes.md, so an alias with no
    config key is classified ignored like any other unowned directory; it
    never reaches the duplicate collapse and never renders a row."""
    ws = tmp_path / "ws"
    dragon = ws / "dragon"
    (dragon / "zcode").mkdir(parents=True)
    (dragon / "codex").mkdir(parents=True)
    (dragon / "zcode" / "patchnotes.md").write_text(
        "## dragon-agents 1.11.1 (2026-12-28)\n", encoding="utf-8"
    )
    (dragon / "codex" / "patchnotes.md").write_text(
        "## codex 0.3.12 (2026-12-29)\n", encoding="utf-8"
    )
    (ws / "l").symlink_to(dragon)
    config = _config(
        ws,
        patchnotes={"dragon": ("zcode/patchnotes.md", "codex/patchnotes.md")},
    )
    repos, ignored, duplicates = discover(config)
    assert [r.name for r in repos] == ["dragon"]
    assert [p.relative_to(dragon).as_posix() for p in repos[0].patchnotes_paths] == [
        "zcode/patchnotes.md",
        "codex/patchnotes.md",
    ]
    assert ignored == ["l"]
    assert duplicates == []


def test_configured_multilog_alias_collapses_to_real_directory(
    tmp_path: Path,
) -> None:
    """The issue #10 shape: an alias whose own name is configured with the
    same multi-log paths is discovered under both names; the real
    directory's name wins and the alias is collapsed with a warning."""
    ws = tmp_path / "ws"
    dragon = ws / "dragon"
    (dragon / "zcode").mkdir(parents=True)
    (dragon / "codex").mkdir(parents=True)
    (dragon / "zcode" / "patchnotes.md").write_text(
        "## dragon-agents 1.11.1 (2026-12-28)\n", encoding="utf-8"
    )
    (dragon / "codex" / "patchnotes.md").write_text(
        "## codex 0.3.12 (2026-12-29)\n", encoding="utf-8"
    )
    (ws / "l").symlink_to(dragon)
    logs = ("zcode/patchnotes.md", "codex/patchnotes.md")
    config = _config(ws, patchnotes={"dragon": logs, "l": logs})
    repos, ignored, duplicates = discover(config)
    assert [r.name for r in repos] == ["dragon"]
    assert ignored == []
    assert duplicates == [("l", "dragon")]


def test_alias_without_patchnotes_is_ignored(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / "alpha").mkdir(parents=True)
    (ws / "beta").symlink_to(ws / "alpha")
    repos, ignored, duplicates = discover(_config(ws))
    assert repos == []
    assert ignored == ["alpha", "beta"]
    assert duplicates == []


def test_distinct_directories_are_untouched(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    _release(ws, "alpha")
    _release(ws, "beta")
    repos, ignored, duplicates = discover(_config(ws))
    assert [r.name for r in repos] == ["alpha", "beta"]
    assert ignored == []
    assert duplicates == []


def test_collapse_keeps_name_order_with_interleaved_names(tmp_path: Path) -> None:
    """A late configured alias displacing an earlier entry must not leave
    the returned repos out of name order (the Undated-records section
    iterates them raw)."""
    ws = tmp_path / "ws"
    _release(ws, "a")
    _release(ws, "m")
    (ws / "z").symlink_to(ws / "a")
    config = _config(ws, stats_only=frozenset({"z"}))
    repos, ignored, duplicates = discover(config)
    assert [r.name for r in repos] == ["m", "z"]
    assert ignored == []
    assert duplicates == [("a", "z")]


def test_chained_aliases_pair_against_the_survivor(tmp_path: Path) -> None:
    """With several aliases on one path, every (dropped, kept) pair names
    the entry that actually renders, not an intermediate winner."""
    ws = tmp_path / "ws"
    _release(ws, "a")
    (ws / "b").symlink_to(ws / "a")
    (ws / "c").symlink_to(ws / "a")
    config = _config(ws, patchnotes={"c": ("patchnotes.md",)})
    repos, ignored, duplicates = discover(config)
    assert [r.name for r in repos] == ["c"]
    assert ignored == []
    assert sorted(duplicates) == [("a", "c"), ("b", "c")]


def test_alias_of_excluded_repo_is_excluded(tmp_path: Path) -> None:
    """A differently named symlink aimed at an excluded directory must not
    render the excluded repo's row under the alias name (#11)."""
    ws = tmp_path / "ws"
    _release(ws, "calibre")
    (ws / "cal").symlink_to(ws / "calibre")
    config = _config(ws, exclude=frozenset({"calibre"}))
    repos, ignored, duplicates = discover(config)
    assert repos == []
    assert ignored == []
    assert duplicates == []


def test_link_into_excluded_subdirectory_is_excluded(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    sub = ws / "calibre" / "sub"
    sub.mkdir(parents=True)
    (sub / "patchnotes.md").write_text("## v1.0.0 (2026-01-01)\n", encoding="utf-8")
    (ws / "logs").symlink_to(sub)
    config = _config(ws, exclude=frozenset({"calibre"}))
    repos, ignored, duplicates = discover(config)
    assert repos == []
    assert ignored == []
    assert duplicates == []


def test_missing_excluded_name_leaves_discovery_untouched(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    _release(ws, "alpha")
    config = _config(ws, exclude=frozenset({"ghost"}))
    repos, ignored, duplicates = discover(config)
    assert [r.name for r in repos] == ["alpha"]
    assert ignored == []
    assert duplicates == []


def test_excluding_the_alias_name_keeps_the_real_repo(tmp_path: Path) -> None:
    """Exclusion propagates through real directories only: naming a
    symlink in exclude drops that name alone, never the repo it points
    to."""
    ws = tmp_path / "ws"
    _release(ws, "calibre")
    (ws / "cal").symlink_to(ws / "calibre")
    config = _config(ws, exclude=frozenset({"cal"}))
    repos, ignored, duplicates = discover(config)
    assert [r.name for r in repos] == ["calibre"]
    assert ignored == []
    assert duplicates == []


def test_exclude_outside_workspace_propagates_nothing(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    _release(ws, "alpha")
    (ws / "all").symlink_to(tmp_path)
    config = _config(ws, exclude=frozenset({"all"}))
    repos, ignored, duplicates = discover(config)
    assert [r.name for r in repos] == ["alpha"]
    assert ignored == []
    assert duplicates == []


def test_exclude_of_workspace_root_propagates_nothing(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    _release(ws, "alpha")
    (ws / "self").symlink_to(ws)
    config = _config(ws, exclude=frozenset({"self"}))
    repos, ignored, duplicates = discover(config)
    assert [r.name for r in repos] == ["alpha"]
    assert ignored == []
    assert duplicates == []
