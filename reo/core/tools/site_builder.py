"""Websites that make people say "wow": a design brief for the brain, a motion kit added to every page, a check.

The brain writes one complete index.html from DESIGN_BRIEF. Reo then adds the motion kit (scroll reveals with a
stagger, an animated hero, cards that tilt and lift, buttons that pull toward the cursor, a reading progress bar,
counters that count up, a nav that tightens on scroll, smooth scrolling), so every site moves, even one written
by a small brain. Broken photos are swapped for working ones. Before the site is shown it is opened in a hidden
browser, and script errors come back so they can be fixed.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from pydantic import Field

from ..policy import Tier, known_folder
from .registry import Args, ToolError, tool

log = logging.getLogger(__name__)

DESIGN_BRIEF = """You are an award-winning web designer and front-end developer. Build ONE complete, stunning,
modern single-page website as a single index.html (all CSS in one <style>, all JS in one <script>). Reply with the
HTML only, starting with <!DOCTYPE html>. No explanations, no markdown fences.

It must make a visitor say "wow". Standards:
- A clear visual identity: a bold palette of 3-5 colours that fits the subject (rich gradients welcome), and a
  Google Fonts pairing: a characterful display font for headings (e.g. Playfair Display, Syne, Space Grotesk,
  Clash Display-like, Fraunces, Poppins 800) and a clean body font (Inter, DM Sans, Manrope).
- Contrast: text over a photo is white or near-white on a dark overlay (a gradient on top of the photo), never
  dark text on a dark photo. All text must be easy to read.
- Huge, confident typography: the hero headline 56-96px on desktop, tight letter spacing, short punchy copy.
  Size headings with clamp() so the longest word always fits its column: text must never overflow, be cut off,
  or run under an image. Keep the headline as plain text in one element (no per-letter spans).
- A full-height hero (100vh) with headline, sub-line, one or two call-to-action buttons and a strong visual
  (a large photo, layered shapes, or a gradient mesh). Give the main hero headline the class "hero-title".
- Then at least 5 rich sections that fit the subject, e.g. features or services in cards, a gallery or menu,
  an about/story block with a photo, stats with big numbers (put the number in <span data-count="250">0</span>),
  testimonials, a pricing or CTA band, a contact form that works (shows a thank-you message), and a footer.
- Real, specific, believable content for the subject: real names, items, prices, dates, quotes. Never lorem ipsum.
- Photos: https://images.unsplash.com/photo-<real id>?auto=format&fit=crop&w=1600&q=80 with descriptive alt text
  (alt matters: it is used to find a replacement if a photo fails).
- Layout: CSS grid/flex, generous whitespace, rounded corners, soft layered shadows, glassy sticky nav
  (backdrop-filter), sections with alternating backgrounds. Fully responsive down to 375px, with a working
  mobile menu.
- Motion of your own: hover states on every card, button and link; CSS transitions; at least one CSS @keyframes
  animation in the hero (floating shapes, gradient shift, or a subtle zoom on the photo).
- Everything interactive must work: nav links scroll to sections, filters filter, tabs switch, forms respond.
If the request is for an app, tool or game (a to-do list, calculator, quiz, tracker, snake game, timer...), make
that thing the centrepiece, fully working and delightful to use (keyboard support, saved state in localStorage,
sound-free feedback animations, a score or progress where it fits), with the same visual polish; a short hero
and a footer are enough around it.
Do not add scroll-reveal JavaScript or a progress bar: Reo adds its own motion kit to the page.
"""

MOTION_CSS = r"""
<style id="reo-motion">
html{scroll-behavior:smooth}
#reo-progress{position:fixed;top:0;left:0;height:3px;width:0;z-index:9999;pointer-events:none;
  background:linear-gradient(90deg,var(--reo-a,#7c5cff),var(--reo-b,#ff5c8a));box-shadow:0 0 12px var(--reo-a,#7c5cff)}
.reo-reveal{opacity:0;transform:translateY(42px) scale(.98);filter:blur(6px);
  transition:opacity .9s cubic-bezier(.2,.7,.2,1),transform .9s cubic-bezier(.2,.7,.2,1),filter .9s ease;
  transition-delay:var(--reo-delay,0s);will-change:opacity,transform}
.reo-reveal.reo-in{opacity:1;transform:none;filter:none}
.reo-img-reveal{clip-path:inset(12% 12% 12% 12% round 18px);transition:clip-path 1.2s cubic-bezier(.2,.7,.2,1),
  opacity .9s ease,transform 1.2s cubic-bezier(.2,.7,.2,1)}
.reo-img-reveal.reo-in{clip-path:inset(0 0 0 0 round 0)}
.reo-title-in{animation:reo-title 1.3s cubic-bezier(.2,.7,.2,1) .35s both}
@keyframes reo-title{from{opacity:0;transform:translateY(.35em);filter:blur(14px);letter-spacing:.06em}
  to{opacity:1;transform:none;filter:none}}
.reo-hero-rest{animation:reo-rest 1s cubic-bezier(.2,.7,.2,1) both;animation-delay:calc(.75s + var(--i)*.12s)}
@keyframes reo-rest{from{opacity:0;transform:translateY(24px)}to{opacity:1;transform:none}}
.reo-tilt{transition:transform .35s cubic-bezier(.2,.7,.2,1),box-shadow .35s ease;transform-style:preserve-3d}
.reo-tilt:hover{box-shadow:0 30px 60px -20px rgba(0,0,0,.35)}
.reo-magnet{transition:transform .25s cubic-bezier(.2,.7,.2,1)}
.reo-zoom{overflow:hidden}
.reo-zoom img{transition:transform 1.1s cubic-bezier(.2,.7,.2,1)}
.reo-zoom:hover img{transform:scale(1.07)}
.reo-nav-scrolled{box-shadow:0 10px 30px -12px rgba(0,0,0,.25)!important;padding-top:.45rem!important;
  padding-bottom:.45rem!important;transition:all .35s ease}
#reo-glow{position:absolute;inset:0;pointer-events:none;z-index:0;opacity:.55;
  background:radial-gradient(600px circle at var(--x,50%) var(--y,40%),rgba(255,255,255,.18),transparent 45%)}
#reo-intro{position:fixed;inset:0;z-index:10000;background:var(--reo-bg,#0d0d12);pointer-events:none;
  animation:reo-intro .9s cubic-bezier(.7,0,.2,1) .15s forwards}
@keyframes reo-intro{to{transform:translateY(-100%)}}
@media (prefers-reduced-motion:reduce){.reo-reveal,.reo-img-reveal,.reo-x{opacity:1!important;
  transform:none!important;filter:none!important;clip-path:none!important;animation:none!important}
  #reo-intro{display:none}html{scroll-behavior:auto}}
</style>
"""

MOTION_JS = r"""
<script id="reo-motion-js">
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const css = getComputedStyle(document.body);
  // Pick up the page's own accent colours for the progress bar.
  const accent = [...document.querySelectorAll('a,button,.btn,h1')].map(e => getComputedStyle(e))
    .map(s => s.backgroundColor !== 'rgba(0, 0, 0, 0)' ? s.backgroundColor : s.color)
    .find(c => c && !/^rgba?\((0, 0, 0|255, 255, 255)/.test(c));
  if (accent) document.documentElement.style.setProperty('--reo-a', accent);
  document.documentElement.style.setProperty('--reo-bg', css.backgroundColor === 'rgba(0, 0, 0, 0)' ? '#0d0d12' : css.backgroundColor);

  // Intro curtain and reading progress.
  if (!reduce) { const c = document.createElement('div'); c.id = 'reo-intro'; document.body.appendChild(c);
    setTimeout(() => c.remove(), 1300); }
  const bar = document.createElement('div'); bar.id = 'reo-progress'; document.body.appendChild(bar);
  const nav = document.querySelector('nav, header');
  const onScroll = () => {
    const h = document.documentElement.scrollHeight - innerHeight;
    bar.style.width = (h > 0 ? scrollY / h * 100 : 0) + '%';
    if (nav) nav.classList.toggle('reo-nav-scrolled', scrollY > 40);
  };
  addEventListener('scroll', onScroll, {passive: true}); onScroll();

  // Hero headline sharpens into place, then the lines and buttons under it rise in turn. The title is animated
  // as a whole: splitting it into words breaks gradient text and custom layouts.
  const title = document.querySelector('.hero-title') || document.querySelector('h1');
  if (title && !reduce) {
    title.classList.add('reo-title-in');
    const box = title.parentElement;
    if (box) [...box.children].filter(e => e !== title && !e.contains(title)).slice(0, 5)
      .forEach((e, i) => { e.classList.add('reo-hero-rest'); e.style.setProperty('--i', i); });
  }

  // Scroll reveals, staggered within each group.
  const groups = document.querySelectorAll('section, footer, main > *, .container, .grid');
  const picked = new Set();
  groups.forEach(g => {
    const kids = [...g.querySelectorAll(':scope > *, :scope > * > *')]
      .filter(e => !e.closest('nav') && !e.closest('header') && e !== title && !title?.contains(e) && e.offsetHeight > 20);
    kids.slice(0, 24).forEach((e, i) => {
      if (picked.has(e) || [...picked].some(p => p.contains(e))) return;
      picked.add(e);
      e.classList.add(e.tagName === 'IMG' ? 'reo-img-reveal' : 'reo-reveal');
      e.classList.add('reo-reveal');
      e.style.setProperty('--reo-delay', (i % 6) * 0.09 + 's');
    });
  });
  if (!reduce && 'IntersectionObserver' in window) {
    const io = new IntersectionObserver(es => es.forEach(en => {
      if (en.isIntersecting) { en.target.classList.add('reo-in'); io.unobserve(en.target); }
    }), {threshold: 0.12, rootMargin: '0px 0px -40px 0px'});
    picked.forEach(e => io.observe(e));
  } else picked.forEach(e => e.classList.add('reo-in'));
  // Anything already on screen shows at once.
  setTimeout(() => picked.forEach(e => { if (e.getBoundingClientRect().top < innerHeight) e.classList.add('reo-in'); }), 250);

  // Cards tilt toward the mouse; photos zoom gently.
  const cards = document.querySelectorAll('.card, article, [class*="card"], [class*="item"], [class*="feature"], [class*="tile"]');
  cards.forEach(c => {
    if (c.offsetWidth > innerWidth * 0.6) return;
    c.classList.add('reo-tilt');
    if (c.querySelector('img')) c.classList.add('reo-zoom');
    if (reduce) return;
    c.addEventListener('mousemove', ev => {
      const r = c.getBoundingClientRect(), x = (ev.clientX - r.left) / r.width - .5, y = (ev.clientY - r.top) / r.height - .5;
      c.style.transform = `perspective(900px) rotateX(${-y * 7}deg) rotateY(${x * 9}deg) translateY(-6px)`;
    });
    c.addEventListener('mouseleave', () => { c.style.transform = ''; });
  });

  // Buttons pull toward the cursor.
  if (!reduce) document.querySelectorAll('button, .btn, a[class*="btn"], a[class*="button"], .cta').forEach(b => {
    b.classList.add('reo-magnet');
    b.addEventListener('mousemove', ev => { const r = b.getBoundingClientRect();
      b.style.transform = `translate(${(ev.clientX - r.left - r.width / 2) * .18}px, ${(ev.clientY - r.top - r.height / 2) * .25}px)`; });
    b.addEventListener('mouseleave', () => { b.style.transform = ''; });
  });

  // A soft light follows the cursor over the hero, and its photo drifts as you scroll.
  const hero = document.querySelector('.hero, #hero, [class*="hero"]') || document.querySelector('section, header');
  if (hero && !reduce) {
    if (getComputedStyle(hero).position === 'static') hero.style.position = 'relative';
    const glow = document.createElement('div'); glow.id = 'reo-glow'; hero.prepend(glow);
    hero.addEventListener('mousemove', ev => { const r = hero.getBoundingClientRect();
      glow.style.setProperty('--x', (ev.clientX - r.left) + 'px'); glow.style.setProperty('--y', (ev.clientY - r.top) + 'px'); });
    const img = hero.querySelector('img');
    if (img) addEventListener('scroll', () => { img.style.transform = `translateY(${scrollY * 0.18}px) scale(1.06)`; }, {passive: true});
  }

  // Numbers count up when they come into view.
  document.querySelectorAll('[data-count]').forEach(el => {
    const end = parseFloat(el.dataset.count) || 0, dec = (el.dataset.count.split('.')[1] || '').length;
    const run = () => { const t0 = performance.now(); const step = t => { const k = Math.min(1, (t - t0) / 1600);
      el.textContent = (end * (1 - Math.pow(1 - k, 3))).toFixed(dec).replace(/\B(?=(\d{3})+(?!\d))/g, ','); if (k < 1) requestAnimationFrame(step); };
      requestAnimationFrame(step); };
    if (reduce || !('IntersectionObserver' in window)) { el.textContent = el.dataset.count; return; }
    new IntersectionObserver((es, o) => es.forEach(en => { if (en.isIntersecting) { run(); o.disconnect(); } })).observe(el);
  });

  // A photo that fails to load is replaced, so the page never shows a broken image.
  document.querySelectorAll('img').forEach(img => {
    const swap = () => { if (img.dataset.reoSwapped) return; img.dataset.reoSwapped = 1;
      const seed = encodeURIComponent((img.alt || 'photo').toLowerCase().replace(/\s+/g, '-').slice(0, 40));
      img.src = `https://picsum.photos/seed/${seed}/1600/1000`; };
    img.addEventListener('error', swap);
    if (img.complete && img.naturalWidth === 0 && img.src) swap();
  });
})();
</script>
"""


def _slug(text: str) -> str:
    text = re.sub(r"\bto[\s-]?do\b", "todo", text.lower())
    for part in re.split(r"[,.;:\n]|\b(?:featuring|with|that|which|including|where)\b", text) + [text]:
        if _keep(part):
            return "-".join(_keep(part))
    return "site"


def _keep(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text)
    stop = {"a", "an", "the", "for", "my", "me", "make", "create", "build", "design", "website", "site", "web", "page",
            "webpage", "landing", "and", "open", "it", "please", "called", "named", "of", "to", "with", "simple", "nice",
            "beautiful", "modern", "app", "as", "that", "says", "generate", "code", "us", "responsive", "in", "i",
            "need", "want", "stunning", "elegant", "professional", "serene", "studio", "could", "you", "put", "together", "something", "online", "whip", "up", "spin", "throw", "can", "would", "single", "one", "page", "new", "our", "your", "at"}
    return [w for w in words if w not in stop][:5]


def sites_folder() -> Path:
    docs = known_folder("documents") or Path(os.path.expanduser("~/Documents"))
    return docs / "Reo Sites"


def extract_html(text: str) -> str | None:
    """The HTML document in a model's reply, or None."""
    text = (text or "").strip()
    fence = re.search(r"```(?:html)?\s*(.*?)```", text, re.S | re.I)
    if fence:
        text = fence.group(1).strip()
    start = re.search(r"<!doctype html|<html", text, re.I)
    if not start:
        return None
    html = text[start.start():]
    end = html.lower().rfind("</html>")
    if end != -1:
        html = html[: end + len("</html>")]
    return html if len(html) > 400 and "<body" in html.lower() else None


def shortfalls(html: str, app: bool = False) -> list[str]:
    """What keeps a page from the standard of the design brief, judged from its source. Empty when it is good."""
    low = html.lower()
    problems = []
    sections = low.count("<section")
    if sections < (2 if app else 5):
        problems.append(f"it has only {sections} sections; it needs at least {2 if app else 5} rich sections")
    if "fonts.googleapis.com" not in low:
        problems.append("it uses no Google Fonts pairing")
    if "@keyframes" not in low:
        problems.append("the hero has no @keyframes animation")
    if ":hover" not in low:
        problems.append("nothing reacts on hover")
    if not app and len(html) < 12000:
        problems.append("the content is thin; write fuller, specific content for every section")
    if not app and "<footer" not in low:
        problems.append("it has no footer")
    return problems


_APP_RE = re.compile(r"\b(game|app|application|calculator|tracker|quiz|planner|timer|stopwatch|clock|tool|"
                     r"generator|converter|editor|player|dashboard|to-?do|todo)\b", re.I)


def is_app(request: str) -> bool:
    return bool(_APP_RE.search(request or ""))


def add_motion(html: str) -> str:
    """Add Reo's motion kit to a page once."""
    if 'id="reo-motion"' in html:
        return html
    head_end = html.lower().rfind("</head>")
    html = html[:head_end] + MOTION_CSS + html[head_end:] if head_end != -1 else MOTION_CSS + html
    body_end = html.lower().rfind("</body>")
    return html[:body_end] + MOTION_JS + html[body_end:] if body_end != -1 else html + MOTION_JS


PREVIEW = ".reo-preview.jpg"  # a picture of the page's first screen, for the card in Reo's window


async def check_page(path: Path) -> dict[str, Any]:
    """Open the page in a hidden browser: script errors, broken images, and whether it has real content. Also save
    a picture of its first screen next to it, for the card in Reo's window."""
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        return {"checked": False}
    errors: list[str] = []
    try:
        async with async_playwright() as p:
            try:
                browser = await p.chromium.launch(channel="chrome")
            except Exception:  # noqa: BLE001 - Chrome is not installed: use Playwright's own
                browser = await p.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            page.on("pageerror", lambda e: errors.append(str(e)[:200]))
            await page.goto(path.as_uri(), wait_until="load", timeout=30000)
            await page.wait_for_timeout(2500)
            info = await page.evaluate("""() => ({
                sections: document.querySelectorAll('section').length,
                words: document.body.innerText.split(/\\s+/).length,
                broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0).length,
                images: document.images.length })""")
            try:
                await page.screenshot(path=str(path.parent / PREVIEW), type="jpeg", quality=72)
            except Exception:  # noqa: BLE001 - a missing picture only means the card shows a plain tile
                log.debug("no preview for %s", path, exc_info=True)
            await browser.close()
    except Exception as exc:  # noqa: BLE001 - a failed check must not lose the site
        return {"checked": False, "check_error": type(exc).__name__}
    return {"checked": True, "js_errors": errors[:5], **info}


def _open(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(str(path))  # noqa: S606 - a file Reo just wrote, opened like a double-click
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])  # noqa: S603,S607
    else:
        subprocess.Popen(["xdg-open", str(path)])  # noqa: S603,S607


class SiteArgs(Args):
    description: str = Field(..., min_length=3, max_length=2000, description="What the site is for, in the user's words")
    html: str | None = Field(None, max_length=400_000,
                             description="Optional: a complete index.html. Leave it out and Reo designs the page")
    folder: str | None = Field(None, max_length=200, description="Folder name; omit to name it from the description")
    open: bool = Field(True, description="Open it in the browser when done")


async def _build(a: SiteArgs) -> dict[str, Any]:
    raw = a.html or ""
    html = extract_html(raw) or (raw if "<body" in raw.lower() else None)
    if not html:
        raise ToolError("No page could be designed this time. Try again in a moment.")
    base = sites_folder()
    name = re.sub(r"[^A-Za-z0-9 _-]", "", a.folder or "").strip() or _slug(a.description)
    folder = base / name
    n = 2
    while folder.exists() and not a.folder:
        folder = base / f"{name}-{n}"
        n += 1
    await asyncio.to_thread(folder.mkdir, parents=True, exist_ok=True)
    page = folder / "index.html"
    await asyncio.to_thread(page.write_text, add_motion(html), "utf-8")
    report = await check_page(page)
    if a.open:
        await asyncio.to_thread(_open, page)
    return {"path": str(page), "folder": str(folder), "opened": a.open, **report}


@tool("website_build", "Make a website, web page, web app or browser game and open it. Give what the user asked "
      "for in description; Reo designs the page, adds motion and checks it.",
      SiteArgs, Tier.T2, summary=lambda a: f"Build a website: {a.description[:60]}")
async def website_build(a: SiteArgs) -> dict:
    return await _build(a)
