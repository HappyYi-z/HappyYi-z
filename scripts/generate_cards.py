#!/usr/bin/env python3
"""
Generate Apple-minimalist SVG cards (Light & Dark themes) for HappyYi-z's GitHub Profile.

Outputs:
  - assets/hero-light.svg
  - assets/hero-dark.svg
  - assets/bento-light.svg
  - assets/bento-dark.svg

Uses only the Python standard library so GitHub Actions requires zero pip installs.
"""

from __future__ import annotations

import concurrent.futures
import datetime as dt
import html
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Profile Configuration (Edit here to customize content)
# ---------------------------------------------------------------------------
CONFIG: dict[str, Any] = {
    "username": os.getenv("GITHUB_USERNAME", "HappyYi-z"),
    "display_name": "Yi Zhang",
    "handle": "@HappyYi-z",
    "eyebrow": "SUN YAT-SEN UNIVERSITY · GUANGZHOU",
    "website_label": "zhangyi.online",
    "website_url": "https://zhangyi.online",
    "tagline": "AI Agents · Multimodal Reasoning · Full-Stack Systems",
    "education": "B.S. Undergraduate (2025 – 2029) · Building practical agentic systems & clean web interfaces",
    "skills": [
        {"label": "Python", "color": "#3572A5"},
        {"label": "TypeScript", "color": "#3178C6"},
        {"label": "Next.js", "color": "#1D1D1F", "dark_color": "#F5F5F7"},
        {"label": "React", "color": "#0EA5E9"},
        {"label": "LangGraph", "color": "#10B981"},
        {"label": "AI Agents", "color": "#0066CC", "dark_color": "#2997FF"},
    ],
}

# Language palette (Apple-harmonized muted tones)
LANG_COLORS: dict[str, str] = {
    "Python": "#3572A5",
    "TypeScript": "#3178C6",
    "JavaScript": "#EAB308",
    "HTML": "#E34C26",
    "CSS": "#6366F1",
    "Shell": "#34C759",
    "Go": "#00ADD8",
    "Rust": "#DEA584",
    "C++": "#F34B7D",
    "C": "#6E6E73",
    "Jupyter Notebook": "#F97316",
    "Vue": "#41B883",
    "MDX": "#8B5CF6",
}

THEMES: dict[str, dict[str, str]] = {
    "light": {
        "card_bg": "#F5F5F7",
        "pill_bg": "#FFFFFF",
        "pill_border": "#E5E5EA",
        "card_border": "#E5E5EA",
        "text_primary": "#1D1D1F",
        "text_secondary": "#6E6E73",
        "text_tertiary": "#86868B",
        "accent": "#0066CC",
        "accent_soft": "#E8F2FC",
        "status_dot": "#34C759",
        "track_bg": "#E5E5EA",
        "grid_line": "#E5E5EA",
        "spark_fill_top": "#0066CC",
        "spark_fill_top_opacity": "0.18",
        "spark_fill_bottom_opacity": "0.00",
    },
    "dark": {
        "card_bg": "#161617",
        "pill_bg": "#1F1F22",
        "pill_border": "#2C2C2E",
        "card_border": "#2C2C2E",
        "text_primary": "#F5F5F7",
        "text_secondary": "#A1A1A6",
        "text_tertiary": "#86868B",
        "accent": "#2997FF",
        "accent_soft": "#102840",
        "status_dot": "#30D158",
        "track_bg": "#2C2C2E",
        "grid_line": "#2C2C2E",
        "spark_fill_top": "#2997FF",
        "spark_fill_top_opacity": "0.24",
        "spark_fill_bottom_opacity": "0.00",
    },
}

FONT_SANS = '-apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
FONT_MONO = '"SF Mono", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace'


# ---------------------------------------------------------------------------
# GitHub API Fetching
# ---------------------------------------------------------------------------
def _github_request(url: str, token: str | None = None, payload: dict[str, Any] | None = None) -> Any:
    headers = {
        "User-Agent": "HappyYi-z-Profile-Generator",
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=8) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_github_stats(username: str, token: str | None) -> dict[str, Any]:
    """Fetch public repos, language byte breakdown, and recent activity."""
    repos: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []

    def _get_repos() -> list[dict[str, Any]]:
        # Repo data is the backbone of the cards: fail the run instead of publishing
        # placeholder numbers when GitHub is unreachable or the token is rejected.
        try:
            return _github_request(
                f"https://api.github.com/users/{username}/repos?per_page=100&type=owner&sort=updated",
                token=token,
            )
        except Exception as exc:
            raise RuntimeError(f"Failed to fetch repos for {username}: {exc}") from exc

    def _get_events() -> list[dict[str, Any]]:
        try:
            return _github_request(
                f"https://api.github.com/users/{username}/events/public?per_page=100",
                token=token,
            )
        except Exception as exc:
            print(f"[warn] Failed to fetch public events: {exc}", flush=True)
            return []

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f_repos = pool.submit(_get_repos)
        f_events = pool.submit(_get_events)
        repos = f_repos.result()
        events = f_events.result()

    own_repos = [r for r in repos if not r.get("fork")]
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in own_repos)

    # Aggregate language bytes across owned non-fork repos concurrently
    lang_bytes: dict[str, int] = {}
    lang_repo_counts: dict[str, int] = {}
    for repo in own_repos:
        primary_lang = repo.get("language")
        if primary_lang:
            lang_repo_counts[primary_lang] = lang_repo_counts.get(primary_lang, 0) + 1

    def _fetch_repo_langs(repo: dict[str, Any]) -> dict[str, int]:
        lang_url = repo.get("languages_url")
        if lang_url:
            try:
                return _github_request(lang_url, token=token)
            except Exception:
                pass
        primary_lang = repo.get("language")
        if primary_lang:
            return {primary_lang: max(int(repo.get("size", 1)), 1) * 1024}
        return {}

    if own_repos:
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            for per_repo_langs in pool.map(_fetch_repo_langs, own_repos):
                for lang, size in per_repo_langs.items():
                    lang_bytes[lang] = lang_bytes.get(lang, 0) + int(size)

    total_bytes = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)
    top_langs = sorted_langs[:5]
    if len(sorted_langs) > 5:
        other_sum = sum(v for _, v in sorted_langs[5:])
        if round(other_sum * 100.0 / total_bytes, 1) >= 0.1:
            top_langs.append(("Other", other_sum))

    languages = [
        {
            "name": name,
            "bytes": size,
            "pct": round(size * 100.0 / total_bytes, 1),
            "repos": lang_repo_counts.get(name, 0),
            "color": LANG_COLORS.get(name, "#86868B"),
        }
        for name, size in top_langs
    ]

    # Contribution calendar (GraphQL if token available; else derive recent activity from public events/repos)
    weekly_series: list[int] = []
    total_contributions: int | None = None
    active_days: int | None = None

    if token:
        query = """
        query($login: String!) {
          user(login: $login) {
            contributionsCollection {
              contributionCalendar {
                totalContributions
                weeks {
                  contributionDays {
                    contributionCount
                  }
                }
              }
            }
          }
        }
        """
        try:
            gql = _github_request(
                "https://api.github.com/graphql",
                token=token,
                payload={"query": query, "variables": {"login": username}},
            )
            cal = gql["data"]["user"]["contributionsCollection"]["contributionCalendar"]
            total_contributions = int(cal["totalContributions"])
            weeks = cal["weeks"][-16:]
            all_days = [d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]]
            active_days = sum(1 for c in all_days if c > 0)
            weekly_series = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
        except Exception as exc:
            print(f"[warn] GraphQL contribution fetch failed: {exc}")

    if not weekly_series and events:
        # Fallback: inspect recent public events to build a real 16-week cadence
        # (same length as the GraphQL series, so the sparkline has a consistent scale).
        now = dt.datetime.now(dt.timezone.utc)
        buckets = [0] * 16
        event_days: set[str] = set()
        for ev in events:
            created = ev.get("created_at")
            if not created:
                continue
            try:
                ts = dt.datetime.strptime(created, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
            except ValueError:
                continue
            delta_days = (now - ts).days
            if 0 <= delta_days < 112:
                week_idx = 15 - (delta_days // 7)
                weight = 1
                if ev.get("type") == "PushEvent":
                    weight = max(1, len(ev.get("payload", {}).get("commits", [])))
                buckets[week_idx] += weight
                event_days.add(ts.strftime("%Y-%m-%d"))
        if any(buckets):
            weekly_series = buckets
            total_contributions = sum(buckets)
            active_days = len(event_days)
    # When neither source yields real activity, weekly_series stays empty;
    # main() refuses to overwrite good cards with an unavailable state.

    return {
        "repo_count": len(own_repos),
        "total_stars": total_stars,
        "languages": languages,
        "weekly_series": weekly_series,
        "total_contributions": total_contributions or 0,
        "active_days": active_days or 0,
        "updated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
    }


# ---------------------------------------------------------------------------
# SVG Renderers
# ---------------------------------------------------------------------------
def _esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def _approx_text_width(text: str, char_px: float = 6.6) -> float:
    narrow = sum(1 for c in text if c in "ijlItf1.,:;| ")
    wide = sum(1 for c in text if c in "MWmw@#")
    normal = len(text) - narrow - wide
    return normal * char_px + narrow * (char_px * 0.52) + wide * (char_px * 1.25)


def render_hero_svg(theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 860, 212

    # Build Apple-style tech stack pills
    pills_svg: list[str] = []
    cursor_x = 32.0
    pill_y = 152
    pill_h = 30
    for skill in CONFIG["skills"]:
        label = skill["label"]
        dot_color = skill.get("dark_color", skill["color"]) if theme_name == "dark" else skill["color"]
        text_w = _approx_text_width(label, 6.8)
        pill_w = round(26 + text_w + 15)
        pills_svg.append(
            f'''
            <g transform="translate({cursor_x:.0f}, {pill_y})">
              <rect width="{pill_w}" height="{pill_h}" rx="15" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
              <circle cx="15" cy="15" r="4" fill="{dot_color}"/>
              <text x="26" y="19.5" font-family='{FONT_SANS}' font-size="12.5" font-weight="500" fill="{t['text_primary']}">{_esc(label)}</text>
            </g>'''
        )
        cursor_x += pill_w + 10

    site_label = CONFIG["website_label"]
    site_pill_w = round(_approx_text_width(f"{site_label} ↗", 6.6) + 28)
    site_pill_x = w - 32 - site_pill_w

    # Place the handle right after the display name instead of a hardcoded x.
    handle_x = round(32 + _approx_text_width(CONFIG["display_name"], 17.5) + 14)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{_esc(CONFIG['display_name'])} — GitHub Profile">
  <defs>
    <clipPath id="hero-clip">
      <rect width="{w}" height="{h}" rx="20"/>
    </clipPath>
  </defs>

  <g clip-path="url(#hero-clip)">
    <!-- Apple Bento Surface -->
    <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" fill="{t['card_bg']}" stroke="{t['card_border']}" stroke-width="1"/>

    <!-- Eyebrow Row -->
    <circle cx="38" cy="34" r="3.5" fill="{t['status_dot']}"/>
    <text x="50" y="38" font-family='{FONT_SANS}' font-size="11" font-weight="600" letter-spacing="1.1" fill="{t['text_tertiary']}">{_esc(CONFIG['eyebrow'])}</text>

    <!-- Top-right Website Pill -->
    <g transform="translate({site_pill_x}, 20)">
      <rect width="{site_pill_w}" height="28" rx="14" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
      <text x="{site_pill_w / 2:.1f}" y="18.2" text-anchor="middle" font-family='{FONT_SANS}' font-size="12" font-weight="500" fill="{t['accent']}">{_esc(site_label)} ↗</text>
    </g>

    <!-- Primary Display Title -->
    <text x="32" y="84" font-family='{FONT_SANS}' font-size="32" font-weight="700" letter-spacing="-0.8" fill="{t['text_primary']}">{_esc(CONFIG['display_name'])}</text>
    <text x="{handle_x}" y="83" font-family='{FONT_MONO}' font-size="14" font-weight="400" fill="{t['text_tertiary']}">{_esc(CONFIG['handle'])}</text>

    <!-- Subtitle & Education -->
    <text x="32" y="112" font-family='{FONT_SANS}' font-size="15.5" font-weight="500" letter-spacing="-0.2" fill="{t['text_primary']}">{_esc(CONFIG['tagline'])}</text>
    <text x="32" y="135" font-family='{FONT_SANS}' font-size="13" font-weight="400" fill="{t['text_secondary']}">{_esc(CONFIG['education'])}</text>

    <!-- Tech Stack Pills -->
    {''.join(pills_svg)}
  </g>
</svg>
'''


def _smooth_sparkline_paths(values: list[int], x0: float, y0: float, width: float, height: float) -> tuple[str, str, list[tuple[float, float]]]:
    n = len(values)
    if n < 2:
        values = [0, 0]
        n = 2
    vmax = max(max(values), 1)
    step = width / (n - 1)
    pts: list[tuple[float, float]] = []
    for i, val in enumerate(values):
        px = x0 + i * step
        py = y0 + height - (val / vmax) * (height - 8) - 4
        pts.append((px, py))

    # Catmull-Rom-like cubic smoothing
    line_parts = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for i in range(n - 1):
        p0 = pts[max(i - 1, 0)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(i + 2, n - 1)]
        cp1x = p1[0] + (p2[0] - p0[0]) / 6.0
        cp1y = max(y0, min(y0 + height, p1[1] + (p2[1] - p0[1]) / 6.0))
        cp2x = p2[0] - (p3[0] - p1[0]) / 6.0
        cp2y = max(y0, min(y0 + height, p2[1] - (p3[1] - p1[1]) / 6.0))
        line_parts.append(f"C {cp1x:.1f} {cp1y:.1f}, {cp2x:.1f} {cp2y:.1f}, {p2[0]:.1f} {p2[1]:.1f}")

    line_d = " ".join(line_parts)
    area_d = f"{line_d} L {pts[-1][0]:.1f} {y0 + height:.1f} L {pts[0][0]:.1f} {y0 + height:.1f} Z"
    return line_d, area_d, pts


def render_bento_svg(theme_name: str, stats: dict[str, Any]) -> str:
    t = THEMES[theme_name]
    w, h = 860, 214
    gap = 16
    card_w = (w - gap) // 2  # 422

    # --- Left Card: Code Distribution (Apple Storage Bar style) ---
    bar_x, bar_y, bar_w, bar_h = 24, 62, card_w - 48, 10
    langs = stats["languages"]
    repo_val = stats["repo_count"]

    if langs:
        bar_segments: list[str] = []
        seg_x = float(bar_x)
        total_pct = sum(l["pct"] for l in langs) or 100.0
        for idx, lang in enumerate(langs):
            seg_w = (lang["pct"] / total_pct) * bar_w
            if idx == len(langs) - 1:
                seg_w = max(0.0, bar_x + bar_w - seg_x)
            if seg_w > 0.5:
                bar_segments.append(
                    f'<rect x="{seg_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{lang["color"]}"/>'
                )
            seg_x += seg_w

        legend_items: list[str] = []
        for idx, lang in enumerate(langs[:6]):
            col = idx % 2
            row = idx // 2
            lx = 24 + col * 192
            ly = 98 + row * 28
            legend_items.append(
                f'''
            <g transform="translate({lx}, {ly})">
              <circle cx="5" cy="-4" r="4" fill="{lang['color']}"/>
              <text x="16" y="0" font-family='{FONT_SANS}' font-size="12.5" font-weight="500" fill="{t['text_primary']}">{_esc(lang['name'])}</text>
              <text x="176" y="0" text-anchor="end" font-family='{FONT_MONO}' font-size="11.5" fill="{t['text_secondary']}">{lang['pct']:.1f}%</text>
            </g>'''
            )

        distribution_body = f'''
    <!-- Apple Storage-Style Bar -->
    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" fill="{t['track_bg']}"/>
    <g clip-path="url(#storage-bar-clip)">
      {''.join(bar_segments)}
    </g>

    <!-- 2-Column Legend -->
    {''.join(legend_items)}'''
    else:
        distribution_body = f'''
    <text x="{card_w / 2:.0f}" y="126" text-anchor="middle" font-family='{FONT_SANS}' font-size="12.5" fill="{t['text_secondary']}">Language data unavailable</text>'''

    # --- Right Card: Engineering Telemetry + Activity Sparkline ---
    rx = card_w + gap
    series = stats["weekly_series"]
    chart_x, chart_y, chart_w, chart_h = 24, 108, card_w - 48, 70

    if series:
        line_d, area_d, pts = _smooth_sparkline_paths(series, chart_x, chart_y, chart_w, chart_h)
        last_x, last_y = pts[-1]
        contrib_val = stats["total_contributions"]
        active_val = stats["active_days"]
        activity_body = f'''
    <!-- KPI Row -->
    <g transform="translate(24, 52)">
      <text x="0" y="22" font-family='{FONT_SANS}' font-size="22" font-weight="700" letter-spacing="-0.6" fill="{t['text_primary']}">{contrib_val}</text>
      <text x="0" y="38" font-family='{FONT_SANS}' font-size="11" fill="{t['text_tertiary']}">Contributions</text>

      <text x="132" y="22" font-family='{FONT_SANS}' font-size="22" font-weight="700" letter-spacing="-0.6" fill="{t['text_primary']}">{active_val}</text>
      <text x="132" y="38" font-family='{FONT_SANS}' font-size="11" fill="{t['text_tertiary']}">Active Days</text>

      <text x="260" y="22" font-family='{FONT_SANS}' font-size="22" font-weight="700" letter-spacing="-0.6" fill="{t['text_primary']}">{repo_val}</text>
      <text x="260" y="38" font-family='{FONT_SANS}' font-size="11" fill="{t['text_tertiary']}">Public Repos</text>
    </g>

    <!-- Subtle Baseline Grid -->
    <line x1="{chart_x}" y1="{chart_y + chart_h}" x2="{chart_x + chart_w}" y2="{chart_y + chart_h}" stroke="{t['grid_line']}" stroke-width="1"/>

    <!-- Smooth Sparkline -->
    <path d="{area_d}" fill="url(#spark-grad-{theme_name})"/>
    <path d="{line_d}" fill="none" stroke="{t['accent']}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="4" fill="{t['accent']}"/>
    <circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="7.5" fill="{t['accent']}" opacity="0.22"/>'''
    else:
        activity_body = f'''
    <!-- Subtle Baseline Grid -->
    <line x1="{chart_x}" y1="{chart_y + chart_h}" x2="{chart_x + chart_w}" y2="{chart_y + chart_h}" stroke="{t['grid_line']}" stroke-width="1"/>

    <text x="{card_w / 2:.0f}" y="150" text-anchor="middle" font-family='{FONT_SANS}' font-size="12.5" fill="{t['text_secondary']}">Activity data unavailable</text>'''

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub Activity &amp; Language Overview">
  <defs>
    <clipPath id="storage-bar-clip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5"/>
    </clipPath>
    <linearGradient id="spark-grad-{theme_name}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t['spark_fill_top']}" stop-opacity="{t['spark_fill_top_opacity']}"/>
      <stop offset="100%" stop-color="{t['spark_fill_top']}" stop-opacity="{t['spark_fill_bottom_opacity']}"/>
    </linearGradient>
  </defs>

  <!-- LEFT CARD: Code Distribution -->
  <g>
    <rect x="0.5" y="0.5" width="{card_w - 1}" height="{h - 1}" rx="20" fill="{t['card_bg']}" stroke="{t['card_border']}" stroke-width="1"/>
    <text x="24" y="34" font-family='{FONT_SANS}' font-size="14" font-weight="600" letter-spacing="-0.2" fill="{t['text_primary']}">Code Distribution</text>
    <text x="{card_w - 24}" y="34" text-anchor="end" font-family='{FONT_MONO}' font-size="11.5" fill="{t['text_tertiary']}">{repo_val} public repos</text>
    <text x="24" y="51" font-family='{FONT_SANS}' font-size="11.5" fill="{t['text_tertiary']}">Weighted by codebase size across owned repositories</text>
    {distribution_body}

    <!-- Footer Metadata -->
    <line x1="24" y1="178" x2="{card_w - 24}" y2="178" stroke="{t['grid_line']}" stroke-width="1"/>
    <text x="24" y="197" font-family='{FONT_MONO}' font-size="10.5" fill="{t['text_tertiary']}">Source: GitHub REST API</text>
    <text x="{card_w - 24}" y="197" text-anchor="end" font-family='{FONT_MONO}' font-size="10.5" fill="{t['text_tertiary']}">Synced {stats['updated_at']}</text>
  </g>

  <!-- RIGHT CARD: Engineering Activity -->
  <g transform="translate({rx}, 0)">
    <rect x="0.5" y="0.5" width="{card_w - 1}" height="{h - 1}" rx="20" fill="{t['card_bg']}" stroke="{t['card_border']}" stroke-width="1"/>
    <text x="24" y="34" font-family='{FONT_SANS}' font-size="14" font-weight="600" letter-spacing="-0.2" fill="{t['text_primary']}">Engineering Activity</text>
    <text x="{card_w - 24}" y="34" text-anchor="end" font-family='{FONT_MONO}' font-size="11.5" fill="{t['accent']}">Recent Cadence</text>
    {activity_body}

    <!-- Footer Metadata -->
    <text x="24" y="197" font-family='{FONT_MONO}' font-size="10.5" fill="{t['text_tertiary']}">Weekly commit &amp; push cadence</text>
    <text x="{card_w - 24}" y="197" text-anchor="end" font-family='{FONT_MONO}' font-size="10.5" fill="{t['text_tertiary']}">UTC · Auto-updated</text>
  </g>
</svg>
'''


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    assets_dir = root / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    token = os.getenv("GITHUB_TOKEN") or None
    stats = fetch_github_stats(CONFIG["username"], token)

    # Never overwrite published cards with missing/placeholder data: exit non-zero so
    # the workflow fails visibly and the last good SVGs stay in the repository.
    missing = [
        label
        for label, key in (("languages", "languages"), ("activity", "weekly_series"))
        if not stats[key]
    ]
    if missing:
        raise SystemExit(f"[error] Incomplete GitHub stats ({', '.join(missing)}); keeping existing SVGs.")

    for theme in ("light", "dark"):
        (assets_dir / f"hero-{theme}.svg").write_text(render_hero_svg(theme), encoding="utf-8")
        (assets_dir / f"bento-{theme}.svg").write_text(render_bento_svg(theme, stats), encoding="utf-8")

    print(f"[ok] Generated 4 SVGs in {assets_dir} (repos={stats['repo_count']}, contributions={stats['total_contributions']})")


if __name__ == "__main__":
    main()
