"""Finished-looking websites from a small local brain.

A 3B local model cannot design a whole page, but it can write the words: names, menu items, prices, quotes. Reo
supplies the rest: a theme picked for the subject (palette and font pairing), the layout, and the motion kit.
CONTENT_PROMPT asks for a short JSON object; render_site turns it into the page, filling anything missing, so a
thin or broken answer still gives a complete site. For apps and games the brain writes only the working part
(APP_PROMPT) and wrap_app puts it in a styled frame.
"""

from __future__ import annotations

import html
import json
import re
from typing import Any
from urllib.parse import quote

CONTENT_PROMPT = """You write the words for a website. Reply with ONE JSON object only, no other text.
Make the content specific and believable for the request: real-sounding names, items, prices in the local
currency, dates, quotes. Never lorem ipsum. Keys:
{"name": "business or person name", "kind": "what it is, e.g. yoga studio",
 "tagline": "3-5 word label", "headline": "punchy 4-8 word headline", "subline": "one inviting sentence",
 "cta": "main button text",
 "about": {"title": "...", "text": "2-3 sentences", "points": ["...", "...", "..."]},
 "stats": [{"value": "1200", "suffix": "+", "label": "..."}, 4 of these],
 "items_title": "e.g. Our Menu / Our Classes / Our Work", "items": [{"name": "...", "text": "one line",
   "price": "e.g. ₹350 or empty", "tag": "short tag"}, 6 of these],
 "features_title": "...", "features": [{"icon": "one emoji", "title": "...", "text": "one line"}, 3 of these],
 "testimonials": [{"quote": "...", "name": "...", "role": "..."}, 3 of these],
 "plans": [{"name": "...", "price": "...", "period": "/month", "features": ["...", "..."], "popular": false}],
 "contact": {"address": "...", "phone": "...", "email": "...", "hours": "..."},
 "photo_words": "2 or 3 comma-separated words for photos, e.g. yoga,meditation"}
Leave "plans" as [] if prices per plan do not fit the subject."""

PERSONAL_PROMPT = """You write the words for a personal celebration page. Reply with ONE JSON object only.
Warm, specific and heartfelt; never business wording (no prices, no "customers", no addresses or phone numbers).
Keys:
{"name": "the person or couple", "occasion": "e.g. birthday / wedding / anniversary / farewell",
 "tagline": "3-5 word label", "headline": "joyful 3-7 word headline", "subline": "one warm sentence",
 "cta": "e.g. Leave a wish",
 "about": {"title": "...", "text": "2-3 sentences about them", "points": ["...", "...", "..."]},
 "items_title": "e.g. Favourite memories", "items": [{"name": "memory title", "text": "one line"}, 6 of these],
 "features_title": "e.g. Things we love about Ravi", "features": [{"icon": "one emoji", "title": "...",
   "text": "one line"}, 3 of these],
 "testimonials": [{"quote": "a wish from a friend", "name": "...", "role": "e.g. best friend"}, 3 of these],
 "details": {"date": "only if known", "time": "", "venue": ""},
 "photo_words": "e.g. birthday,party"}"""

PERSONAL_RE = re.compile(r"birthday|b'?day|anniversar|wedding|invitation|farewell|congratulat|graduation|baby shower|"
                         r"engagement|retirement|get well|tribute|memorial|proposal|valentine|for my (?:friend|mom|mum|"
                         r"dad|wife|husband|girlfriend|boyfriend|sister|brother|son|daughter)", re.I)


def is_personal(request: str) -> bool:
    return bool(PERSONAL_RE.search(request or ""))


APP_PROMPT = """You write a small, fully working web app or game. Reply with HTML only, no explanations:
one <div id="app"> holding the app, one <style> for it, and one <script> that makes everything work (keyboard
support, save state in localStorage where it fits, a score or progress where it fits). No <html>, <head> or
<body> tags: Reo puts it in a styled page. Keep the styling simple; Reo's frame styles buttons, inputs and lists."""

THEMES: dict[str, dict[str, str]] = {
    "warm": {"bg": "#fbf6ee", "bg2": "#f3e9da", "ink": "#2b1d14", "muted": "#7a6556", "accent": "#c8742c",
             "accent2": "#8a4b1f", "dark": "#1e140e", "on_dark": "#fbf1e4", "display": "Playfair Display",
             "body": "DM Sans", "weight": "700"},
    "calm": {"bg": "#f7f5ef", "bg2": "#ebe7dc", "ink": "#1f2e27", "muted": "#64736b", "accent": "#2f5d4a",
             "accent2": "#c9a46b", "dark": "#1d3a2f", "on_dark": "#f1efe6", "display": "Fraunces",
             "body": "Manrope", "weight": "600"},
    "dark": {"bg": "#0b0d17", "bg2": "#12162a", "ink": "#eef0ff", "muted": "#9aa0c3", "accent": "#7c5cff",
             "accent2": "#21d4fd", "dark": "#06070e", "on_dark": "#eef0ff", "display": "Space Grotesk",
             "body": "Inter", "weight": "700"},
    "vibrant": {"bg": "#fff6fb", "bg2": "#ffe6f2", "ink": "#2a0f24", "muted": "#8b5c7c", "accent": "#ff3d8b",
                "accent2": "#ffb238", "dark": "#2a0f24", "on_dark": "#fff1f8", "display": "Syne",
                "body": "DM Sans", "weight": "800"},
    "luxe": {"bg": "#0e0e0e", "bg2": "#171615", "ink": "#f4efe6", "muted": "#a59e92", "accent": "#d4b072",
             "accent2": "#f4efe6", "dark": "#080808", "on_dark": "#f4efe6", "display": "Cormorant Garamond",
             "body": "Inter", "weight": "600"},
    "bold": {"bg": "#0f0f10", "bg2": "#1a1a1c", "ink": "#f5f5f5", "muted": "#a3a3a8", "accent": "#ff5a1f",
             "accent2": "#ffd60a", "dark": "#050505", "on_dark": "#f5f5f5", "display": "Archivo Black",
             "body": "Inter", "weight": "400"},
    "fresh": {"bg": "#f6f9ff", "bg2": "#e8effd", "ink": "#0f1b33", "muted": "#5d6b88", "accent": "#2563eb",
              "accent2": "#14b8a6", "dark": "#0f1b33", "on_dark": "#eef3ff", "display": "Plus Jakarta Sans",
              "body": "Inter", "weight": "800"},
}

_THEME_WORDS = [
    ("warm", r"caf[eé]|coffee|bakery|bake|restaurant|food|kitchen|tea|bistro|pizza|dessert|chocolate|farm|wine"),
    ("calm", r"yoga|spa|wellness|health|clinic|therapy|meditat|nature|garden|plant|organic|doctor|dental|retreat"),
    ("vibrant", r"birthday|party|wedding|kids|child|event|festival|celebrat|invitation|candy|toy|music|dance"),
    ("luxe", r"luxury|fashion|jewel|hotel|photograph|portfolio|salon|boutique|perfume|watch|art|gallery|architect"),
    ("bold", r"gym|fitness|sport|boxing|crossfit|martial|athlet|car|garage|motor|bike|football|cricket"),
    ("dark", r"tech|startup|software|saas|app|game|gaming|agency|crypto|ai\b|developer|studio|esports|cyber"),
]


def theme_for(request: str) -> str:
    low = (request or "").lower()
    for name, words in _THEME_WORDS:
        if re.search(words, low):
            return name
    return "fresh"


def parse_content(text: str) -> dict[str, Any]:
    """The JSON object in a model's reply; {} when there is none."""
    text = (text or "").strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return {}
    raw = text[start:end + 1]
    for attempt in (raw, re.sub(r",\s*([}\]])", r"\1", raw)):  # a trailing comma is a common small-model slip
        try:
            data = json.loads(attempt)
            return data if isinstance(data, dict) else {}
        except ValueError:
            continue
    return {}


def _s(value: Any, default: str = "", limit: int = 400) -> str:
    text = value if isinstance(value, str) and value.strip() else default
    return html.escape(str(text).strip()[:limit])


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _dicts(value: Any, n: int) -> list[dict[str, Any]]:
    return [v for v in _list(value) if isinstance(v, dict)][:n]


def _name_from(request: str) -> str:
    m = re.search(r"\b(?:called|named)\s+['\"]?([A-Za-z0-9&' -]{2,40}?)['\"]?(?:\s+(?:in|at|for|and|with)\b|[,.]|$)",
                  request or "")
    if m:
        return m.group(1).strip().title() if m.group(1).islower() else m.group(1).strip()
    m = re.search(r"\bfor\s+(?:my\s+|our\s+|a\s+)?(?:friend\s+)?([A-Z][\w&'-]+(?:\s+[A-Z][\w&'-]+){0,3})", request or "")
    return m.group(1) if m else ""


# Photos checked to load and to show what their subject says, so a page never shows a car on a yoga site.
PHOTOS: dict[str, tuple[str, list[str]]] = {
    "coffee": (r"caf[eé]|coffee|espresso|barista|latte|\btea\b", [
        "1501339847302-ac426a4a7cbb", "1442512595331-e89e73853f31", "1514432324607-a09d9b4aefdd",
        "1510591509098-f4fdc6d0ff04", "1572442388796-11668a67e53d", "1534778101976-62847782c213",
        "1541167760496-1628856ab772", "1606313564200-e75d5e30476c"]),
    "bakery": (r"bak|bread|pastr|cake|croissant|dessert|sweet|patisser", [
        "1509440159596-0249088772ff", "1555507036-ab1f4038808a", "1517433670267-08bbd4be890f",
        "1586444248902-2f64eddc13df", "1578985545062-69928b1d9587",
        "1549931319-a545dcf3bc73", "1533134242443-d4fd215305ad", "1558961363-fa8fdf82db35"]),
    "food": (r"restaurant|food|kitchen|\bdine|dining|bistro|pizza|chef|cater|meal|cook|recipe|grill|biryani|dhaba", [
        "1517248135467-4c7edcad34c4", "1504674900247-0877df9cc836", "1414235077428-338989a2e8c0",
        "1555396273-367ea4eb4db5", "1565299624946-b28f40a0ae38", "1546069901-ba9599a7e63c",
        "1556909114-f6e7ad7d3136"]),
    "yoga": (r"yoga|meditat|pilates|mindful|wellness|retreat", [
        "1545205597-3d9d02c29597", "1599447421416-3414500d18a5", "1506126613408-eca07ce68773",
        "1518611012118-696072aa579a", "1575052814086-f385e2e2ad1b", "1544367567-0f2fcb009e0b"]),
    "spa": (r"\bspa\b|massage|salon|beauty|\bhair|\bnail|skin|barber", [
        "1560066984-138dadb4c035", "1544161515-4ab6ce6db874", "1599447421416-3414500d18a5"]),
    "gym": (r"\bgym|fitness|workout|crossfit|trainer|boxing|athlet|\bsports?\b|muscle", [
        "1534438327276-14e5300c3a48", "1517836357463-d25dfeac3438", "1571019613454-1cb2f99b2d8b",
        "1540497077202-7c8a3999166f", "1576678927484-cc907957088c", "1534258936925-c58bed479fcb"]),
    "tech": (r"tech|software|startup|saas|\bapps?\b|developer|\bcod(e|ing)\b|\bai\b|agency|digital|cyber|\bit\b|\bdata\b|\bgam(e|ing)", [
        "1518770660439-4636190af475", "1498050108023-c5249f4df085", "1522071820081-009f0129c71c",
        "1551434678-e076c223a692", "1460925895917-afdab827c52f", "1531297484001-80022131f5a1",
        "1550751827-4bd374c3f58b", "1556761175-5973dc0f32e7", "1550745165-9bc0b252726f"]),
    "party": (r"birthday|party|celebrat|anniversar|festival|\bevents?\b|surprise|friend", [
        "1530103862676-de8c9debad1d", "1464349095431-e9a21285b5f3", "1513151233558-d860c5398176",
        "1492684223066-81342ee5ff30", "1529156069898-49953e39b3ac", "1511632765486-a01980e01a18"]),
    "wedding": (r"wedding|bride|marriage|engage|shaadi|invitation", [
        "1519741497674-611481863552", "1511285560929-80b456fea0bc", "1492684223066-81342ee5ff30"]),
    "fashion": (r"fashion|cloth|boutique|apparel|\bwear|\bstyle|jewel|\bshop|\bstore", [
        "1490481651871-ab68de25d43d", "1445205170230-053b83016050", "1483985988355-763728e1935b",
        "1469334031218-e382a71b716b"]),
    "music": (r"music|\bband\b|concert|\bdj\b|singer|guitar|dance|\bclub\b", [
        "1511379938547-c1f69419868d", "1493225457124-a3eb161ffa5f", "1459749411175-04bf5292ceea",
        "1506157786151-b8491531f063"]),
    "photo": (r"photograph|portfolio|camera|\bfilm|artist|\bart\b|gallery|creative|design", [
        "1554048612-b6a482bc67e5", "1524678606370-a47ad25cb82a", "1493863641943-9b68992a8d07",
        "1516035069371-29a1b244cc32", "1470071459604-3b5ec3a7fe05", "1501854140801-50d01698950b"]),
    "nature": (r"nature|garden|plant|\bfarm|organic|\beco\b|green|landscap|trek|\bhik|camp|flower", [
        "1501854140801-50d01698950b", "1470071459604-3b5ec3a7fe05", "1441974231531-c6227db76b6e",
        "1585320806297-9794b3e4eeae", "1416879595882-3373a0480b5b"]),
    "travel": (r"travel|\btour|\btrip|holiday|beach|resort|hotel|\bstay|homestay|vacation", [
        "1488646953014-85cb44e25828", "1507525428034-b723cf961d3e", "1566073771259-6a8506099945",
        "1470071459604-3b5ec3a7fe05"]),
    "home": (r"real estate|property|\bhomes?\b|\bhouse|apartment|interior|architect|furniture|realtor|villa", [
        "1600596542815-ffad4c1539a9", "1512917774080-9991f1c4c750", "1524758631624-e2822e304c36",
        "1497366216548-37526070297c"]),
    "car": (r"\bcars?\b|garage|\bmotor|\bauto\b|vehicle|\bbikes?\b|driving|mechanic", [
        "1492144534655-ae79c964c9d7", "1503376780353-7e6692767b70"]),
    "health": (r"clinic|doctor|dental|dentist|hospital|health|medical|pharma|therapy|\bcare\b", [
        "1576091160399-112ba8d25d1d", "1519494026892-80bbd2d6fd0d"]),
    "kids": (r"\bkids?\b|child|school|nursery|\btoys?\b|daycare", [
        "1503454537195-1dcabb73ffb9", "1530103862676-de8c9debad1d"]),
    "books": (r"\bbooks?\b|librar|tutor|coach|course|learn|education|academy|\bblog|writer", [
        "1481627834876-b7833e8f5570", "1497366216548-37526070297c"]),
    "pets": (r"\bpets?\b|\bdogs?\b|\bcats?\b|\bvet\b|groom|puppy|kitten", [
        "1517849845537-4d257902454a", "1514888286974-6c03e2ca1dba"]),
    "city": (r"\bcity|urban|office|business|consult|finance|\blaw\b|corporate|company", [
        "1477959858617-67f85cf4f1df", "1449824913935-59a10b8d2000", "1497366216548-37526070297c",
        "1551434678-e076c223a692"]),
}
_THEME_PHOTOS = {"warm": "food", "calm": "nature", "vibrant": "party", "luxe": "photo", "bold": "gym", "dark": "tech",
                 "fresh": "city"}


def photos_for(text: str, theme: str = "fresh") -> list[str]:
    """Photo ids for the subject, best match first; never empty."""
    low = (text or "").lower()
    hits = [(len(re.findall(rx, low)), name) for name, (rx, _) in PHOTOS.items()]
    picked = [name for n, name in sorted(hits, key=lambda h: -h[0]) if n]
    pool: list[str] = []
    for name in picked or [_THEME_PHOTOS.get(theme, "city")]:
        pool += [i for i in PHOTOS[name][1] if i not in pool]
    return pool


def _photo(pool: list[str], n: int, w: int = 1200, h: int = 900) -> str:
    return f"https://images.unsplash.com/photo-{pool[n % len(pool)]}?auto=format&fit=crop&w={w}&h={h}&q=80"


_EMOJI_WORDS = [(r"teach|instruct|certif|expert|coach|chef|staff|team", "🎓"), (r"time|hour|clock|schedul|flexib", "🕒"),
                (r"access|wheel", "♿"), (r"price|afford|cheap|value|budget", "💸"), (r"organic|plant|green|eco|natur", "🌿"),
                (r"fresh|bake|bread|oven", "🥐"), (r"coffee|bean|brew", "☕"), (r"love|heart|care|friendly", "💛"),
                (r"fast|quick|deliver|speed", "⚡"), (r"safe|secur|trust|clean", "🛡️"), (r"quality|award|best|premium", "🏆"),
                (r"locat|map|place|near", "📍"), (r"music|sound", "🎵"), (r"party|celebr|fun|gift", "🎉")]


def _icon(icon: Any, title: str) -> str:
    """The model's emoji, or one that fits the title when it wrote a word instead."""
    text = str(icon or "").strip()
    if text and not re.search(r"[A-Za-z0-9]", text) and len(text) <= 4:
        return html.escape(text)
    low = f"{text} {title}".lower()
    return next((e for rx, e in _EMOJI_WORDS if re.search(rx, low)), "✦")


CSS = """
*{box-sizing:border-box;margin:0;padding:0}
:root{--bg:%(bg)s;--bg2:%(bg2)s;--ink:%(ink)s;--muted:%(muted)s;--accent:%(accent)s;--accent2:%(accent2)s;
--dark:%(dark)s;--on-dark:%(on_dark)s;--display:'%(display)s',serif;--body:'%(body)s',system-ui,sans-serif}
html{scroll-behavior:smooth}
body{font-family:var(--body);background:var(--bg);color:var(--ink);line-height:1.65;-webkit-font-smoothing:antialiased}
img{display:block;max-width:100%%}
a{color:inherit;text-decoration:none}
.wrap{width:min(1180px,92vw);margin:0 auto}
h1,h2,h3{font-family:var(--display);font-weight:%(weight)s;line-height:1.08;letter-spacing:-.02em}
.eyebrow{display:inline-block;font-size:.78rem;font-weight:700;letter-spacing:.18em;text-transform:uppercase;
color:var(--accent);margin-bottom:1rem}
.btn{display:inline-flex;align-items:center;gap:.5rem;padding:1rem 1.8rem;border-radius:999px;font-weight:700;
background:var(--accent);color:#fff;border:2px solid var(--accent);cursor:pointer;font:inherit;font-weight:700;
transition:transform .3s,box-shadow .3s,background .3s}
.btn:hover{box-shadow:0 18px 40px -12px var(--accent)}
.btn.ghost{background:transparent;color:inherit;border-color:currentColor}
nav{position:fixed;inset:0 0 auto 0;z-index:50;padding:1.1rem 0;transition:all .35s;
background:color-mix(in srgb,var(--bg) 70%%,transparent);backdrop-filter:blur(14px)}
nav .wrap{display:flex;align-items:center;justify-content:space-between;gap:1rem}
.logo{font-family:var(--display);font-size:1.5rem;font-weight:%(weight)s}
.logo span{color:var(--accent)}
.links{display:flex;gap:2rem;font-weight:600;font-size:.95rem}
.links a{position:relative}
.links a:after{content:"";position:absolute;left:0;bottom:-4px;height:2px;width:0;background:var(--accent);
transition:width .3s}
.links a:hover:after{width:100%%}
.burger{display:none;background:none;border:0;font-size:1.6rem;color:inherit;cursor:pointer}
.hero{position:relative;min-height:100vh;display:flex;align-items:center;overflow:hidden;color:#fff;isolation:isolate}
.hero .bgimg{position:absolute;inset:-6%%;z-index:-2;background:linear-gradient(135deg,var(--accent2),var(--accent));
animation:drift 22s ease-in-out infinite alternate}
.hero .bgimg img{width:100%%;height:100%%;object-fit:cover}
.hero:after{content:"";position:absolute;inset:0;z-index:-1;
background:linear-gradient(180deg,rgba(0,0,0,.25),rgba(0,0,0,.65))}
@keyframes drift{from{transform:scale(1)}to{transform:scale(1.12) translate(-1.5%%,-1%%)}}
.hero h1{font-size:clamp(2.8rem,7.2vw,6.4rem);max-width:15ch;margin-bottom:1.4rem}
.hero p{font-size:clamp(1.05rem,1.6vw,1.3rem);max-width:46ch;opacity:.9;margin-bottom:2.2rem}
.hero .eyebrow{color:#fff;background:rgba(255,255,255,.14);padding:.45rem 1rem;border-radius:999px;
border:1px solid rgba(255,255,255,.3)}
.hero .row{display:flex;gap:1rem;flex-wrap:wrap}
.blob{position:absolute;border-radius:50%%;filter:blur(60px);opacity:.45;z-index:-1;animation:float 12s ease-in-out infinite}
.blob.a{width:380px;height:380px;background:var(--accent);right:-80px;top:12%%}
.blob.b{width:300px;height:300px;background:var(--accent2);left:-60px;bottom:8%%;animation-delay:-6s}
@keyframes float{50%%{transform:translate(30px,-40px) scale(1.08)}}
.scroll-hint{position:absolute;bottom:2rem;left:50%%;width:26px;height:42px;border:2px solid rgba(255,255,255,.7);
border-radius:14px;transform:translateX(-50%%)}
.scroll-hint:after{content:"";position:absolute;left:50%%;top:8px;width:4px;height:8px;border-radius:2px;
background:#fff;transform:translateX(-50%%);animation:wheel 1.6s infinite}
@keyframes wheel{to{transform:translate(-50%%,14px);opacity:0}}
section{padding:clamp(4.5rem,9vw,8rem) 0}
.alt{background:var(--bg2)}
.dark{background:var(--dark);color:var(--on-dark)}
.dark .eyebrow,.dark .stats strong,footer .logo span{color:var(--accent2)}
.dark .muted{color:color-mix(in srgb,var(--on-dark) 70%%,transparent)}
.head{text-align:center;max-width:680px;margin:0 auto 3.5rem}
.head h2{font-size:clamp(2.1rem,4.4vw,3.6rem)}
.head p{color:var(--muted);margin-top:1rem}
.muted{color:var(--muted)}
.about{display:grid;grid-template-columns:1.05fr 1fr;gap:4rem;align-items:center}
.about .pics{position:relative}
.about .pics img{border-radius:24px;width:100%%;aspect-ratio:4/5;object-fit:cover;
box-shadow:0 40px 80px -30px rgba(0,0,0,.45);background:linear-gradient(135deg,var(--accent),var(--accent2))}
.about .pics .small{position:absolute;width:46%%;right:-6%%;bottom:-8%%;aspect-ratio:1;border:8px solid var(--bg)}
.about h2{font-size:clamp(2rem,3.8vw,3.2rem);margin-bottom:1.2rem}
.points{list-style:none;margin-top:1.6rem;display:grid;gap:.8rem}
.points li{display:flex;gap:.8rem;align-items:flex-start;font-weight:600}
.points li:before{content:"✦";color:var(--accent)}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:2rem;text-align:center}
.stats strong{display:block;font-family:var(--display);font-size:clamp(2.4rem,5vw,4rem);color:var(--accent);line-height:1}
.stats>div>span{font-size:.92rem}.stats strong span{font-size:inherit}
.filters{display:flex;justify-content:center;gap:.6rem;flex-wrap:wrap;margin-bottom:2.5rem}
.filters button{padding:.6rem 1.3rem;border-radius:999px;border:1.5px solid color-mix(in srgb,var(--ink) 20%%,transparent);
background:transparent;color:inherit;font:inherit;font-weight:600;cursor:pointer;transition:all .25s}
.filters button.on,.filters button:hover{background:var(--accent);border-color:var(--accent);color:#fff}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:1.6rem}
.card{background:var(--bg);border-radius:22px;overflow:hidden;border:1px solid color-mix(in srgb,var(--ink) 9%%,transparent);
transition:transform .35s,box-shadow .35s,opacity .35s}
.alt .card{background:var(--bg)}
.card .ph{position:relative;aspect-ratio:4/3;overflow:hidden;background:linear-gradient(135deg,var(--accent),var(--accent2))}
.card .ph img{width:100%%;height:100%%;object-fit:cover}
.card .price{position:absolute;right:14px;bottom:14px;background:var(--bg);color:var(--ink);font-weight:800;
padding:.35rem .9rem;border-radius:999px;font-size:.9rem}
.card .body{padding:1.4rem 1.5rem 1.6rem}
.card h3{font-size:1.3rem;margin-bottom:.4rem}
.card .tag{display:inline-block;margin-top:.9rem;font-size:.75rem;font-weight:700;letter-spacing:.08em;
text-transform:uppercase;color:var(--accent)}
.card.hide{display:none}
.features{display:grid;grid-template-columns:repeat(3,1fr);gap:1.6rem}
.feature{padding:2.2rem;border-radius:22px;background:color-mix(in srgb,var(--on-dark) 6%%,transparent);
border:1px solid color-mix(in srgb,var(--on-dark) 12%%,transparent);transition:transform .35s,background .35s}
.feature:hover{background:color-mix(in srgb,var(--accent) 22%%,transparent)}
.feature .ic{font-size:2.2rem;margin-bottom:1rem}
.feature h3{font-size:1.35rem;margin-bottom:.5rem}
.quotes{display:grid;grid-template-columns:repeat(3,1fr);gap:1.6rem}
.quote{padding:2rem;border-radius:22px;background:var(--bg);border:1px solid color-mix(in srgb,var(--ink) 9%%,transparent)}
.quote .stars{color:var(--accent);letter-spacing:.2em;margin-bottom:1rem}
.quote p{font-style:italic;margin-bottom:1.4rem}
.quote b{display:block}
.quote small{color:var(--muted)}
.plans{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:1.6rem;align-items:stretch}
.plan{padding:2.4rem 2rem;border-radius:24px;background:var(--bg);border:1px solid color-mix(in srgb,var(--ink) 10%%,transparent);
display:flex;flex-direction:column;gap:1rem;position:relative}
.plan.pop{border:2px solid var(--accent);transform:scale(1.03)}
.plan .badge{position:absolute;top:-13px;left:50%%;transform:translateX(-50%%);background:var(--accent);color:#fff;
font-size:.72rem;font-weight:800;letter-spacing:.1em;padding:.3rem .9rem;border-radius:999px}
.plan .amount{font-family:var(--display);font-size:2.6rem}
.plan ul{list-style:none;display:grid;gap:.5rem;flex:1}
.plan li:before{content:"✓ ";color:var(--accent);font-weight:800}
.contact{display:grid;grid-template-columns:1fr 1.1fr;gap:3rem;align-items:start}
.contact h2{font-size:clamp(2rem,4vw,3.2rem);margin-bottom:1rem}
.info{display:grid;gap:1rem;margin-top:2rem}
.info div{display:flex;gap:1rem;align-items:center}
.info i{font-style:normal;width:44px;height:44px;display:grid;place-items:center;border-radius:14px;
background:color-mix(in srgb,var(--accent) 18%%,transparent)}
form{display:grid;gap:1rem;padding:2.2rem;border-radius:24px;background:var(--bg);
border:1px solid color-mix(in srgb,var(--ink) 10%%,transparent);box-shadow:0 30px 60px -35px rgba(0,0,0,.35)}
label{font-size:.85rem;font-weight:700}
input,textarea,select{width:100%%;padding:.95rem 1.1rem;border-radius:14px;font:inherit;color:inherit;
border:1.5px solid color-mix(in srgb,var(--ink) 15%%,transparent);background:transparent;transition:border .2s}
input:focus,textarea:focus{outline:none;border-color:var(--accent)}
.thanks{display:none;padding:1rem;border-radius:14px;background:color-mix(in srgb,var(--accent) 15%%,transparent);font-weight:700}
footer{background:var(--dark);color:var(--on-dark);padding:4rem 0 2rem}
footer .cols{display:grid;grid-template-columns:2fr 1fr 1fr;gap:2rem;margin-bottom:3rem}
footer a{display:block;opacity:.75;margin:.35rem 0}
footer a:hover{opacity:1;color:var(--accent)}
footer .base{border-top:1px solid color-mix(in srgb,var(--on-dark) 15%%,transparent);padding-top:1.5rem;
font-size:.85rem;opacity:.65;display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap}
@media (max-width:900px){.about,.contact{grid-template-columns:1fr}.grid,.features,.quotes{grid-template-columns:1fr 1fr}
.stats{grid-template-columns:1fr 1fr}footer .cols{grid-template-columns:1fr}}
@media (max-width:640px){.links{display:none;position:absolute;top:100%%;left:0;right:0;flex-direction:column;
padding:1.5rem 4vw;background:var(--bg)}.links.open{display:flex}.burger{display:block}
.grid,.features,.quotes{grid-template-columns:1fr}.about .pics .small{display:none}}
"""

SCRIPT = """
<script>
document.querySelector('.burger')?.addEventListener('click',()=>document.querySelector('.links').classList.toggle('open'));
document.querySelectorAll('.links a').forEach(a=>a.addEventListener('click',()=>document.querySelector('.links').classList.remove('open')));
document.querySelectorAll('.filters button').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('.filters button').forEach(x=>x.classList.toggle('on',x===b));
  document.querySelectorAll('.grid .card').forEach(c=>c.classList.toggle('hide',b.dataset.f!=='all'&&c.dataset.f!==b.dataset.f));
}));
document.querySelector('form')?.addEventListener('submit',e=>{e.preventDefault();
  const t=document.querySelector('.thanks');t.style.display='block';e.target.reset();});
document.querySelectorAll('img').forEach(i=>{i.dataset.reoSwapped=1;
  i.addEventListener('error',()=>{i.style.visibility='hidden';});});
</script>
"""


_CELEBRATE = """
<canvas id="confetti" style="position:fixed;inset:0;pointer-events:none;z-index:9998"></canvas>
<script>
(() => {
  const cv = document.getElementById('confetti'), x = cv.getContext('2d');
  const css = getComputedStyle(document.documentElement);
  const colours = [css.getPropertyValue('--accent'), css.getPropertyValue('--accent2'), '#ffd166', '#06d6a0', '#118ab2'];
  let bits = [];
  const size = () => { cv.width = innerWidth; cv.height = innerHeight; }; size(); addEventListener('resize', size);
  window.reoConfetti = (n = 160) => { if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    for (let i = 0; i < n; i++) bits.push({x: innerWidth / 2 + (Math.random() - .5) * 300, y: innerHeight * .35,
      vx: (Math.random() - .5) * 16, vy: Math.random() * -14 - 4, r: Math.random() * 6 + 4, a: Math.random() * 6,
      c: colours[i % colours.length].trim() || '#ff3d8b', life: 0}); if (bits.length === n) tick(); };
  function tick() { x.clearRect(0, 0, cv.width, cv.height);
    bits.forEach(b => { b.vy += .35; b.vx *= .99; b.x += b.vx; b.y += b.vy; b.a += .2; b.life++;
      x.save(); x.translate(b.x, b.y); x.rotate(b.a); x.fillStyle = b.c; x.fillRect(-b.r / 2, -b.r / 4, b.r, b.r / 2); x.restore(); });
    bits = bits.filter(b => b.y < innerHeight + 40 && b.life < 400); if (bits.length) requestAnimationFrame(tick);
    else x.clearRect(0, 0, cv.width, cv.height); }
  setTimeout(() => reoConfetti(), 1400);
  const wall = document.getElementById('wall'), key = 'reo-wishes-' + location.pathname;
  const add = (w, fresh) => { const d = document.createElement('div'); d.className = 'quote';
    d.innerHTML = '<div class="stars">💌</div><p></p><b></b><small>just now</small>';
    d.querySelector('p').textContent = '“' + w.text + '”'; d.querySelector('b').textContent = w.name;
    if (!fresh) d.querySelector('small').textContent = new Date(w.at).toLocaleDateString();
    wall.prepend(d); };
  JSON.parse(localStorage.getItem(key) || '[]').forEach(w => add(w));
  document.getElementById('wish')?.addEventListener('submit', e => { e.preventDefault(); e.stopImmediatePropagation();
    const w = {name: document.getElementById('wname').value.trim(), text: document.getElementById('wtext').value.trim(),
      at: Date.now()}; if (!w.name || !w.text) return;
    const all = JSON.parse(localStorage.getItem(key) || '[]'); all.push(w); localStorage.setItem(key, JSON.stringify(all));
    add(w, true); e.target.reset(); e.target.querySelector('.thanks').style.display = 'block';
    wall.scrollIntoView({behavior: 'smooth', block: 'center'}); reoConfetti(220); }, true);
})();
</script>
"""


def render_site(content: dict[str, Any], request: str) -> str:
    """A complete, themed page from the brain's words. Anything missing is filled in so the page is always whole."""
    c = content if isinstance(content, dict) else {}
    theme = THEMES[theme_for(f"{request} {c.get('kind', '')}")]
    name = _s(c.get("name"), _name_from(request) or "Studio", 60)
    kind = _s(c.get("kind"), "")
    pool = photos_for(f"{request} {c.get('kind', '')} {c.get('photo_words', '')} {c.get('name', '')}",
                      theme_for(f"{request} {c.get('kind', '')}"))
    headline = _s(c.get("headline"), f"Welcome to {html.unescape(name)}", 90)
    subline = _s(c.get("subline"), f"{html.unescape(name)} — made with care, for you.", 220)
    cta = _s(c.get("cta"), "Get in touch", 30)
    about = c.get("about") if isinstance(c.get("about"), dict) else {}
    stats = _dicts(c.get("stats"), 4)
    items = _dicts(c.get("items"), 9)
    features = _dicts(c.get("features"), 3)
    named = {str(i.get("name", "")).strip().lower() for i in items}
    if features and sum(str(f.get("title", "")).strip().lower() in named for f in features) >= 2:
        features = []  # the brain only repeated the items: a copy adds nothing
    quotes = _dicts(c.get("testimonials"), 3)
    plans = _dicts(c.get("plans"), 3)
    contact = c.get("contact") if isinstance(c.get("contact"), dict) else {}
    first, _, rest = html.unescape(name).partition(" ")
    logo = f"{html.escape(first)}<span>{(' ' + html.escape(rest)) if rest else '.'}</span>"
    fonts = "&".join(f"family={quote(f)}:wght@400;500;600;700;800" if f not in ("Archivo Black",) else f"family={quote(f)}"
                     for f in dict.fromkeys((theme["display"], theme["body"])))
    personal = is_personal(f"{request} {c.get('occasion', '')}")
    if personal:
        stats, plans, contact = [], [], {}  # a celebration has no prices, customers or opening hours
        cta = _s(c.get("cta"), "Leave a wish", 30)
    links = ([("about", "About"), ("items", "Memories"), ("reviews", "Wishes"), ("contact", cta)] if personal else
             [("about", "About"), ("items", _s(c.get("items_title"), "What we offer", 30).split()[-1].capitalize()
                                   if items else "Offer"), ("reviews", "Reviews"), ("contact", "Contact")])
    details = c.get("details") if isinstance(c.get("details"), dict) else {}

    out: list[str] = [
        "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1.0'>",
        f"<title>{name}{(' — ' + kind) if kind else ''}</title>",
        f"<link rel='preconnect' href='https://fonts.googleapis.com'>"
        f"<link href='https://fonts.googleapis.com/css2?{fonts}&display=swap' rel='stylesheet'>",
        f"<style>{CSS % theme}</style></head><body>",
        f"<nav><div class='wrap'><a class='logo' href='#top'>{logo}</a><div class='links'>"
        + "".join(f"<a href='#{i}'>{t}</a>" for i, t in links)
        + f"</div><a class='btn' href='#contact'>{cta}</a><button class='burger' aria-label='Menu'>☰</button></div></nav>",
        f"<header class='hero' id='top'><div class='bgimg'><img src='{_photo(pool, 0, 1920, 1200)}' alt='{name}'></div>"
        f"<div class='blob a'></div><div class='blob b'></div><div class='wrap'>"
        f"<span class='eyebrow'>{_s(c.get('tagline'), kind or 'Welcome', 50)}</span>"
        f"<h1 class='hero-title'>{headline}</h1><p>{subline}</p><div class='row'>"
        f"<a class='btn' href='#contact'>{cta}</a><a class='btn ghost' href='#items'>Explore</a></div></div>"
        f"<div class='scroll-hint'></div></header>",
    ]
    points = [p for p in _list(about.get("points")) if isinstance(p, str)][:4]
    out.append(
        f"<section id='about'><div class='wrap about'><div class='pics'>"
        f"<img src='{_photo(pool, 1, 900, 1100)}' alt='Inside {name}'>"
        f"<img class='small' src='{_photo(pool, 2, 600, 600)}' alt='{name} detail'></div><div>"
        f"<span class='eyebrow'>{'All about them' if personal else 'Our story'}</span><h2>{_s(about.get('title'), 'Made with heart', 80)}</h2>"
        f"<p class='muted'>{_s(about.get('text'), subline, 700)}</p>"
        + (("<ul class='points'>" + "".join(f"<li>{_s(p, '', 120)}</li>" for p in points) + "</ul>") if points else "")
        + "</div></div></section>")
    if stats:
        cells: list[str] = []
        for st in stats:
            value = re.sub(r"[^\d.]", "", str(st.get("value", "")))
            if not value or not _s(st.get("label"), "", 60):
                continue
            cells.append(f"<div><strong><span data-count='{value}'>0</span>{_s(st.get('suffix'), '', 4)}</strong>"
                         f"<span>{_s(st.get('label'), '', 60)}</span></div>")
        if len(cells) >= 2:
            out.append(f"<section class='dark' style='padding:4.5rem 0'><div class='wrap stats' "
                       f"style='grid-template-columns:repeat({len(cells)},1fr)'>{''.join(cells)}</div></section>")
    facts = [(ic, _s(details.get(k), "", 80)) for ic, k in (("📅", "date"), ("🕒", "time"), ("📍", "venue"))]
    facts = [(ic, v) for ic, v in facts if v and not re.search(r"unknown|n/?a|tbd|^-+$", v, re.I)]
    if personal and facts:
        out.append("<section class='dark' style='padding:4rem 0'><div class='wrap stats' "
                   f"style='grid-template-columns:repeat({len(facts)},1fr)'>"
                   + "".join(f"<div><strong style='font-size:2rem'>{ic}</strong><span>{v}</span></div>" for ic, v in facts)
                   + "</div></section>")
    if items:
        tags = list(dict.fromkeys(_s(i.get("tag"), "", 30) for i in items if _s(i.get("tag"), "", 30)))[:4]
        # Filters only help when items share tags; a tag per item (a small model's habit) is just noise.
        useful = 1 < len(tags) < len([i for i in items if _s(i.get("tag"), "", 30)])
        filters = ("<div class='filters'><button class='on' data-f='all'>All</button>"
                   + "".join(f"<button data-f='{t}'>{t}</button>" for t in tags) + "</div>") if useful else ""
        cards = []
        for n, it in enumerate(items):
            price = _s(it.get("price"), "", 20)
            tag = _s(it.get("tag"), "", 30)
            if tag and tag.replace("-", " ").lower() == _s(it.get("name"), "", 60).lower():
                tag = ""  # a tag that only repeats the name
            cards.append(
                f"<article class='card' data-f='{tag}'><div class='ph'>"
                f"<img src='{_photo(pool, 3 + n)}' "
                f"alt='{_s(it.get('name'), 'Item', 60)}' loading='lazy'>"
                + (f"<span class='price'>{price}</span>" if price else "")
                + f"</div><div class='body'><h3>{_s(it.get('name'), 'Signature', 60)}</h3>"
                f"<p class='muted'>{_s(it.get('text'), '', 200)}</p>"
                + (f"<span class='tag'>{tag}</span>" if tag else "") + "</div></article>")
        out.append(f"<section id='items' class='alt'><div class='wrap'><div class='head'><span class='eyebrow'>"
                   f"{name}</span><h2>{_s(c.get('items_title'), 'What we offer', 60)}</h2></div>{filters}"
                   f"<div class='grid'>{''.join(cards)}</div></div></section>")
    if features:
        out.append(
            f"<section class='dark'><div class='wrap'><div class='head'><span class='eyebrow'>"
            f"{'With love' if personal else 'Why us'}</span>"
            f"<h2>{_s(c.get('features_title'), 'Why people love us', 60)}</h2></div><div class='features'>"
            + "".join(f"<div class='feature'><div class='ic'>{_icon(f.get('icon'), str(f.get('title', '')))}</div>"
                      f"<h3>{_s(f.get('title'), '', 60)}</h3><p class='muted'>{_s(f.get('text'), '', 200)}</p></div>"
                      for f in features) + "</div></div></section>")
    if quotes:
        out.append(
            "<section id='reviews'><div class='wrap'><div class='head'><span class='eyebrow'>Kind words</span>"
            f"<h2>{'Wishes from friends' if personal else 'What people say'}</h2></div><div class='quotes' id='wall'>"
            + "".join(f"<div class='quote'><div class='stars'>{'💌' if personal else '★★★★★'}</div>"
                      f"<p>“{_s(q.get('quote'), '', 300)}”</p>"
                      f"<b>{_s(q.get('name'), '', 50)}</b><small>{_s(q.get('role'), '', 60)}</small></div>"
                      for q in quotes) + "</div></div></section>")
    if plans:
        cells = []
        for p in plans:
            pop = bool(p.get("popular"))
            feats = "".join(f"<li>{_s(f, '', 80)}</li>" for f in _list(p.get("features"))[:6] if isinstance(f, str))
            cells.append(f"<div class='plan{' pop' if pop else ''}'>" + ("<span class='badge'>MOST POPULAR</span>" if pop else "")
                         + f"<h3>{_s(p.get('name'), '', 40)}</h3><div><span class='amount'>{_s(p.get('price'), '', 20)}"
                         f"</span> <span class='muted'>{_s(p.get('period'), '', 20)}</span></div><ul>{feats}</ul>"
                         f"<a class='btn{'' if pop else ' ghost'}' href='#contact'>Choose</a></div>")
        out.append("<section class='alt'><div class='wrap'><div class='head'><span class='eyebrow'>Pricing</span>"
                   f"<h2>Pick what suits you</h2></div><div class='plans'>{''.join(cells)}</div></div></section>")
    if personal:
        plain = html.unescape(name)
        who = html.escape(plain if re.search(r"\s(?:and|&)\s", plain) else plain.split(" ")[0])
        if not quotes:  # the wall needs somewhere for new wishes to appear
            out.append("<section id='reviews'><div class='wrap'><div class='head'><span class='eyebrow'>Kind words</span>"
                       "<h2>Wishes from friends</h2></div><div class='quotes' id='wall'></div></div></section>")
        out.append(
            f"<section id='contact' class='alt'><div class='wrap contact'><div><span class='eyebrow'>{cta}</span>"
            f"<h2>Send {who} some love</h2><p class='muted'>Write a wish and it appears on the wall above, "
            "with a little celebration.</p></div><form id='wish'><label>Your name<input id='wname' required "
            "placeholder='Your name'></label><label>Your wish<textarea id='wtext' rows='4' required "
            f"placeholder='Happy days ahead, {who}!'></textarea></label><button class='btn' type='submit'>{cta}</button>"
            "<div class='thanks'>Your wish is on the wall! 🎉</div></form></div></section>")
        out.append(f"<footer><div class='wrap'><div class='base'><span>Made with love for {name}</span>"
                   "<span>Made with Reo</span></div></div></footer>")
        out.append(SCRIPT + _CELEBRATE + "</body></html>")
        return "".join(out)
    info = [("📍", contact.get("address")), ("📞", contact.get("phone")), ("✉️", contact.get("email")),
            ("🕒", contact.get("hours"))]
    out.append(
        "<section id='contact'><div class='wrap contact'><div><span class='eyebrow'>Say hello</span>"
        f"<h2>Let's make it happen</h2><p class='muted'>{subline}</p><div class='info'>"
        + "".join(f"<div><i>{ic}</i><span>{_s(v, '', 120)}</span></div>" for ic, v in info if _s(v, '', 120))
        + "</div></div><form><label>Your name<input required placeholder='Your full name'></label>"
        "<label>Email<input type='email' required placeholder='you@example.com'></label>"
        "<label>Message<textarea rows='4' placeholder='How can we help?'></textarea></label>"
        f"<button class='btn' type='submit'>{cta}</button>"
        "<div class='thanks'>Thank you! We'll be in touch very soon.</div></form></div></section>")
    out.append(
        f"<footer><div class='wrap'><div class='cols'><div><div class='logo'>{logo}</div>"
        f"<p class='muted' style='margin-top:1rem;max-width:38ch'>{subline}</p></div><div><b>Explore</b>"
        + "".join(f"<a href='#{i}'>{t}</a>" for i, t in links) + "</div><div><b>Visit</b>"
        + "".join(f"<a>{_s(v, '', 80)}</a>" for v in (contact.get("address"), contact.get("hours")) if _s(v, '', 80))
        + f"</div></div><div class='base'><span>© {name}</span><span>Made with Reo</span></div></div></footer>")
    out.append(SCRIPT + "</body></html>")
    return "".join(out)


APP_CSS = """
*{box-sizing:border-box}
:root{--bg:%(bg)s;--bg2:%(bg2)s;--ink:%(ink)s;--muted:%(muted)s;--accent:%(accent)s;--accent2:%(accent2)s}
body{margin:0;min-height:100vh;font-family:'%(body)s',system-ui,sans-serif;color:var(--ink);
background:radial-gradient(1200px 600px at 10%% -10%%,color-mix(in srgb,var(--accent) 35%%,transparent),transparent),
radial-gradient(900px 500px at 110%% 10%%,color-mix(in srgb,var(--accent2) 30%%,transparent),transparent),var(--bg)}
.top{text-align:center;padding:4.5rem 1rem 2rem}
.top h1{font-family:'%(display)s',serif;font-weight:%(weight)s;font-size:clamp(2.4rem,6vw,4.4rem);margin:0 0 .6rem;
letter-spacing:-.02em;background:linear-gradient(90deg,var(--ink),var(--accent));-webkit-background-clip:text;
background-clip:text;color:transparent}
.top p{color:var(--muted);margin:0}
.frame{width:min(760px,94vw);margin:0 auto 4rem;padding:clamp(1.4rem,4vw,2.6rem);border-radius:28px;
background:color-mix(in srgb,var(--bg) 82%%,transparent);backdrop-filter:blur(16px);
border:1px solid color-mix(in srgb,var(--ink) 10%%,transparent);box-shadow:0 40px 90px -40px rgba(0,0,0,.45)}
#app button{padding:.75rem 1.3rem;border-radius:14px;border:0;background:var(--accent);color:#fff;font:inherit;
font-weight:700;cursor:pointer;transition:transform .2s,box-shadow .2s}
#app button:hover{box-shadow:0 12px 28px -10px var(--accent)}
#app input,#app select,#app textarea{padding:.8rem 1rem;border-radius:14px;font:inherit;color:inherit;background:transparent;
border:1.5px solid color-mix(in srgb,var(--ink) 18%%,transparent)}
#app input:focus{outline:none;border-color:var(--accent)}
#app ul{list-style:none;padding:0}
#app li{padding:.85rem 1rem;margin:.5rem 0;border-radius:14px;background:color-mix(in srgb,var(--ink) 5%%,transparent);
animation:pop .35s cubic-bezier(.2,.7,.2,1)}
#app canvas{max-width:100%%;border-radius:18px;background:color-mix(in srgb,var(--ink) 6%%,transparent)}
@keyframes pop{from{opacity:0;transform:translateY(8px) scale(.98)}}
footer{text-align:center;color:var(--muted);padding:0 0 2.5rem;font-size:.85rem}
"""


def extract_app(text: str) -> str | None:
    """The app's own HTML (its #app element, style and script) from a model's reply."""
    text = (text or "").strip()
    fence = re.search(r"```(?:html)?\s*(.*?)```", text, re.S | re.I)
    if fence:
        text = fence.group(1)
    body = re.search(r"<body[^>]*>(.*)</body>", text, re.S | re.I)
    head_styles = "".join(re.findall(r"<style[^>]*>.*?</style>", text.split("<body")[0], re.S | re.I)) if body else ""
    text = head_styles + body.group(1) if body else text
    return text if "<script" in text.lower() and len(text) > 200 else None


def wrap_app(app_html: str, request: str, title: str = "") -> str:
    theme = THEMES[theme_for(request) if theme_for(request) != "fresh" else "dark"]
    name = html.escape(title or _name_from(request) or re.sub(r"^(?:please\s+)?(?:make|build|create|code|design)\s+"
                                                             r"(?:me\s+)?(?:a|an)\s+", "", request.strip(),
                                                             flags=re.I).split(" as ")[0].strip().capitalize()[:50])
    fonts = "&".join(f"family={quote(f)}:wght@400;600;700;800" for f in dict.fromkeys((theme["display"], theme["body"])))
    # Scripts run after the app's markup exists (a local model put its script first and it broke), and the app's
    # own rules for the whole page are dropped so they cannot undo the theme.
    scripts = re.findall(r"<script\b[^>]*>.*?</script>", app_html, re.S | re.I)
    app_html = re.sub(r"<script\b[^>]*>.*?</script>", "", app_html, flags=re.S | re.I)
    app_html = re.sub(r"(?<![\w#.-])(?:html|body|\*)\s*\{[^}]*\}", "", app_html)
    if 'id="app"' not in app_html and "id='app'" not in app_html:
        app_html = f"<div id='app'>{app_html}</div>"
    app_html += "".join(scripts)
    return ("<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1.0'>"
            f"<title>{name}</title><link href='https://fonts.googleapis.com/css2?{fonts}&display=swap' rel='stylesheet'>"
            f"<style>{APP_CSS % theme}</style></head><body><header class='top'><h1 class='hero-title'>{name}</h1>"
            "<p>Made for you by Reo</p></header><main class='frame'>" + app_html +
            "</main><footer>Your progress is saved in this browser.</footer></body></html>")


# -- pages about a well-known subject -----------------------------------------------------------------
# "a site about Enzo Ferrari and his cars": not a business and not a celebration. It gets a story, the real
# numbers, a timeline and the famous things, with real facts and photos from Wikipedia (see tools/wiki.py), and
# none of a shop's parts: no reviews, prices, contact form or made-up address.

TOPIC_PROMPT = """You write the words for an information page about a well-known subject. Reply with ONE JSON
object only, no other text. Use only facts you are sure are true, and the facts given with the request; leave a
field out rather than guess. Never invent quotes, reviews, prices, addresses, phone numbers or emails. Keys:
{"name": "the subject, e.g. Enzo Ferrari", "kind": "what it is in a few words, e.g. founder of Ferrari",
 "tagline": "3-5 word label", "headline": "striking 4-8 word headline", "subline": "one sentence",
 "cta": "main button text, e.g. Explore the cars",
 "about": {"title": "...", "text": "3-4 sentences of true facts", "points": ["true fact", "true fact", "true fact"]},
 "stats": [{"value": "16", "suffix": "", "label": "e.g. Constructors' titles"}, up to 4, only real numbers],
 "timeline": [{"year": "1898", "text": "what happened"}, 5 to 8 of these, in order],
 "items_title": "e.g. Legendary cars", "items": [{"name": "exact name, e.g. Ferrari 250 GTO",
   "text": "one true line", "tag": "e.g. classic / modern"}, 6 of these, real and well known],
 "features_title": "e.g. What makes Ferrari special", "features": [{"icon": "one emoji", "title": "...",
   "text": "one line"}, 3 of these]}"""

_TOPIC_RE = re.compile(
    r"\b(?:about|based\s+on|on\s+the\s+(?:life|history)\s+of|tribute\s+to|history\s+of|all\s+about|dedicated\s+to|"
    r"information\s+(?:about|on)|biography\s+of|story\s+of|fan\s+(?:site|page)\s+(?:for|of|about)|learn\s+about)\s+"
    r"(?:the\s+)?(?!(?:my|our|me|us|your|his|her|their|this|that|it|how|what|why)\b)(?!an?\s)"
    r"([A-Za-z0-9][\w'&.-]*(?:\s+[\w'&.-]+){0,5}?)"
    r"(?=\s+(?:as|and|with|for|that|who|which|because|since|where|in|to|so|or|but|,)\b|[,.;!?]|$)", re.I)


def topic_subject(request: str) -> str:
    """The well-known subject of a page about someone or something ("Enzo Ferrari"), or ""."""
    m = _TOPIC_RE.search(request or "")
    if not m:
        return ""
    words = m.group(1).strip(" '")
    words = re.sub(r"^(?:(?:the\s+)?(?:history|life|story|biography)\s+of\s+)?(?:the\s+)?", "", words, flags=re.I)
    if re.search(r"\b(?:shop|store|business|company|clinic|studio|salon|restaurant|caf[eé]|bakery|startup)\b", words,
                 re.I):
        return ""  # "a site about our bakery" is a business page
    small = {"of", "the", "and", "in", "on", "de", "da", "von", "van"}
    return " ".join(w if any(ch.isupper() for ch in w) else (w if i and w in small else w.capitalize())
                    for i, w in enumerate(words.split()))


def is_topic(request: str) -> bool:
    return bool(topic_subject(request))


_TOPIC_CSS = """
.timeline{position:relative;max-width:820px;margin:0 auto;padding-left:2.2rem}
.timeline:before{content:'';position:absolute;left:.55rem;top:.4rem;bottom:.4rem;width:2px;
  background:linear-gradient(var(--accent),var(--accent2))}
.timeline .step{position:relative;margin-bottom:1.8rem}
.timeline .step:before{content:'';position:absolute;left:-2.05rem;top:.35rem;width:14px;height:14px;border-radius:50%;
  background:var(--accent);box-shadow:0 0 0 5px color-mix(in srgb,var(--accent) 25%,transparent)}
.timeline b{font-family:var(--display);font-size:1.5rem;color:var(--accent);display:block;line-height:1.1}
.source{font-size:.8rem;opacity:.7}.source a{color:inherit;text-decoration:underline}
"""


def _checked(value: str, facts: str, suffix: str = "") -> bool:
    """The year or number appears in the Wikipedia article ("34k" is checked as 34,xxx)."""
    digits = re.sub(r"[^\d.]", "", value or "").rstrip(".")
    if not digits:
        return False
    if suffix.strip().lower() in ("k", "k+", "m", "m+"):
        return bool(re.search(rf"\b{re.escape(digits)}[,.]?\d{{3}}", facts) or
                    re.search(rf"\b{re.escape(digits)}\s*(?:thousand|million)", facts, re.I))
    plain = digits.split(".")[0]
    grouped = f"{int(plain):,}" if plain.isdigit() else plain
    if plain.isdigit() and int(plain) < len(_NUMBER_WORDS) and re.search(rf"\b{_NUMBER_WORDS[int(plain)]}\b", facts, re.I):
        return True  # "nine World Drivers' Championships"
    return bool(re.search(rf"(?<![\d,.]){re.escape(plain)}(?![\d,])", facts)
                or re.search(rf"(?<![\d,.]){re.escape(grouped)}(?![\d])", facts))


_NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
                 "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty")


def render_topic(content: dict[str, Any], request: str) -> str:
    """An information page about a well-known subject, from the brain's words and Wikipedia's photos."""
    c = content if isinstance(content, dict) else {}
    photos = c.get("_photos") if isinstance(c.get("_photos"), dict) else {}
    subject_photo = str(photos.get("subject") or "")
    item_photos = [str(p or "") for p in _list(photos.get("items"))]
    item_text = [str(t or "") for t in _list(c.get("_item_text"))]
    source = str(c.get("_source") or "")
    key = theme_for(f"{request} {c.get('kind', '')}")
    theme = THEMES[key]
    pool = photos_for(f"{request} {c.get('kind', '')}", key)
    name = _s(c.get("name"), topic_subject(request) or "Our story", 60)
    kind = _s(c.get("kind"), "", 80)
    headline = _s(c.get("headline"), html.unescape(name), 90)
    subline = _s(c.get("subline"), kind or f"The story of {html.unescape(name)}.", 220)
    cta = _s(c.get("cta"), "Explore", 30)
    about = c.get("about") if isinstance(c.get("about"), dict) else {}
    items = _dicts(c.get("items"), 9)
    features = _dicts(c.get("features"), 3)
    facts = str(c.get("_facts") or "")
    steps = [t for t in _dicts(c.get("timeline"), 8) if _s(t.get("text"), "", 10)
             and (not facts or _checked(str(t.get("year", "")), facts))]
    real = [p for p in item_photos if p]

    def pic(n: int, fallback: int, w: int = 1200, h: int = 900) -> str:
        """A real photo when Wikipedia had one, else a themed stock photo."""
        return html.escape(real[n % len(real)]) if real else _photo(pool, fallback, w, h)

    hero = html.escape(real[0]) if real else (html.escape(subject_photo) if subject_photo else _photo(pool, 0, 1920, 1200))
    portrait = html.escape(subject_photo) if subject_photo else pic(1, 1, 900, 1100)
    first, _, rest = html.unescape(name).partition(" ")
    logo = f"{html.escape(first)}<span>{(' ' + html.escape(rest)) if rest else '.'}</span>"
    fonts = "&".join(f"family={quote(f)}:wght@400;500;600;700;800" if f not in ("Archivo Black",) else f"family={quote(f)}"
                     for f in dict.fromkeys((theme["display"], theme["body"])))
    last = _s(c.get("items_title"), "Highlights", 120).split()[-1]
    items_word = "Explore" if last.lower() in html.unescape(name).lower() else last.capitalize()
    links = [("about", "Story")] + ([("timeline", "Timeline")] if steps else []) + \
            ([("items", items_word)] if items else []) + \
            ([("highlights", "Highlights")] if features else [])
    out: list[str] = [
        "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1.0'>",
        f"<title>{name}{(' — ' + kind) if kind else ''}</title>",
        f"<link rel='preconnect' href='https://fonts.googleapis.com'>"
        f"<link href='https://fonts.googleapis.com/css2?{fonts}&display=swap' rel='stylesheet'>",
        f"<style>{CSS % theme}{_TOPIC_CSS}</style></head><body>",
        f"<nav><div class='wrap'><a class='logo' href='#top'>{logo}</a><div class='links'>"
        + "".join(f"<a href='#{i}'>{t}</a>" for i, t in links)
        + f"</div><a class='btn' href='#{'items' if items else 'about'}'>{cta}</a>"
          "<button class='burger' aria-label='Menu'>☰</button></div></nav>",
        f"<header class='hero' id='top'><div class='bgimg'><img src='{hero}' alt='{name}'></div>"
        f"<div class='blob a'></div><div class='blob b'></div><div class='wrap'>"
        f"<span class='eyebrow'>{_s(c.get('tagline'), kind or 'The story', 50)}</span>"
        f"<h1 class='hero-title'>{headline}</h1><p>{subline}</p><div class='row'>"
        f"<a class='btn' href='#{'items' if items else 'about'}'>{cta}</a>"
        f"<a class='btn ghost' href='#about'>Read the story</a></div></div><div class='scroll-hint'></div></header>",
    ]
    points = [p for p in _list(about.get("points")) if isinstance(p, str)
              and (not facts or all(_checked(n, facts) for n in re.findall(r"\d[\d,.]*", p)))][:4]
    story = _s(about.get("text"), subline, 900)
    lead = str(c.get("_lead") or "")
    if lead:
        # Wikipedia's own opening is true; a small brain's retelling of it sometimes is not.
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", lead.strip())
        story = html.escape(" ".join(sentences[:4])[:900])
    out.append(
        f"<section id='about'><div class='wrap about'><div class='pics'><img src='{portrait}' alt='{name}'>"
        + (f"<img class='small' src='{pic(1, 2, 600, 600)}' alt='{name}'>" if len(real) > 1 or not subject_photo else "")
        + f"</div><div><span class='eyebrow'>The story</span><h2>{_s(about.get('title'), html.unescape(name), 80)}</h2>"
        f"<p class='muted'>{story}</p>"
        + (("<ul class='points'>" + "".join(f"<li>{_s(p, '', 140)}</li>" for p in points) + "</ul>") if points else "")
        + "</div></div></section>")
    cells: list[str] = []
    for st in _dicts(c.get("stats"), 4):
        value = re.sub(r"[^\d.]", "", str(st.get("value", "")))
        if re.fullmatch(r"1[5-9]\d\d|20\d\d", value):
            continue  # a year counts up as "1,947": years belong in the timeline
        if facts and not _checked(value, facts, str(st.get("suffix", ""))):
            continue  # a number Wikipedia does not give is left out rather than risk a wrong one
        if value and _s(st.get("label"), "", 60):
            cells.append(f"<div><strong><span data-count='{value}'>0</span>{_s(st.get('suffix'), '', 4)}</strong>"
                         f"<span>{_s(st.get('label'), '', 60)}</span></div>")
    if len(cells) >= 2:
        out.append(f"<section class='dark' style='padding:4.5rem 0'><div class='wrap stats' "
                   f"style='grid-template-columns:repeat({len(cells)},1fr)'>{''.join(cells)}</div></section>")
    if steps:
        out.append("<section id='timeline'><div class='wrap'><div class='head'><span class='eyebrow'>Through the years"
                   f"</span><h2>Timeline</h2></div><div class='timeline'>"
                   + "".join(f"<div class='step'><b>{_s(t.get('year'), '', 12)}</b>"
                             f"<p class='muted'>{_s(t.get('text'), '', 240)}</p></div>" for t in steps)
                   + "</div></div></section>")
    if items:
        tags = list(dict.fromkeys(_s(i.get("tag"), "", 30) for i in items if _s(i.get("tag"), "", 30)))[:4]
        useful = 1 < len(tags) < len([i for i in items if _s(i.get("tag"), "", 30)])
        filters = ("<div class='filters'><button class='on' data-f='all'>All</button>"
                   + "".join(f"<button data-f='{t}'>{t}</button>" for t in tags) + "</div>") if useful else ""
        cards = []
        for n, it in enumerate(items):
            photo = item_photos[n] if n < len(item_photos) and item_photos[n] else ""
            src = html.escape(photo) if photo else _photo(pool, 3 + n)
            tag = _s(it.get("tag"), "", 30)
            known = item_text[n] if n < len(item_text) else ""
            line = html.escape(known) if known else _s(it.get("text"), "", 220)  # Wikipedia's line is checked
            cards.append(f"<article class='card' data-f='{tag}'><div class='ph'><img src='{src}' "
                         f"alt='{_s(it.get('name'), 'Item', 60)}' loading='lazy'></div><div class='body'>"
                         f"<h3>{_s(it.get('name'), '', 60)}</h3><p class='muted'>{line}</p>"
                         + (f"<span class='tag'>{tag}</span>" if tag else "") + "</div></article>")
        out.append(f"<section id='items' class='alt'><div class='wrap'><div class='head'><span class='eyebrow'>"
                   f"{name}</span><h2>{_s(c.get('items_title'), 'Highlights', 60)}</h2></div>{filters}"
                   f"<div class='grid'>{''.join(cards)}</div></div></section>")
    if features:
        out.append(
            f"<section id='highlights' class='dark'><div class='wrap'><div class='head'><span class='eyebrow'>"
            f"Why it matters</span><h2>{_s(c.get('features_title'), 'What makes it special', 60)}</h2></div>"
            "<div class='features'>"
            + "".join(f"<div class='feature'><div class='ic'>{_icon(f.get('icon'), str(f.get('title', '')))}</div>"
                      f"<h3>{_s(f.get('title'), '', 60)}</h3><p class='muted'>{_s(f.get('text'), '', 200)}</p></div>"
                      for f in features) + "</div></div></section>")
    credit = (f"<span class='source'>Facts and photos: <a href='{html.escape(source)}'>Wikipedia</a> "
              "and Wikimedia Commons</span>") if source or real else "<span class='source'>A fan page</span>"
    out.append(f"<footer><div class='wrap'><div class='cols'><div><div class='logo'>{logo}</div>"
               f"<p class='muted' style='margin-top:1rem;max-width:38ch'>{subline}</p></div><div><b>Explore</b>"
               + "".join(f"<a href='#{i}'>{t}</a>" for i, t in links)
               + f"</div><div></div></div><div class='base'>{credit}<span>Made with Reo</span></div></div></footer>")
    out.append(SCRIPT + "</body></html>")
    return "".join(out)
