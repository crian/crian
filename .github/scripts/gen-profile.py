#!/usr/bin/env python3
"""Render profile.svg (Bento portfolio, Tokyo Night) as pure vector SVG.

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
SANS = '-apple-system, BlinkMacSystemFont, "Segoe UI", "Helvetica Neue", Arial, "Noto Sans", "DejaVu Sans", sans-serif'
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
        return "RECENTLY"
    return f"PUSHED {dt.date().isoformat()}"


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


def section(y, label, W, pad):
    w = len(label) * 8.2 + 14
    return (f'<text x="{pad}" y="{y}" class="eyebrow" fill="{C["muted"]}">{label}</text>'
            f'<line x1="{pad + w}" y1="{y - 4}" x2="{W - pad}" y2="{y - 4}" stroke="{C["line"]}"/>')


def render(d):
    W, pad = 900, 48
    parts = []

    # Header
    parts.append(f'<text x="{pad}" y="70" class="eyebrow" fill="{C["blue"]}">{escape(CFG["eyebrow"])}</text>')
    for i, line in enumerate(CFG["headline"]):
        parts.append(f'<text x="{pad}" y="{124 + i*52}" class="h1" fill="{C["text"]}">{escape(line)}</text>')
    parts.append(f'<text x="{pad}" y="{124 + 52 + 44}" class="sub" fill="{C["blue"]}">{escape(CFG["subtitle"])}</text>')
    for i, line in enumerate(wrap(CFG["bio"], 56, 3)):
        parts.append(f'<text x="{pad}" y="{262 + i*26}" class="bio" fill="{C["sub"]}">{escape(line)}</text>')

    # Avatar + name
    ax, ay, ar = 640, 252, 34
    if d["avatar"]:
        parts.append(f'<clipPath id="av"><circle cx="{ax}" cy="{ay}" r="{ar}"/></clipPath>'
                     f'<image href="{d["avatar"]}" x="{ax-ar}" y="{ay-ar}" width="{2*ar}" height="{2*ar}" clip-path="url(#av)"/>')
    else:
        parts.append(f'<circle cx="{ax}" cy="{ay}" r="{ar}" fill="{C["card"]}"/>'
                     f'<text x="{ax}" y="{ay+10}" text-anchor="middle" class="h2" fill="{C["blue"]}">{escape(OWNER[:1].upper())}</text>')
    parts.append(f'<circle cx="{ax}" cy="{ay}" r="{ar+2}" fill="none" stroke="{C["line2"]}" stroke-width="2"/>')
    parts.append(f'<text x="{ax+ar+16}" y="{ay-2}" class="name" fill="{C["text"]}">{escape(OWNER)}</text>')
    parts.append(f'<text x="{ax+ar+16}" y="{ay+18}" class="eyebrow" fill="{C["muted"]}">{escape(CFG["role"])}</text>')

    # Stats
    sy, sh = 324, 92
    parts.append(f'<line x1="{pad}" y1="{sy}" x2="{W-pad}" y2="{sy}" stroke="{C["line"]}"/>'
                 f'<line x1="{pad}" y1="{sy+sh}" x2="{W-pad}" y2="{sy+sh}" stroke="{C["line"]}"/>')
    stats = [("PUBLIC REPOS", d["repos"], "Open-source projects", C["blue"]),
             ("STARS EARNED", d["stars"], "Across owned repos", C["yellow"]),
             ("FOLLOWERS", d["followers"], "On GitHub", C["purple"]),
             ("CONTRIBUTIONS", d["contribs"], "Last 12 months", C["green"])]
    cw = (W - 2*pad) / 4
    for i, (lab, val, subl, col) in enumerate(stats):
        x = pad + i*cw + (0 if i == 0 else 22)
        if i:
            parts.append(f'<line x1="{pad + i*cw}" y1="{sy}" x2="{pad + i*cw}" y2="{sy+sh}" stroke="{C["line"]}"/>')
        parts.append(f'<text x="{x}" y="{sy+26}" class="eyebrow" fill="{C["muted"]}">{lab}</text>'
                     f'<text x="{x}" y="{sy+60}" class="stat" fill="{col}">{fmt(val)}</text>'
                     f'<text x="{x}" y="{sy+79}" class="small" fill="{C["muted"]}">{subl}</text>')

    # What I work on
    wy = 466
    parts.append(section(wy, "WHAT I WORK ON", W, pad))
    x, y = pad, wy + 50
    words, cur = [], []
    for text, accent in CFG["focus"]:
        for tok in re.findall(r"\S+|\s+", text):
            if tok.isspace():
                if cur:
                    words.append(cur); cur = []
            else:
                cur.append((tok, accent))
    if cur:
        words.append(cur)
    lines, ln, ln_len = [], [], 0
    for w in words:
        wl = sum(len(t) for t, _ in w)
        if ln and ln_len + wl + 1 > 27:
            lines.append(ln); ln, ln_len = [], 0
        ln.append(w); ln_len += wl + 1
    if ln:
        lines.append(ln)
    for li, ln in enumerate(lines):
        spans = ""
        for wi, w in enumerate(ln):
            for t, acc in w:
                spans += (f'<tspan fill="{C["blue"] if acc else C["text"]}" '
                          f'font-weight="{700 if acc else 400}">{escape(t)}</tspan>')
            if wi < len(ln) - 1:
                spans += "<tspan> </tspan>"
        parts.append(f'<text x="{x}" y="{y + li*34}" class="lead" xml:space="preserve">{spans}</text>')
    lead_bottom = y + (len(lines) - 1)*34
    # Chips (3 x 2)
    chip_w, chip_h, gx, gy = 128, 36, 10, 10
    cx0, cy0 = W - pad - 3*chip_w - 2*gx, wy + 26
    for i, name in enumerate(CFG["stack"][:6]):
        cx, cy = cx0 + (i % 3)*(chip_w+gx), cy0 + (i // 3)*(chip_h+gy)
        parts.append(f'<rect x="{cx}" y="{cy}" width="{chip_w}" height="{chip_h}" rx="8" fill="{C["card"]}" stroke="{C["line"]}"/>'
                     f'<text x="{cx+14}" y="{cy+23}" class="chip" fill="{C["sub"]}">{escape(name)}</text>')

    # Recently active
    ky = max(650, lead_bottom + 56)
    parts.append(section(ky, "RECENTLY ACTIVE", W, pad))
    gap, cwid, chh = 16, (W - 2*pad - 16)/2, 150
    for i, p in enumerate(d["recent"][:4]):
        cx, cy = pad + (i % 2)*(cwid+gap), ky + 22 + (i // 2)*(chh+gap)
        parts.append(f'<rect x="{cx}" y="{cy}" width="{cwid}" height="{chh}" rx="12" fill="{C["card"]}" stroke="{C["line"]}"/>')
        parts.append(f'<text x="{cx+22}" y="{cy+30}" class="eyebrow" fill="{C["purple"]}">{escape(ago(p["pushed"]))}</text>')
        parts.append(f'<text x="{cx+cwid-22}" y="{cy+30}" class="small" text-anchor="end" fill="{C["muted"]}">★ {fmt(p["stars"])}</text>')
        parts.append(f'<text x="{cx+22}" y="{cy+60}" class="card-t" fill="{C["text"]}">{escape(p["name"])}</text>')
        for li, ln in enumerate(wrap(p["desc"], 48, 2)):
            parts.append(f'<text x="{cx+22}" y="{cy+84 + li*19}" class="small" fill="{C["sub"]}">{escape(ln)}</text>')
        if p["lang"]:
            parts.append(f'<circle cx="{cx+27}" cy="{cy+chh-21}" r="4" fill="{C["cyan"]}"/>'
                         f'<text x="{cx+38}" y="{cy+chh-16}" class="chip" fill="{C["sub"]}">{escape(p["lang"])}</text>')

    # Language mix
    my = ky + 22 + 2*chh + gap + 52
    parts.append(section(my, "CONTRIBUTION-WEIGHTED LANGUAGE MIX", W, pad))
    pcts = percentages([n for _, n in d["mix"]])
    mw = (W - 2*pad - 4*14) / 5
    for i, (name, n) in enumerate(d["mix"]):
        x = pad + i*(mw+14)
        parts.append(f'<rect x="{x}" y="{my+16}" width="{mw}" height="3" rx="1.5" fill="{MIX[i]}"/>'
                     f'<text x="{x}" y="{my+44}" class="chip-b" fill="{C["text"]}">{escape(name)}</text>'
                     f'<text x="{x}" y="{my+62}" class="small" fill="{C["muted"]}">{pcts[i]}% of contributions</text>')

    H = my + 120

    css = f"""
    text {{ font-family: {SANS}; }}
    .eyebrow {{ font-family: {MONO}; font-size: 11px; font-weight: 700; letter-spacing: 2px; }}
    .h1 {{ font-size: 46px; font-weight: 800; letter-spacing: -1px; }}
    .h2 {{ font-size: 26px; font-weight: 700; }}
    .sub {{ font-size: 19px; font-weight: 700; }}
    .bio {{ font-size: 16px; }}
    .name {{ font-size: 16px; font-weight: 700; }}
    .stat {{ font-size: 34px; font-weight: 800; }}
    .lead {{ font-size: 25px; }}
    .small {{ font-size: 12.5px; }}
    .chip {{ font-family: {MONO}; font-size: 12.5px; }}
    .chip-b {{ font-size: 15px; font-weight: 700; }}
    .card-t {{ font-size: 21px; font-weight: 700; }}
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
