import base64
import json
import os
import urllib.request
from xml.sax.saxutils import escape

USERNAME = "Abhishek5003"
BG_URL = "https://res.cloudinary.com/spndipml/image/upload/w_900,q_auto,f_jpg/v1798351171/Sunlit_Swan_on_a_Woodland_Pond.png"
TOKEN = os.environ.get("GITHUB_TOKEN", "")


def fetch_bg_base64(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    b64 = base64.b64encode(data).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def fetch_github_stats(username: str, token: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
                date
              }
            }
          }
        }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
          nodes {
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node {
                  name
                  color
                }
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "Abhishek5003-Profile-Generator",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        result = json.loads(resp.read().decode("utf-8"))

    user = result["data"]["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    total_contributions = cal["totalContributions"]

    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    # Calculate longest streak in the past year & recent 14-day bars
    longest_streak = 0
    current = 0
    for d in days:
        if d["contributionCount"] > 0:
            current += 1
            longest_streak = max(longest_streak, current)
        else:
            current = 0

    # Weekly totals for area sparkline (last 16 weeks)
    weekly_totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in cal["weeks"][-16:]]
    recent_days = [d["contributionCount"] for d in days[-14:]]

    # Aggregate languages
    lang_sizes = {}
    lang_colors = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#94a3b8"
            lang_sizes[name] = lang_sizes.get(name, 0) + edge["size"]
            lang_colors[name] = color

    total_size = sum(lang_sizes.values()) or 1
    sorted_langs = sorted(lang_sizes.items(), key=lambda x: x[1], reverse=True)
    top_langs = []
    other_size = 0
    for i, (name, size) in enumerate(sorted_langs):
        if i < 3:
            top_langs.append((name, round(size / total_size * 100, 1), lang_colors[name]))
        else:
            other_size += size
    if other_size > 0:
        top_langs.append(("Other", round(other_size / total_size * 100, 1), "#cbd5e1"))

    if not top_langs:
        top_langs = [("No code yet", 100.0, "#6ee7b7")]

    return {
        "total": total_contributions,
        "streak": longest_streak,
        "weekly": weekly_totals,
        "recent": recent_days,
        "langs": top_langs,
    }


def build_area_path(values: list, x0: float, y0: float, w: float, h: float) -> tuple[str, str]:
    if not values or max(values) == 0:
        line = f"M {x0} {y0 + h} L {x0 + w} {y0 + h}"
        area = f"{line} L {x0 + w} {y0 + h} L {x0} {y0 + h} Z"
        return line, area
    mx = max(values)
    step = w / max(len(values) - 1, 1)
    pts = [(x0 + i * step, y0 + h - (v / mx) * (h - 6)) for i, v in enumerate(values)]
    line = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    area = f"{line} L {x0 + w:.1f} {y0 + h:.1f} L {x0:.1f} {y0 + h:.1f} Z"
    return line, area


def build_svg(bg_data_uri: str, stats: dict) -> str:
    line_path, area_path = build_area_path(stats["weekly"], 65, 1085, 210, 42)

    # Streak bars
    recent = stats["recent"] or [0] * 14
    mx_day = max(recent) or 1
    streak_bars = []
    for i, val in enumerate(recent):
        bh = max(4, int((val / mx_day) * 40))
        bx = 355 + i * 14
        by = 1127 - bh
        streak_bars.append(f'<rect x="{bx}" y="{by}" width="9" height="{bh}" rx="2" fill="#4ade80" opacity="0.9"/>')
    streak_bars_svg = "\n    ".join(streak_bars)

    # Top languages rows
    lang_rows = []
    for idx, (name, pct, color) in enumerate(stats["langs"][:4]):
        ly = 1072 + idx * 17
        bar_w = max(4, int((pct / 100.0) * 75))
        lang_rows.append(
            f'<text x="615" y="{ly}" fill="#e2e8f0" font-size="11" font-family="Segoe UI, sans-serif">{escape(name)}</text>'
            f'<rect x="705" y="{ly - 9}" width="{bar_w}" height="8" rx="2" fill="{escape(color)}"/>'
            f'<text x="845" y="{ly}" fill="#cbd5e1" font-size="11" text-anchor="end" font-family="Segoe UI, sans-serif">{pct}%</text>'
        )
    lang_rows_svg = "\n    ".join(lang_rows)

    # Tech stack grid
    techs = [
        ("HTML5", "#e34f26"), ("CSS3", "#1572b6"), ("Bootstrap", "#7952b3"), ("JavaScript", "#f7df1e"), ("Node.js", "#339933"),
        ("Express.js", "#ffffff"), ("EJS", "#a91e50"), ("MongoDB", "#47a248"), ("MySQL", "#4479a1"), ("Git", "#f05032"),
        ("GitHub", "#e2e8f0"), ("Vercel", "#ffffff"), ("npm", "#cb3837"), ("Nodemon", "#76d04b"), ("C", "#a8b9cc"),
        ("Java", "#f89820"), ("PHP", "#777bb4"), ("Docker", "#2496ed"), ("Kubernetes", "#326ce5"), ("and more", "#94a3b8"),
    ]
    tech_svg = []
    for i, (label, color) in enumerate(techs):
        col = i % 5
        row = i // 5
        tx = 66 + col * 158
        ty = 575 + row * 66
        tech_svg.append(
            f'<rect x="{tx}" y="{ty}" width="142" height="52" rx="10" fill="rgba(15, 30, 20, 0.72)" stroke="rgba(167, 243, 208, 0.22)"/>'
            f'<circle cx="{tx + 71}" cy="{ty + 18}" r="7" fill="{color}"/>'
            f'<text x="{tx + 71}" y="{ty + 40}" fill="#f1f5f9" font-size="12" font-weight="600" text-anchor="middle" font-family="Segoe UI, sans-serif">{escape(label)}</text>'
        )
    tech_grid_svg = "\n    ".join(tech_svg)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1420" viewBox="0 0 900 1420">
  <defs>
    <clipPath id="bgClip">
      <rect width="900" height="1420" rx="16"/>
    </clipPath>
    <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#4ade80" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="#4ade80" stop-opacity="0.05"/>
    </linearGradient>
    <linearGradient id="overlayGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#040d07" stop-opacity="0.35"/>
      <stop offset="50%" stop-color="#040d07" stop-opacity="0.52"/>
      <stop offset="100%" stop-color="#040d07" stop-opacity="0.68"/>
    </linearGradient>
  </defs>

  <!-- Background Image + Dark Forest Overlay -->
  <g clip-path="url(#bgClip)">
    <image href="{bg_data_uri}" x="0" y="0" width="900" height="1420" preserveAspectRatio="xMidYMid slice"/>
    <rect width="900" height="1420" fill="url(#overlayGrad)"/>
  </g>

  <!-- Header -->
  <circle cx="450" cy="72" r="44" fill="rgba(10, 22, 14, 0.78)" stroke="#a7f3d0" stroke-width="2.5"/>
  <text x="450" y="84" fill="#ffffff" font-size="34" font-weight="700" font-style="italic" text-anchor="middle" font-family="Georgia, serif">AS</text>
  <circle cx="482" cy="103" r="7" fill="#4ade80"/>

  <text x="450" y="152" fill="#ffffff" font-size="34" font-weight="700" text-anchor="middle" font-family="Georgia, serif">Abhishek <tspan fill="#6ee7b7">Singh</tspan></text>
  <text x="450" y="178" fill="#e2e8f0" font-size="14" text-anchor="middle" font-family="Segoe UI, sans-serif">Full Stack Developer  |  Problem Solver  |  Lifelong Learner</text>
  <text x="450" y="212" fill="#cbd5e1" font-size="14" font-style="italic" text-anchor="middle" font-family="Georgia, serif">"Consistency beats intensity. One project at a time."</text>

  <!-- About Me Card -->
  <rect x="44" y="240" width="812" height="252" rx="14" fill="rgba(8, 20, 12, 0.68)" stroke="rgba(167, 243, 208, 0.35)" stroke-width="1.2"/>
  <text x="68" y="272" fill="#ffffff" font-size="18" font-weight="700" font-family="Segoe UI, sans-serif">About Me</text>
  <line x1="68" y1="284" x2="832" y2="284" stroke="rgba(167, 243, 208, 0.18)"/>

  <text x="72" y="310" fill="#e2e8f0" font-size="13" font-family="Segoe UI, sans-serif">- Computer Science student passionate about Backend &amp; Full Stack Web Development.</text>
  <text x="72" y="336" fill="#e2e8f0" font-size="13" font-family="Segoe UI, sans-serif">- Currently working on backend &amp; full-stack apps (Node.js, Express.js, MongoDB, MySQL, Vercel).</text>
  <text x="72" y="362" fill="#e2e8f0" font-size="13" font-family="Segoe UI, sans-serif">- Looking to collaborate on Open Source Web Development and MERN Stack Projects.</text>
  <text x="72" y="388" fill="#e2e8f0" font-size="13" font-family="Segoe UI, sans-serif">- Looking for help with Docker, Kubernetes, CI/CD, Cloud Deployment, and AI Integration.</text>
  <text x="72" y="414" fill="#e2e8f0" font-size="13" font-family="Segoe UI, sans-serif">- Currently learning Auth, Sessions, Cookies, MVC Architecture, React, Docker, Kubernetes &amp; AI.</text>
  <text x="72" y="440" fill="#e2e8f0" font-size="13" font-family="Segoe UI, sans-serif">- Ask me about JavaScript, Node.js, Express.js, MongoDB, MySQL, REST APIs, CRUD, Git &amp; GitHub.</text>
  <text x="72" y="466" fill="#a7f3d0" font-size="13" font-family="Segoe UI, sans-serif">- Fun fact: I prefer building real projects after learning every new concept instead of just watching tutorials.</text>

  <!-- Tech Stack Card -->
  <rect x="44" y="512" width="812" height="334" rx="14" fill="rgba(8, 20, 12, 0.68)" stroke="rgba(167, 243, 208, 0.35)" stroke-width="1.2"/>
  <text x="68" y="544" fill="#ffffff" font-size="18" font-weight="700" font-family="Segoe UI, sans-serif">&lt;/&gt; Tech Stack</text>
  <line x1="68" y1="556" x2="832" y2="556" stroke="rgba(167, 243, 208, 0.18)"/>
  {tech_grid_svg}

  <!-- Featured Projects Card -->
  <rect x="44" y="866" width="812" height="120" rx="14" fill="rgba(8, 20, 12, 0.68)" stroke="rgba(167, 243, 208, 0.35)" stroke-width="1.2"/>
  <text x="68" y="896" fill="#ffffff" font-size="18" font-weight="700" font-family="Segoe UI, sans-serif">Featured Projects</text>
  <rect x="66" y="912" width="182" height="58" rx="10" fill="rgba(15, 30, 20, 0.75)" stroke="rgba(167, 243, 208, 0.22)"/>
  <text x="157" y="938" fill="#6ee7b7" font-size="13" font-weight="700" text-anchor="middle" font-family="Segoe UI, sans-serif">WhatsApp</text>
  <text x="157" y="956" fill="#e2e8f0" font-size="11" text-anchor="middle" font-family="Segoe UI, sans-serif">CRUD Clone</text>

  <rect x="262" y="912" width="182" height="58" rx="10" fill="rgba(15, 30, 20, 0.75)" stroke="rgba(167, 243, 208, 0.22)"/>
  <text x="353" y="938" fill="#f87171" font-size="13" font-weight="700" text-anchor="middle" font-family="Segoe UI, sans-serif">Mini Quora</text>
  <text x="353" y="956" fill="#e2e8f0" font-size="11" text-anchor="middle" font-family="Segoe UI, sans-serif">Clone</text>

  <rect x="458" y="912" width="182" height="58" rx="10" fill="rgba(15, 30, 20, 0.75)" stroke="rgba(167, 243, 208, 0.22)"/>
  <text x="549" y="936" fill="#60a5fa" font-size="12" font-weight="700" text-anchor="middle" font-family="Segoe UI, sans-serif">SQL User Mgmt</text>
  <text x="549" y="955" fill="#94a3b8" font-size="11" text-anchor="middle" font-family="Segoe UI, sans-serif">(Uploading Soon)</text>

  <rect x="654" y="912" width="182" height="58" rx="10" fill="rgba(15, 30, 20, 0.75)" stroke="rgba(167, 243, 208, 0.22)"/>
  <text x="745" y="936" fill="#fbbf24" font-size="12" font-weight="700" text-anchor="middle" font-family="Segoe UI, sans-serif">SkyCast Weather</text>
  <text x="745" y="955" fill="#6ee7b7" font-size="11" text-anchor="middle" font-family="Segoe UI, sans-serif">(Live on Vercel)</text>

  <!-- GitHub Stats Card -->
  <rect x="44" y="1006" width="812" height="145" rx="14" fill="rgba(8, 20, 12, 0.68)" stroke="rgba(167, 243, 208, 0.35)" stroke-width="1.2"/>
  <text x="68" y="1036" fill="#ffffff" font-size="18" font-weight="700" font-family="Segoe UI, sans-serif">GitHub Stats (Live)</text>

  <!-- Total Contributions -->
  <text x="68" y="1062" fill="#fbbf24" font-size="17" font-weight="700" font-family="Segoe UI, sans-serif">{stats["total"]}</text>
  <text x="68" y="1078" fill="#cbd5e1" font-size="11" font-family="Segoe UI, sans-serif">Total Contributions (1Y)</text>
  <path d="{area_path}" fill="url(#areaGrad)"/>
  <path d="{line_path}" fill="none" stroke="#4ade80" stroke-width="2"/>

  <!-- Streak -->
  <text x="355" y="1062" fill="#fb923c" font-size="17" font-weight="700" font-family="Segoe UI, sans-serif">{stats["streak"]} Days</text>
  <text x="355" y="1078" fill="#cbd5e1" font-size="11" font-family="Segoe UI, sans-serif">Longest Streak</text>
  {streak_bars_svg}

  <!-- Top Languages -->
  <text x="615" y="1050" fill="#facc15" font-size="13" font-weight="700" font-family="Segoe UI, sans-serif">Top Languages</text>
  {lang_rows_svg}

  <!-- 2026 Goals & Socials -->
  <rect x="44" y="1172" width="396" height="170" rx="14" fill="rgba(8, 20, 12, 0.68)" stroke="rgba(167, 243, 208, 0.35)" stroke-width="1.2"/>
  <text x="68" y="1202" fill="#ffffff" font-size="17" font-weight="700" font-family="Segoe UI, sans-serif">2026 Goals</text>
  <text x="72" y="1228" fill="#a7f3d0" font-size="12" font-family="Segoe UI, sans-serif">[x] Master the MERN Stack</text>
  <text x="72" y="1248" fill="#a7f3d0" font-size="12" font-family="Segoe UI, sans-serif">[x] Build Full Stack Applications</text>
  <text x="72" y="1268" fill="#a7f3d0" font-size="12" font-family="Segoe UI, sans-serif">[x] Learn Docker &amp; Kubernetes</text>
  <text x="72" y="1288" fill="#a7f3d0" font-size="12" font-family="Segoe UI, sans-serif">[x] Learn AI &amp; Machine Learning</text>
  <text x="72" y="1308" fill="#a7f3d0" font-size="12" font-family="Segoe UI, sans-serif">[x] Contribute to Open Source</text>
  <text x="72" y="1328" fill="#a7f3d0" font-size="12" font-family="Segoe UI, sans-serif">[x] Secure a Software Development Internship</text>

  <rect x="460" y="1172" width="396" height="170" rx="14" fill="rgba(8, 20, 12, 0.68)" stroke="rgba(167, 243, 208, 0.35)" stroke-width="1.2"/>
  <text x="484" y="1202" fill="#ffffff" font-size="17" font-weight="700" font-family="Segoe UI, sans-serif">Socials</text>
  <text x="484" y="1242" fill="#f472b6" font-size="14" font-weight="600" font-family="Segoe UI, sans-serif">Instagram: @Abhishek_5510a</text>
  <text x="484" y="1278" fill="#fbbf24" font-size="14" font-weight="600" font-family="Segoe UI, sans-serif">Email: abhisheksingha96101@gmail.com</text>
  <text x="484" y="1314" fill="#6ee7b7" font-size="13" font-family="Segoe UI, sans-serif">GitHub: github.com/Abhishek5003</text>

  <!-- Footer -->
  <text x="450" y="1386" fill="#e2e8f0" font-size="16" font-style="italic" text-anchor="middle" font-family="Georgia, serif">"Dream Big • Code Bigger"</text>
</svg>'''


if __name__ == "__main__":
    bg = fetch_bg_base64(BG_URL)
    stats = fetch_github_stats(USERNAME, TOKEN)
    svg = build_svg(bg, stats)
    with open("https://res.cloudinary.com/spndipml/image/upload/v1798351171/Sunlit_Swan_on_a_Woodland_Pond.png", "w", encoding="utf-8") as f:
        f.write(svg)
    print("Generated profile.svg successfully.")
