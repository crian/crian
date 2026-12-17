#!/usr/bin/env python3
"""Render profile.svg (terminal-style profile, Tokyo Night) as pure vector SVG.

Data comes from GitHub GraphQL (gh CLI, GH_TOKEN). Use --demo for sample data.
Configuration: .github/profile/config.json (recent repos are picked automatically).
"""
import base64, json, os, re, subprocess, sys, tempfile, textwrap, urllib.request
from collections import Counter
from datetime import datetime, timezone
from html import escape

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CFG = json.load(open(os.path.join(ROOT, ".github/profile/config.json"), encoding="utf-8"))
OWNER = os.environ.get("OWNER", CFG["username"])
OUT = os.path.join(ROOT, "profile.svg")

C = dict(bg="#1a1b26", card="#16161e", line="#292e42", line2="#3b4261",
         text="#c0caf5", sub="#a9b1d6", muted="#565f89", blue="#7aa2f7",
         cyan="#7dcfff", purple="#bb9af7", green="#9ece6a", orange="#ff9e64",
         yellow="#e0af68", red="#f7768e")
MIX = [C["blue"], C["purple"], C["cyan"], C["green"], C["orange"]]
MONO = 'ui-monospace, SFMono-Regular, Menlo, Consolas, "DejaVu Sans Mono", monospace'


def gh_graphql(query, **vars_):
    args = ["gh", "api", "graphql", "-f", f"query={query}"]
    for k, v in vars_.items():
        args += ["-F", f"{k}={v}"]
    return json.loads(subprocess.check_output(args, text=True))["data"]


def fetch():
    q = f"""
    query($login: String!) {{
      user(login: $login) {{
        followers {{ totalCount }}
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {{
          totalCount
          nodes {{ stargazerCount }}
        }}
        recent: repositories(first: 15, ownerAffiliations: OWNER, isFork: false,
                             privacy: PUBLIC, orderBy: {{field: PUSHED_AT, direction: DESC}}) {{
          nodes {{ name description stargazerCount pushedAt primaryLanguage {{ name }} }}
        }}
        contributionsCollection {{
          contributionCalendar {{ totalContributions }}
          commitContributionsByRepository(maxRepositories: 100) {{
            repository {{ primaryLanguage {{ name }} }}
            contributions {{ totalCount }}
          }}
        }}
        avatarUrl(size: 160)
      }}
    }}"""
    d = gh_graphql(q, login=OWNER)
    u = d["user"]
    mix = Counter()
    for e in u["contributionsCollection"]["commitContributionsByRepository"]:
        lang = (e["repository"]["primaryLanguage"] or {}).get("name")
        if lang:
            mix[lang] += e["contributions"]["totalCount"]
    skip = set(CFG.get("exclude", [])) | {OWNER}
    recent = []
    for r in u["recent"]["nodes"]:
        if r["name"] in skip:
            continue
        recent.append(dict(name=r["name"],
                           desc=r.get("description") or "Open-source project.",
                           stars=r["stargazerCount"],
                           lang=(r.get("primaryLanguage") or {}).get("name", ""),
                           pushed=r["pushedAt"]))
        if len(recent) == CFG.get("recent_count", 4):
            break
    avatar = None
    try:
        raw = urllib.request.urlopen(u["avatarUrl"], timeout=20).read()
        avatar = "data:image/jpeg;base64," + base64.b64encode(raw).decode()
    except Exception as exc:  # Avatar is optional
        print("avatar skipped:", exc, file=sys.stderr)
    return dict(repos=u["repositories"]["totalCount"],
                stars=sum(n["stargazerCount"] for n in u["repositories"]["nodes"]),
                followers=u["followers"]["totalCount"],
                contribs=u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
                mix=mix.most_common(5), recent=recent, avatar=avatar)


def demo():
    now = datetime.now(timezone.utc).isoformat()
    items = [
        ("umbriel-repo", "Arch Linux repository for umbriel-git and xdg-desktop-portal-umbriel-git", "Shell", 3),
        ("noctalia-layout-workspaces", "Noctalia bar widget: workspace numbers with the active layout glyph (Hyprland and Umbriel).", "Luau", 2),
        ("noctalia-screenshot-menu", "Noctalia plugin source: a tile-based screenshot chooser panel.", "Luau", 5),
        ("noctalia-ampere", "Battery levels for wireless mice and keyboards in the Noctalia bar.", "Luau", 1),
    ]
    return dict(repos=24, stars=18, followers=12, contribs=640,
                mix=[("Shell", 40), ("Python", 25), ("Luau", 15), ("Rust", 12), ("Nix", 8)],
                recent=[dict(name=n, desc=de, stars=st, lang=l, pushed=now) for n, de, l, st in items],
                avatar=None)


def ago(iso):
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except Exception:
        return "recent"
    return dt.date().isoformat()


def fmt(n):
    return f"{n/1000:.1f}K".replace(".0K", "K") if n >= 1000 else str(n)


def percentages(values):
    total = sum(values) or 1
    exact = [100 * v / total for v in values]
    out = [int(x) for x in exact]
    order = sorted(range(len(values)), key=lambda i: exact[i] - out[i], reverse=True)
    for i in order[:100 - sum(out)]:
        out[i] += 1
    return out


def wrap(text, width, lines):
    out = textwrap.wrap(text, width=width) or [""]
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1].rstrip(" .,;") + "…"
    return out


def truncate(text, width):
    return text if len(text) <= width else text[:width - 1] + "…"


def prompt(x, y, cmd, full=False):
    if full:
        pre = (f'<tspan fill="{C["green"]}">crian@git</tspan>'
               f'<tspan fill="{C["blue"]}"> ~ </tspan><tspan fill="{C["muted"]}">$ </tspan>')
        cls, fill = "prompt", C["text"]
    else:
        pre = f'<tspan fill="{C["muted"]}">$ </tspan>'
        cls, fill = "cmd", C["sub"]
    return (f'<text x="{x}" y="{y}" class="{cls}" xml:space="preserve">{pre}'
            f'<tspan fill="{fill}">{escape(cmd)}</tspan></text>')


def focus_lines(items, width, max_lines):
    words, cur = [], []
    for text, accent in items:
        for tok in re.findall(r"\S+|\s+", text):
            if tok.isspace():
                if cur:
                    words.append(cur)
                    cur = []
            else:
                cur.append((tok, accent))
    if cur:
        words.append(cur)
    lines, ln, ln_len = [], [], 0
    for w in words:
        wl = sum(len(t) for t, _ in w)
        if ln and ln_len + wl + 1 > width:
            lines.append(ln)
            ln, ln_len = [], 0
        ln.append(w)
        ln_len += wl + 1
    if ln:
        lines.append(ln)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1].append([("…", False)])
    return lines


def render(d):
    W, PAD, RIGHT = 900, 48, 852
    parts = []

    # Header
    parts.append(prompt(PAD, 62, "cat headline", full=True))
    hl_y = 106
    for i, line in enumerate(CFG["headline"]):
        parts.append(f'<text x="{PAD}" y="{hl_y + i*44}" class="headline" fill="{C["text"]}">'
                     f'{escape(truncate(line, 32))}</text>')
    last_hl = hl_y + max(0, len(CFG["headline"]) - 1) * 44
    sub_y = last_hl + 34
    parts.append(f'<text x="{PAD}" y="{sub_y}" class="out" fill="{C["blue"]}">› {escape(CFG["subtitle"])}</text>')
    bio_lines = wrap(CFG["bio"], 92, 3)
    bio_y = sub_y + 24
    for i, line in enumerate(bio_lines):
        parts.append(f'<text x="{PAD}" y="{bio_y + i*19}" class="out" fill="{C["sub"]}">{escape(line)}</text>')
    header_bottom = bio_y + max(0, len(bio_lines) - 1) * 19

    # Avatar + name
    ax, ay, ar = 814, 100, 36
    if d["avatar"]:
        parts.append(f'<clipPath id="av"><circle cx="{ax}" cy="{ay}" r="{ar}"/></clipPath>'
                     f'<image href="{d["avatar"]}" x="{ax-ar}" y="{ay-ar}" width="{2*ar}" height="{2*ar}" clip-path="url(#av)"/>')
    else:
        parts.append(f'<circle cx="{ax}" cy="{ay}" r="{ar}" fill="{C["card"]}"/>'
                     f'<text x="{ax}" y="{ay+10}" text-anchor="middle" class="initial" fill="{C["blue"]}">'
                     f'{escape(OWNER[:1].upper())}</text>')
    parts.append(f'<circle cx="{ax}" cy="{ay}" r="{ar}" fill="none" stroke="{C["line2"]}" stroke-width="2"/>')
    parts.append(f'<text x="{ax-ar-16}" y="{ay+4}" text-anchor="end" class="label" fill="{C["muted"]}">'
                 f'{escape(CFG["role"])}</text>')

    y = max(header_bottom, ay + ar + 2) + 38

    # Focus
    parts.append(prompt(PAD, y, "cat focus.txt"))
    focus_y = y + 24
    flines = focus_lines(CFG["focus"], 92, 2)
    for li, line_words in enumerate(flines):
        spans = ""
        for wi, word in enumerate(line_words):
            for tok, acc in word:
                spans += (f'<tspan fill="{C["blue"] if acc else C["text"]}" '
                          f'font-weight="{700 if acc else 400}">{escape(tok)}</tspan>')
            if wi < len(line_words) - 1:
                spans += "<tspan> </tspan>"
        parts.append(f'<text x="{PAD}" y="{focus_y + li*20}" class="out" xml:space="preserve">{spans}</text>')
    last_focus = focus_y + max(0, len(flines) - 1) * 20
    stack_y = last_focus + 26
    stack_text = truncate(" · ".join(CFG["stack"][:6]), 88)
    parts.append(f'<text x="{PAD}" y="{stack_y}" class="out" xml:space="preserve">'
                 f'<tspan class="label" fill="{C["muted"]}">stack</tspan>'
                 f'<tspan fill="{C["sub"]}">  {escape(stack_text)}</tspan></text>')
    y = stack_y + 34

    # Stats
    parts.append(prompt(PAD, y, "stats --summary"))
    stats_rows = [("repos", d["repos"], "public", C["blue"]),
                  ("stars", d["stars"], "earned", C["yellow"]),
                  ("followers", d["followers"], "followers", C["purple"]),
                  ("contribs", d["contribs"], "12 months", C["green"])]
    row_y = y + 30
    for key, val, suffix, col in stats_rows:
        parts.append(f'<text x="{PAD}" y="{row_y}" class="small" fill="{C["muted"]}">{key}</text>'
                     f'<text x="190" y="{row_y}" text-anchor="end" class="val" fill="{col}">{fmt(val)}</text>'
                     f'<text x="202" y="{row_y}" class="tiny" fill="{C["muted"]}">{suffix}</text>')
        row_y += 26
    y = row_y - 26 + 36

    # Recently active
    rows = d["recent"][:CFG.get("recent_count", 4)]
    if rows:
        parts.append(prompt(PAD, y, "ls -lt ~/repos/"))
        parts.append(f'<text x="{RIGHT}" y="{y}" text-anchor="end" class="tiny" fill="{C["muted"]}">last {len(rows)} pushed</text>')
        row_y = y + 34
        layouts = []
        for p in rows:
            desc = (p.get("desc") or "").strip()
            dl = wrap(desc, 84, 2) if desc else []
            layouts.append((row_y, p, dl))
            if dl:
                row_y = row_y + 19 + (len(dl) - 1) * 17 + 28
            else:
                row_y = row_y + 26
        parts.append(f'<line x1="64" y1="{layouts[0][0] - 4}" x2="64" y2="{layouts[-1][0] - 4}" '
                     f'stroke="{C["line2"]}" stroke-width="2"/>')
        for ry, p, dl in layouts:
            parts.append(f'<circle cx="64" cy="{ry - 4}" r="4" fill="{C["blue"]}" stroke="{C["bg"]}" stroke-width="2"/>')
            parts.append(f'<text x="84" y="{ry}" class="tiny" fill="{C["muted"]}">{escape(ago(p["pushed"]))}</text>')
            parts.append(f'<text x="190" y="{ry}" class="repo" fill="{C["text"]}">{escape(truncate(p["name"], 36))}</text>')
            parts.append(f'<text x="{RIGHT}" y="{ry}" text-anchor="end" class="small" fill="{C["yellow"]}">★ {fmt(p["stars"])}</text>')
            if p.get("lang"):
                parts.append(f'<text x="790" y="{ry}" text-anchor="end" class="small" xml:space="preserve">'
                             f'<tspan fill="{C["cyan"]}">●</tspan>'
                             f'<tspan fill="{C["sub"]}"> {escape(truncate(p["lang"], 16))}</tspan></text>')
            for li, ln in enumerate(dl):
                parts.append(f'<text x="190" y="{ry + 19 + li*17}" class="desc" fill="{C["sub"]}">{escape(ln)}</text>')
        last_ry, _, last_dl = layouts[-1]
        last_baseline = last_ry + 19 + (len(last_dl) - 1) * 17 if last_dl else last_ry
        y = last_baseline + 40

    # Language mix
    parts.append(prompt(PAD, y, "langs --weighted"))
    parts.append(f'<text x="{RIGHT}" y="{y}" text-anchor="end" class="tiny" fill="{C["muted"]}">contribution-weighted</text>')
    bar_x, bar_w, bar_h = PAD, RIGHT - PAD, 14
    bar_y = y + 20
    mix = d["mix"][:5]
    if mix and sum(n for _, n in mix) > 0:
        mix_total = sum(n for _, n in mix)
        pcts = percentages([n for _, n in mix])
        parts.append(f'<clipPath id="bar"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/></clipPath>')
        segs = []
        cursor = bar_x
        for i, (name, count) in enumerate(mix):
            sw = bar_x + bar_w - cursor if i == len(mix) - 1 else int(bar_w * count / mix_total)
            if sw > 0:
                segs.append(f'<rect x="{cursor}" y="{bar_y}" width="{sw}" height="{bar_h}" fill="{MIX[i]}"/>')
                cursor += sw
        parts.append(f'<g clip-path="url(#bar)">{"".join(segs)}</g>')
        legend_y0 = bar_y + bar_h + 25
        for i, (name, count) in enumerate(mix):
            lx = PAD + (i % 3) * 268
            ly = legend_y0 + (i // 3) * 24
            parts.append(f'<rect x="{lx}" y="{ly-9}" width="9" height="9" rx="2" fill="{MIX[i]}"/>')
            parts.append(f'<text x="{lx+16}" y="{ly}" class="small" font-weight="700" fill="{C["text"]}">'
                         f'{escape(truncate(name, 10))}</text>')
            parts.append(f'<text x="{lx+108}" y="{ly}" class="small" fill="{C["muted"]}">{pcts[i]}%</text>')
        y = legend_y0 + ((len(mix) - 1) // 3) * 24 + 40
    else:
        parts.append(f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4" '
                     f'fill="{C["card"]}" stroke="{C["line"]}"/>')
        parts.append(f'<text x="{bar_x + bar_w/2}" y="{bar_y + 11}" text-anchor="middle" '
                     f'class="tiny" fill="{C["muted"]}">n/a</text>')
        y = bar_y + bar_h + 40

    # Closing prompt
    parts.append(f'<text x="{PAD}" y="{y}" class="prompt" xml:space="preserve">'
                 f'<tspan fill="{C["green"]}">crian@git</tspan>'
                 f'<tspan fill="{C["blue"]}"> ~ </tspan><tspan fill="{C["muted"]}">$ </tspan></text>')
    cursor_x = PAD + round(len("crian@git ~ $ ") * 9.03) + 2
    parts.append(f'<rect x="{cursor_x}" y="{y - 14}" width="9" height="17" fill="{C["blue"]}"/>')
    H = y + 36

    css = f"""
    text {{ font-family: {MONO}; }}
    .label {{ font-size: 11px; font-weight: 700; letter-spacing: 1.5px; }}
    .small {{ font-size: 12px; }}
    .tiny {{ font-size: 10.5px; }}
    .val {{ font-size: 15px; font-weight: 700; font-variant-numeric: tabular-nums; }}
    .repo {{ font-size: 15px; font-weight: 700; }}
    .desc {{ font-size: 12px; }}
    .headline {{ font-size: 34px; font-weight: 700; }}
    .out {{ font-size: 13.5px; }}
    .prompt {{ font-size: 15px; font-weight: 700; }}
    .cmd {{ font-size: 14px; }}
    .initial {{ font-size: 28px; font-weight: 700; }}
    """
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
            f'role="img" aria-label="Profile of {escape(OWNER)}">\n<style>{css}</style>\n'
            f'<rect width="{W}" height="{H}" rx="14" fill="{C["bg"]}"/>\n' + "\n".join(parts) + "\n</svg>\n")


if __name__ == "__main__":
    data = demo() if "--demo" in sys.argv else fetch()
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=ROOT,
                                         prefix=".profile.svg.", delete=False) as fh:
            tmp = fh.name
            fh.write(render(data))
        os.chmod(tmp, 0o644)
        os.replace(tmp, OUT)
        tmp = None
    finally:
        if tmp:
            os.unlink(tmp)
    print("wrote", OUT)
