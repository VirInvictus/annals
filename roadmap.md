# Roadmap

- [x] Phase 0: project skeleton (scaffold, config surface, package layout)
- [x] Phase 1: patchnotes parser (heading shapes, date resolution, dedupe)
- [x] Phase 2: git statistics (commits, first/last, monthly histogram, tags)
- [x] Phase 3: renderer and CLI (dashboard, timeline, coverage, `--check`)
- [x] Phase 4: test suite green, ruff clean, first full workspace run
- [x] Phase 5: site publication (Jekyll page copy, Liquid-safe wrapper,
  `scripts/publish-site`, the daily automation's `--check` gate)
- [x] Phase 6: the language distribution (tokei measurement, fork exclusion,
  stacked shade bar + ranked table)
- [x] Phase 7: the parser repair and the public-page grounding (heading
  levels 1-2, the full headline harvest with the bullet fallback, the
  descriptions and links columns, display attribution, the languages
  method note, meoweconomy excluded)
- [x] Phase 8: the front-page ledger line (`[ledger]` target, the
  generator-owned include the README renders, publish-site staging
  both generator-owned site artifacts)
- [x] Phase 9: the audited record and the feed (the headline cap for
  oversized plain paragraphs and runs, tag reconciliation in the coverage
  appendix, the Atom feed artifact, the ledger's newest-entry line,
  thousands separators in the dashboard)
- [x] Phase 10: going public (config externalization with no personal
  defaults left in the code, `annals init`, the strict config resolution
  order with the XDG step, README/spec rewritten for new users, the
  author's `annals.toml` and `scripts/publish-site` gitignored as
  local-only files, house-hardened CI, the public repo)
- [x] Phase 11: the adoption section (the `[adoption]` config with the
  render-time mirrors toggle, `scripts/fetch-adoption` as the toolchain's
  one networked piece, the committed `adoption.json` cache with pypistats
  daily histories and crates.io cumulative snapshots, degrade-to-note like
  tokei)
- [x] Phase 12: multi-log repositories and publish-commit exclusion
  (`[patchnotes]` per-repo release-log paths, hyphenated component-version
  headings, `[stats] exclude_messages` subject filtering)
