from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from html import escape

from .parse import Entry

DAYS = 14
VISIBLE_REPOS = 5
MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)

_STYLE = """
.annals-impressions { position:relative; border-block:1px solid var(--surface1,#393836); margin:2rem 0; padding:1.15rem 0; }
.annals-impressions::before { content:""; position:absolute; width:26px; height:1px; top:-1px; background:var(--peach,#b6927b); }
.annals-impressions h2 { font-size:1.58rem; text-transform:none; letter-spacing:0; margin:0; border:0; padding:0; }
.annals-impressions h2::before { content:none; }
.annals-impressions .ai-meta { margin:.35rem 0 1rem; color:var(--peach,#b6927b); font:.69rem/1.75 var(--mono,monospace); letter-spacing:.16em; text-transform:uppercase; }
.annals-impressions .ai-note { margin:0 0 .65rem; font-size:.91rem; color:var(--subtext1,#a6a69c); }
.annals-impressions .ai-grid { margin:.65rem 0 .6rem; font:.76rem/1.15 var(--mono,monospace); }
.annals-impressions .ai-row { display:grid; grid-template-columns:132px repeat(14,minmax(0,1fr)); gap:3px; margin:4px 0; align-items:center; }
.annals-impressions .ai-name { overflow-wrap:anywhere; font-size:.7rem; }
.annals-impressions .ai-date { display:grid; place-content:center; min-height:2rem; color:var(--subtext1,#a6a69c); cursor:pointer; border-bottom:1px solid transparent; text-align:center; }
.annals-impressions .ai-cell { display:grid; place-content:center; height:23px; border:1px solid #2b2928; border-radius:2px; }
.annals-impressions .ai-level-0 { color:#73706b; background:#1d1b1b; }
.annals-impressions .ai-level-1 { color:#d4cfb8; background:#3a302a; }
.annals-impressions .ai-level-2 { color:#f0dbc0; background:#5c4439; }
.annals-impressions .ai-level-3 { color:#ffead4; background:#775647; }
.annals-impressions .ai-level-4 { color:#1b1614; background:#ba9276; border-color:#ba9276; }
.annals-impressions input { position:absolute; opacity:0; width:1px; height:1px; }
.annals-impressions .ai-entries { display:none; border-top:1px solid var(--surface1,#393836); padding-top:1rem; margin-top:1.2rem; }
.annals-impressions .ai-entries h3 { font-size:1.1rem; text-transform:none; letter-spacing:0; margin:0; }
.annals-impressions .ai-entries ul { list-style:none; padding:0; margin:.5rem 0 0; }
.annals-impressions .ai-entries li { display:grid; grid-template-columns:11rem minmax(0,1fr); gap:1rem; margin:0; border-top:1px solid #2b2928; padding:.4rem 0; font-size:.91rem; overflow-wrap:anywhere; }
.annals-impressions .ai-entries li::before { content:none; }
.annals-impressions .ai-entries li strong { color:var(--paper,#d4cfb8); font:.72rem/1.7 var(--mono,monospace); }
.annals-impressions .ai-entries li span { color:var(--subtext1,#a6a69c); }
@media(max-width:540px) {
  .annals-impressions h2 { font-size:1.35rem; }
  .annals-impressions .ai-grid { font-size:.61rem; }
  .annals-impressions .ai-row { grid-template-columns:min(88px,24%) repeat(14,minmax(0,1fr)); gap:2px; margin:3px 0; }
  .annals-impressions .ai-name { font-size:.60rem; }
  .annals-impressions .ai-cell { height:19px; }
  .annals-impressions .ai-date { min-height:1.7rem; }
  .annals-impressions .ai-entries li { grid-template-columns:1fr; gap:0; }
}
""".strip()


def _safe(text: str) -> str:
    # Keep arbitrary release text safe in HTML and in the Jekyll raw block.
    return escape(text).replace("{", "&#123;").replace("}", "&#125;")


def _short(day: date) -> str:
    return f"{MONTHS[day.month - 1]} {day.day}"


def render_impressions(entries: list[Entry], latest: str) -> str:
    """A deterministic 14-day site-only view of already anchored entries."""
    if not entries or not latest:
        return ""
    end = date.fromisoformat(latest)
    days = [end - timedelta(days=n) for n in reversed(range(DAYS))]
    keys = {day.isoformat() for day in days}
    recent = [e for e in entries if e.resolved in keys]
    if not recent:
        return ""
    by_day: dict[str, list[Entry]] = defaultdict(list)
    counts: Counter[tuple[str, str]] = Counter()
    totals: Counter[str] = Counter()
    for e in recent:
        assert e.resolved is not None
        by_day[e.resolved].append(e)
        counts[e.repo, e.resolved] += 1
        totals[e.repo] += 1
    shown = sorted(totals, key=lambda name: (-totals[name], name.casefold(), name))[
        :VISIBLE_REPOS
    ]
    rows = [(name, [counts[name, day.isoformat()] for day in days]) for name in shown]
    if len(totals) > len(shown):
        rest = [
            len(by_day[day.isoformat()])
            - sum(counts[name, day.isoformat()] for name in shown)
            for day in days
        ]
        rows.append(("Other repos", rest))
    active = max(i for i, day in enumerate(days) if by_day[day.isoformat()])
    controls = []
    dates = []
    details = []
    css = []
    for i, day in enumerate(days):
        key = day.isoformat()
        items = by_day[key]
        summary = f"{_short(day)}: {len(items)} " + (
            "record" if len(items) == 1 else "records"
        )
        control = f"imp-day-{i}"
        checked = " checked" if i == active else ""
        controls.append(
            f'<input type="radio" name="annals-impression-day" id="{control}" aria-label="{summary}"{checked}>'
        )
        dates.append(
            f'<div role="columnheader"><label class="ai-date" for="{control}" title="{summary}">{day.day}</label></div>'
        )
        lines = []
        for e in items:
            label = " ".join(
                str(part)
                for part in (e.repo, e.component, e.label or e.version)
                if part
            )
            lines.append(
                f"<li><strong>{_safe(label)}</strong><span>{_safe(e.headline)}</span></li>"
            )
        content = (
            f"<ul>{''.join(lines)}</ul>"
            if lines
            else '<p class="ai-note">No dated entries.</p>'
        )
        details.append(
            f'<section class="ai-entries ai-day-{i}"><h3>{_short(day)} · {len(items)} {"record" if len(items) == 1 else "records"}</h3>{content}</section>'
        )
        css.extend(
            [
                f"#{control}:checked ~ .ai-day-{i} {{ display:block; }}",
                f'#{control}:checked ~ .ai-grid label[for="{control}"] {{ color:var(--paper,#d4cfb8); border-color:var(--peach,#b6927b); background:#2b2521; }}',
                f'#{control}:focus-visible ~ .ai-grid label[for="{control}"] {{ outline:2px solid var(--paper,#d4cfb8); outline-offset:1px; }}',
            ]
        )

    body = []
    for name, values in rows:
        cells = "".join(
            f'<div role="cell" class="ai-cell ai-level-{min(count, 4)}" aria-label="{_short(day)}: {count}" title="{_short(day)}: {count}">{count or "·"}</div>'
            for day, count in zip(days, values, strict=True)
        )
        body.append(
            f'<div class="ai-row" role="row"><div class="ai-name" role="rowheader">{_safe(name)}</div>{cells}</div>'
        )

    start = days[0]
    start_label = (
        f"{_short(start)}, {start.year}" if start.year != end.year else _short(start)
    )
    date_span = f"{start_label}–{_short(end)}, {end.year}"
    hint = (
        "Five most active repos, plus the rest."
        if len(totals) > len(shown)
        else "Active repos are listed below."
    )
    return (
        "<style>\n" + _STYLE + "\n" + "\n".join(css) + "\n</style>\n\n"
        '<section class="annals-impressions" aria-labelledby="annals-impressions-title">'
        '<h2 id="annals-impressions-title">Release impressions</h2>'
        f'<p class="ai-meta">{date_span} · {len(recent)} dated {"record" if len(recent) == 1 else "records"}'
        f" · {len(totals)} {'repo' if len(totals) == 1 else 'repos'}</p>"
        f'<p class="ai-note">{hint} Each cell counts that day’s entries; select a date to read what landed.</p>'
        + "".join(controls)
        + '<div class="ai-grid" role="table" aria-label="Dated releases by repository and day">'
        + '<div class="ai-row" role="row"><div role="columnheader">Repo</div>'
        + "".join(dates)
        + "</div>"
        + "".join(body)
        + "</div>"
        + "".join(details)
        + "</section>\n\n"
    )
