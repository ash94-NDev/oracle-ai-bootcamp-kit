# Course-page visual theme

Source: `Oracle_AI_Data_Docs_Bootcamp.html`, primarily CSS lines 12–140.

| Token | Exact CSS value | Where used in the HTML |
|---|---|---|
| Page background | `--bg: #070b19` | `body` background, line 15 |
| Card surface | `--panel: rgba(255,255,255,.04)` | `.card`, `.stat`, answer details, lines 55, 66, 130 |
| Raised surface | `--panel2: rgba(255,255,255,.08)` | Chips, navigation, buttons, line 53 and related selectors |
| Border | `--line: rgba(148,163,184,.18)` | Cards, pills, controls, tables, footer |
| Heading/body text | `--ink: #e5e9f5` | `body` text; headings inherit it |
| Muted text | `--muted: #9aa6c2` | Hero lead, stats, card metadata, footer |
| Red | `--red: #f87171` | Warning callout label |
| Orange | `--org: #fb923c` | Fact-card border/label |
| Cyan | `--c1: #22d3ee` | Links, blue pill, section eyebrow, table header |
| Violet | `--c2: #a78bfa` | Experienced-track pill and code disclosure marker |
| Pink | `--c3: #f472b6` | Declared token; no selector use found |
| Success green | `--ok: #34d399` | Status dot and `.good` callout |
| Warning yellow | `--warn: #fbbf24` | `.tip` callout label |
| Fresher green | `--fr: #4ade80` | Fresher-track pill and selected control |
| Experienced violet | `--ex: #a78bfa` | Experienced-track pill and selected control |
| Hero gradient | `--grad: linear-gradient(120deg,#f87171,#fb923c 35%,#a78bfa 75%,#22d3ee)` | `.gt` gradient text, day-number tile, primary button |
| Background glow | `radial-gradient(900px 600px at 90% -10%,rgba(248,113,113,.10),transparent 60%), radial-gradient(800px 500px at -10% 40%,rgba(167,139,250,.10),transparent 60%), radial-gradient(700px 500px at 60% 110%,rgba(34,211,238,.07),transparent 60%)` | Fixed `body::before` decoration, line 16 |
| Main radius | `--r: 16px` | Cards, stats, flow and concept panels |
| Other radii | `12px`, `10px`, `8px`, `6px`, `999px`, `17px` | Callouts/tables, shell/code blocks, buttons/code, pills, day tile |
| Main font | `Inter,"Segoe UI",system-ui,sans-serif` | `body`, line 15 |
| Heading weight | `800` for `.hero h1`; section/card headings have no explicit CSS weight | Hero heading, line 50; heading selectors lines 50, 68–69 |
| Body weight | `400` (normal/default) | Body text; no explicit `font-weight` on `body` |
| Code font | `"JetBrains Mono","Cascadia Code",Consolas,monospace` | `code,pre`, line 18 |
| Code colors | `#dbe4ff`; inline code `#ddd6fe`; code labels `#c7d2fe` | Code block, inline code and disclosure summary |
| Shadow | No `box-shadow` declaration found | Cards have borders; top bar instead uses `backdrop-filter: blur(12px)` |
| Header/hero | Sticky translucent top bar `rgba(7,11,25,.82)` with 12px blur and bottom border; centered hero; gradient only on `.gt`; rounded badge/chips | `.topbar` lines 24–25; `.hero`, `.badge`, `.chip` lines 48–53 |
| Mode | No dark/light toggle; the controls switch Fresher/Experienced tracks. Print CSS changes to white. | `body[data-track]` lines 37–39; `@media print` lines 135–140 |

## Deck mapping

- The deck uses `#070B19` backgrounds. CSS alpha surfaces are represented by opaque PowerPoint approximations composited over that background: panel `#111522`, raised panel `#1B1F2B`, border `#202636`. Cards use rounded rectangles to approximate the 16px radius; the HTML does not specify shadows and the deck disables them.
- HTML heading/body color maps to `#E5E9F5`; muted text maps to `#9AA6C2`. The page uses Inter, JetBrains Mono, and Cascadia Code as primary fonts, but those were not installed on this machine. The deck uses installed, PowerPoint-safe Segoe UI (bold for headings) and Consolas for code.
- The source gradient and cyan/green/red/orange accents are not used as decoration: cyan `#22D3EE` could read as SQL blue; greens `#34D399`/`#4ADE80` could read as RAG green; red `#F87171` and orange `#FB923C` could blur the guardrail/failure meanings. Violet `#A78BFA` and pink `#F472B6` are used for non-path decoration.
- The source's red and cyan radial glows are likewise omitted; only a small violet title rule is used for decoration.
- Semantic colors remain reserved: SQL path `#2563EB`, RAG path `#16A34A`, guardrails `#DC2626`, failure/not-yet-complete `#D97706`, and neutral chart values `#374151`/`#9CA3AF`.
- Blue and green appear only on SQL-path and RAG-path elements (slides 3 and 4 mini-map and path cards). Violet is the only decorative accent.

## Structure and contrast (27-slide working deck)

- Slides: 1 cover, 2 router, 3 SQL path, 4 RAG path, 5 test-shaped patches removed, 6 routing chart, 7 retry vs no retry, 8 independent check. Mini-map footer on slides 2-4.
- Slides 9–27 are an appended working selection for a later final cut. Business charts use violet and neutral shades only; amber outlines denote caveats. Source, priority, and suggested 7-minute order are in `DEMO_DECK.md`.
- Body text on the dark backgrounds (`#E5E9F5` on `#070B19`, `#9AA6C2` on `#111522`) is above 4.5:1.
- Amber `#D97706` text on `#070B19` is about 6.2:1. Dark ink `#1F2937` on an amber fill is about 4.6:1; use the text color `#1F2937` (not black) for amber-filled labels.
- Red `#DC2626` on `#070B19` is about 4.1:1, which passes 4.5:1 only for large text. Red is used for strips, borders and fills, and for body text only at 20 pt or larger.
- Green label text `#052E16` on `#16A34A` is about 4.5:1 (borderline); keep labels bold.
- White text on blue `#2563EB` is about 5.2:1.
- Constants (colors, fonts, sizes, geometry) are centralised at the top of `deck/build_deck.py`. Layout boxes leave room for Segoe UI width; there was no LibreOffice render, so fit was checked by a 1.15 width-factor estimate only.

Rebuild with `python deck/build_deck.py` from the kit root (or invoke the script from any directory).
