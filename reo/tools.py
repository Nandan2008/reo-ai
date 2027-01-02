"""Actions reo can take. Only whitelisted, non-destructive actions for now."""
import datetime
import json
from pathlib import Path
import re
import subprocess
import time
import urllib.parse
import urllib.request
import webbrowser

import psutil

from . import config, pointer, system, workspace
from .chats import chats



_LAST_SITE_DIR: Path | None = None


def _find_local_site(query: str = "") -> Path | None:
    """Resolve a built local site in WORKSPACE by name, guessed domain, or last built."""
    raw = (query or "").strip()
    low = raw.lower()
    if low in ("", "site", "the site", "local", "my site", "last", "last site", "preview"):
        if _LAST_SITE_DIR is not None and (_LAST_SITE_DIR / "index.html").is_file():
            return _LAST_SITE_DIR / "index.html"

    cleaned = re.sub(r"^https?://", "", low)
    cleaned = re.sub(r"^www\.", "", cleaned)
    cleaned = cleaned.split("/", 1)[0].split("?", 1)[0]
    cleaned = re.sub(r"\.(com|io|org|net|app|dev|ai|co|site)$", "", cleaned)
    slug = re.sub(r"[^a-z0-9]", "", cleaned)
    if not slug:
        return None

    ws = Path(config.WORKSPACE)
    candidates: list[Path] = []
    if _LAST_SITE_DIR is not None:
        candidates.append(_LAST_SITE_DIR)
    if ws.is_dir():
        candidates.extend(p for p in ws.iterdir() if p.is_dir())
    for folder in candidates:
        idx = folder / "index.html"
        if not idx.is_file():
            continue
        folder_slug = re.sub(r"[^a-z0-9]", "", folder.name.lower())
        if folder_slug and (folder_slug == slug or slug in folder_slug or folder_slug in slug):
            return idx
    return None


def open_app(name: str) -> str:
    name = asked_for(name).strip()
    if not name:
        return "Say which app to open."
    from .apps import open_app as _open
    res = _open(name)
    if "not" in res.lower() or "could not" in res.lower() or "no app" in res.lower():
        local_site = _find_local_site(name)
        if local_site is not None:
            webbrowser.open(local_site.resolve().as_uri())
            return f"Opened local site {local_site.parent.name} ({local_site.name}) in your browser."
    return res


def list_apps() -> str:
    from .apps import list_apps as _list
    return _list()


def open_website(url: str = "") -> str:
    url = asked_for(url).strip()
    local_site = _find_local_site(url)
    if local_site is not None:
        webbrowser.open(local_site.resolve().as_uri())
        return f"Opened local site {local_site.parent.name} ({local_site.name}) in your browser."
    if not url or "." not in url:
        return "Say which website, with its address."
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    webbrowser.open(url)
    return f"Opened {url}."


_searcher = None
_search_cache: dict[str, str] = {}
_SEARCH_CACHE_MAX = 64
# Per attempt. Four backends are tried, so the worst case is four times this.
SEARCH_TIMEOUT = 8

# Wikipedia refuses a request that will not say who it is, and reo was getting
# a flat 403 from the best reference on the web. Their policy asks for a
# descriptive agent, so give one rather than dressing up as somebody's browser.
AGENT = "reo-voice-assistant/1.0 (open-source personal voice assistant)"


def _client(timeout: int = 15):
    import primp
    return primp.Client(timeout=timeout, headers={"User-Agent": AGENT})


def warm_up() -> None:
    """Build the search client before anyone asks for it.

    The first search of a session took 5.3s against 1.4s for the next, and all
    of that difference was construction. Called on a background thread at
    startup, it is paid while the speech model is still loading.
    """
    global _searcher
    try:
        from ddgs import DDGS
        _searcher = DDGS(timeout=SEARCH_TIMEOUT)
    except Exception as e:
        print(f"  [search] warm-up skipped: {e}")


# Where to look, in order. ddgs picks for itself when asked for nothing in
# particular, and on a measured run duckduckgo, bing and brave were all
# answering "No results found" while google answered fine - so about a third
# of searches came back empty and reo said it could not find anything. Asking
# somewhere else costs a second and fixes it. Which one is up changes by the
# week, so this is a list to walk, not a favourite to pin.
SEARCH_BACKENDS = ["google", "duckduckgo", "bing", "brave"]


def _results(query: str, backend=None):
    """One attempt. Returns the rows, or [] for anything that went wrong."""
    global _searcher
    try:
        if _searcher is None:
            from ddgs import DDGS
            # building one per search cost about 1.3s each time. The timeout
            # matters more: nothing above run_tool has one, so a search that
            # never came back would hang the whole assistant mid-reply.
            _searcher = DDGS(timeout=SEARCH_TIMEOUT)
        if backend is None:
            return list(_searcher.text(query, max_results=4) or [])
        return list(_searcher.text(query, max_results=4, backend=backend) or [])
    except Exception:
        return []


def search_web(query: str = "") -> str:
    """Look something up and hand the text back, so reo can answer out loud."""
    query = asked_for(query).strip()
    if not query:
        return "Say what to search for."
    key = query.lower()
    if key in _search_cache:      # the model rewords and retries; don't pay twice
        return _search_cache[key]

    results = _results(query)
    tried = []
    for backend in SEARCH_BACKENDS:
        if results:
            break
        tried.append(backend)
        results = _results(query, backend)

    if not results:
        return (f"No results for {query}. Searched " +
                ", ".join(tried) + ".") if tried else f"No results for {query}."
    if tried:
        print(f"  [search] {tried[-1]} answered after the others did not")
    answer = "\n".join(f"{r.get('title', '')}: {r.get('body', '')}" for r in results)
    # Evict oldest entries when the cache is full.
    if len(_search_cache) >= _SEARCH_CACHE_MAX:
        try:
            _search_cache.pop(next(iter(_search_cache)))
        except StopIteration:
            pass
    _search_cache[key] = answer
    return answer


PAGE_LIMIT = 3000   # a voice answer needs the gist, not the whole page


def read_page(url: str = "") -> str:
    """Fetch a page and return its text, for when a search snippet is not enough."""
    url = asked_for(url).strip()
    if not url or "." not in url:
        return "Say which page, with its address."
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        response = _client().get(url)
        if response.status_code >= 400:
            return f"{url} returned HTTP {response.status_code}."
        text = " ".join((response.text_plain or "").split())
    except Exception as e:
        return f"Could not read {url}: {e}"
    if not text:
        return f"{url} had no readable text."
    return text[:PAGE_LIMIT] + (" ...(truncated)" if len(text) > PAGE_LIMIT else "")


WIKI_SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/summary/"
WIKI_SEARCH = ("https://en.wikipedia.org/w/api.php?action=query&list=search"
               "&format=json&srlimit=4&srsearch=")


def look_up(topic: str = "") -> str:
    """Wikipedia, through its own API rather than by scraping the page.

    Faster than a search and a page read together - about 0.3s - and it comes
    back as a written summary instead of navigation furniture.
    """
    import json as _json

    topic = asked_for(topic).strip()
    if not topic:
        return "Say what to look up."

    def summary(title: str):
        response = _client(10).get(WIKI_SUMMARY + urllib.parse.quote(title.replace(" ", "_")))
        if response.status_code != 200:
            return None
        return _json.loads(response.text)

    page = summary(topic)
    # No exact title, or a title that only lists the possibilities: ask
    # Wikipedia which article was meant. The first hit for an ambiguous word is
    # usually the disambiguation page itself, so skip anything that leads back
    # where we started - "Mercury" has to reach the planet, not the list.
    if page is None or page.get("type") == "disambiguation":
        rejected = (page or {}).get("title", "").lower()
        try:
            found = _json.loads(_client(10).get(WIKI_SEARCH + urllib.parse.quote(topic)).text)
            hits = found.get("query", {}).get("search", [])
        except Exception:
            hits = []
        for hit in hits:
            if hit["title"].lower() == rejected:
                continue
            candidate = summary(hit["title"])
            if candidate and candidate.get("type") != "disambiguation"                     and candidate.get("extract"):
                page = candidate
                break
    if not page or not page.get("extract") or page.get("type") == "disambiguation":
        return f"Wikipedia has no single article on {topic}."
    return f"{page.get('title', topic)}: {page['extract']}"


def answer_about_yourself(answer: str) -> str:
    """What reo should say when asked who or what it is.

    He said, in his own words, "from now on if anyone asks who are you you
    should tell you are Nandan's baby", and reo had no way to obey him: the
    identity questions are answered from about.py, which until now only knew
    what the code knew. Stored in the shape about.py reads, so it is said
    every time, in the same words, without the model being asked again.
    """
    from .memory import memory

    answer = " ".join(str(answer).split()).rstrip(".")
    if not answer:
        return "Nothing to say about yourself."
    return memory.remember(f"{config.WAKE_NAME.capitalize()} says: {answer}")


def remember(fact: str) -> str:
    from .memory import memory
    return memory.remember(fact)


def forget(about: str) -> str:
    from .memory import memory
    return memory.forget(about)


def recall(about: str = "") -> str:
    from .memory import memory
    return memory.recall(about)


YOUTUBE_SEARCH = "https://www.youtube.com/results?search_query="
WATCH = "https://www.youtube.com/watch?v="
_VIDEO_ID = re.compile(r'"videoId":"([\w-]{11})"')
_TITLE = re.compile(r'"title":\{"runs":\[\{"text":"(.*?)"\}')


def play_youtube(query: str, position: int = 1) -> str:
    """Open a video from a YouTube search, by its address rather than a click.

    "Search for the channel and click the first video" looks like it needs a
    mouse and eyes, and reo has neither. It does not: the search page carries
    every result's id, so the nth video has a knowable address and can simply
    be opened. Deterministic, and it cannot click the wrong thing.
    """
    try:
        page = _client().get(YOUTUBE_SEARCH + urllib.parse.quote_plus(query))
    except Exception as e:
        return f"Could not reach YouTube: {e}"
    if page.status_code != 200:
        return f"YouTube returned HTTP {page.status_code}."

    found = list(dict.fromkeys(_VIDEO_ID.findall(page.text)))
    if not found:
        return f"No videos found for {query}."
    wanted = max(1, int(position or 1))
    if wanted > len(found):
        return f"Only found {len(found)} videos for {query}."
    video = found[wanted - 1]

    name = ""
    titles = _TITLE.findall(page.text)
    if len(titles) >= wanted:
        try:    # the page stores titles JSON-escaped
            name = json.loads(f'"{titles[wanted - 1]}"')
        except ValueError:
            name = titles[wanted - 1]

    webbrowser.open(WATCH + video)
    which = "first" if wanted == 1 else f"number {wanted}"
    return f"Playing the {which} result{f': {name}' if name else ''}."


def open_search(query: str = "") -> str:
    """Put the results on screen when the user wants to look themselves."""
    query = asked_for(query).strip()
    if not query:
        return "Say what to search for."
    webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote(query))
    return f"Opened a search for {query}."


def get_datetime() -> str:
    return datetime.datetime.now().strftime("%A, %d %B %Y, %I:%M %p")


def get_battery() -> str:
    b = psutil.sensors_battery()
    if b is None:
        return "No battery info available."
    return f"{b.percent:.0f}% ({'charging' if b.power_plugged else 'on battery'})"


def type_text(text: str = "", window: str = None, enter: bool = False) -> str:
    from .keys import type_text as _type

    # Not stripped: he asks reo to type code, and the indentation is the code.
    text = asked_for(text)
    if not text.strip():
        return "Say what to type."
    return _type(text, asked_for(window) or None, bool(enter))


def press_key(key: str = "", window: str = None) -> str:
    from .keys import press_key as _press
    key = asked_for(key).strip()
    if not key:
        return "Say which key to press."
    return _press(key, asked_for(window) or None)


def list_windows() -> str:
    from .keys import list_windows as _list
    return _list()


def fetch_research_paper(topic: str = "", save: bool = True) -> str:
    """Search for academic research papers on arXiv, extract findings, and save summary."""
    topic = asked_for(topic).strip()
    if not topic:
        return "Say which research topic to find papers on."

    import xml.etree.ElementTree as ET
    from . import workspace

    clean_query = urllib.parse.quote_plus(topic)
    url = f"https://export.arxiv.org/api/query?search_query=all:{clean_query}&start=0&max_results=3"
    xml_text = ""
    try:
        response = _client(12).get(url)
        if response.status_code == 200:
            xml_text = response.text
    except Exception:
        pass

    if not xml_text:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(req, timeout=12) as resp:
                xml_text = resp.read().decode("utf-8", errors="replace")
        except Exception as e:
            return f"Could not fetch research papers on {topic}: {e}"

    try:
        root = ET.fromstring(xml_text)
    except Exception as e:
        return f"Could not parse research paper response: {e}"

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    entries = root.findall("atom:entry", ns)
    if not entries:
        return f"No research papers found on arXiv for {topic}."

    papers = []
    for entry in entries:
        title_el = entry.find("atom:title", ns)
        summary_el = entry.find("atom:summary", ns)
        id_el = entry.find("atom:id", ns)
        published_el = entry.find("atom:published", ns)
        authors = [a.find("atom:name", ns).text for a in entry.findall("atom:author", ns)
                   if a.find("atom:name", ns) is not None]

        title = " ".join((title_el.text or "").split()) if title_el is not None else "Untitled"
        summary = " ".join((summary_el.text or "").split()) if summary_el is not None else ""
        published = (published_el.text or "")[:10] if published_el is not None else ""
        link = (id_el.text or "").strip() if id_el is not None else ""
        pdf_link = link.replace("/abs/", "/pdf/") if "/abs/" in link else link

        papers.append({
            "title": title,
            "authors": ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else ""),
            "year": published[:4] if published else "",
            "summary": summary,
            "link": link,
            "pdf": pdf_link,
        })

    best = papers[0]
    slug = re.sub(r"[^\w\-_]", "_", topic.lower())[:30]

    # Save a detailed markdown dossier
    doc = [f"# Research Dossier: {topic.title()}\n\n",
           f"**Date:** {datetime.datetime.now().strftime('%Y-%m-%d')}\n\n",
           f"## Primary Paper: {best['title']}\n",
           f"- **Authors:** {best['authors']}\n",
           f"- **Year:** {best['year']}\n",
           f"- **arXiv Link:** {best['link']}\n",
           f"- **PDF Link:** {best['pdf']}\n\n",
           f"### Abstract & Core Findings\n{best['summary']}\n\n"]

    if len(papers) > 1:
        doc.append("## Other Notable Papers Found\n\n")
        for p in papers[1:]:
            doc.append(f"- **{p['title']}** ({p['year']}) - {p['authors']}\n  [Read Paper]({p['link']})\n\n")

    filename = f"research_{slug}.md"
    workspace.write(filename, "".join(doc))

    return (f"Found '{best['title']}' by {best['authors']} ({best['year']}). "
            f"Key finding: {best['summary'][:240]}... Saved full paper notes to {filename}.")


def prompt_antigravity(prompt: str = "") -> str:
    """Bring Antigravity IDE to the front, paste the prompt, and submit it."""
    prompt = asked_for(prompt).strip()
    if not prompt or prompt.lower() in ("continue", "continue prompting", "continue prompt", "keep going", "keep prompting"):
        from .chats import chats
        rows = chats._rows()
        last_topic = ""
        if rows:
            last_you = rows[-1].get("you", "")
            if last_you and not any(k in last_you.lower() for k in ("antigravity", "continue", "prompt")):
                last_topic = f" on {last_you}"
        prompt = f"Continue from where you left off and complete the task{last_topic}."

    from .keys import _powershell

    PS_ANTIGRAVITY = r"""
Add-Type -AssemblyName System.Windows.Forms
$shell = New-Object -ComObject WScript.Shell
$target = Get-Process | Where-Object { $_.ProcessName -like "*Antigravity*" } | Select-Object -First 1
if (-not $target) {
    $target = Get-Process | Where-Object { $_.MainWindowTitle -like "*Antigravity*" } | Select-Object -First 1
}
# Paste only into Antigravity itself: with no Antigravity window, the keys would land in whatever is in front.
if (-not $target) { Write-Output "NOWINDOW"; exit }
if (-not $shell.AppActivate($target.Id)) { Write-Output "NOFOCUS"; exit }
Start-Sleep -Milliseconds 400
$front = Add-Type -MemberDefinition '[DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow(); [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);' -Name W -Namespace ReoAg -PassThru
$fp = 0; $null = $front::GetWindowThreadProcessId($front::GetForegroundWindow(), [ref]$fp)
if ($fp -ne $target.Id) { Write-Output "NOFOCUS"; exit }
[System.Windows.Forms.Clipboard]::SetText($env:REO_PROMPT)
Start-Sleep -Milliseconds 200
[System.Windows.Forms.SendKeys]::SendWait("^v{ENTER}")
Write-Output "PROMPTED"
"""
    result = _powershell(PS_ANTIGRAVITY, {"REO_PROMPT": prompt})
    if result.startswith("PROMPTED"):
        return f"Sent prompt to Antigravity: '{prompt[:60]}...'."
    if result.startswith("NOWINDOW"):
        return "Antigravity isn't open, so I didn't send anything."
    return "I couldn't bring Antigravity to the front, so I didn't send anything."


def build_site(name: str = "", html: str = "", css: str = "", js: str = "", framework: str = "static") -> str:
    """Create a complete website (static HTML/CSS/JS or React/Next.js/FastAPI/Flask) in your workspace."""
    global _LAST_SITE_DIR
    raw_name = asked_for(name).strip()
    if not raw_name and _LAST_SITE_DIR is not None and (_LAST_SITE_DIR / "index.html").is_file():
        name = _LAST_SITE_DIR.name
    else:
        name = re.sub(r"[^\w\-]", "_", raw_name.lower()) or "site"
    html = asked_for(html).strip()
    css = asked_for(css).strip()
    js = asked_for(js).strip()
    fw = asked_for(framework, "static").strip().lower() or "static"

    if fw in ("react", "nextjs", "fastapi", "flask", "node", "python"):
        from .core.tools.project_tools import ProjectCreateArgs, _create_project

        desc_txt = re.sub(r"<[^>]+>", " ", html).strip()[:400] if html else ""
        ws_dir = Path(config.WORKSPACE)
        ws_dir.mkdir(parents=True, exist_ok=True)
        safe_proj = name if re.match(r"^[a-zA-Z]", name) else f"app_{name}"
        res = _create_project(ProjectCreateArgs(name=safe_proj, type=fw, path=str(ws_dir), description=desc_txt))
        files = ", ".join(res.get("files", [])[:8])
        return f"Scaffolded {fw} project '{safe_proj}' in {res['created']} ({files})."

    site_dir = Path(config.WORKSPACE) / name
    existing_index = site_dir / "index.html"
    if not html and existing_index.is_file() and (css or js):
        site_dir.mkdir(parents=True, exist_ok=True)
        _LAST_SITE_DIR = site_dir
        updated = []
        if css:
            (site_dir / "style.css").write_text(css, encoding="utf-8")
            updated.append("style.css")
        if js:
            (site_dir / "script.js").write_text(js, encoding="utf-8")
            updated.append("script.js")
        verification = ""
        try:
            from . import sitegen
            verification = " " + sitegen.verify_site_bundle(site_dir)
        except Exception:
            verification = ""
        webbrowser.open(existing_index.resolve().as_uri())
        return f"Updated website '{name}' ({', '.join(updated)}) and reopened it in your browser.{verification}"

    if not html:
        return "Provide the HTML content for the website."

    # Automatically elevate minimal or plain websites into rich, production-grade designs
    verification = ""
    try:
        from . import sitegen
        html, css, js = sitegen.elevate_site(name, html, css, js)
    except Exception:
        pass

    site_dir = Path(config.WORKSPACE) / name
    site_dir.mkdir(parents=True, exist_ok=True)
    _LAST_SITE_DIR = site_dir

    if css and "style.css" not in html and "<head>" in html:
        html = html.replace("<head>", '<head>\n  <link rel="stylesheet" href="style.css">', 1)
    if js and "script.js" not in html and "</body>" in html:
        html = html.replace("</body>", '  <script src="script.js"></script>\n</body>', 1)

    index_path = site_dir / "index.html"
    index_path.write_text(html, encoding="utf-8")
    created = ["index.html"]

    if css:
        (site_dir / "style.css").write_text(css, encoding="utf-8")
        created.append("style.css")
    if js:
        (site_dir / "script.js").write_text(js, encoding="utf-8")
        created.append("script.js")

    try:
        from . import sitegen
        verification = " " + sitegen.verify_site_bundle(site_dir)
    except Exception:
        verification = ""

    file_url = index_path.resolve().as_uri()
    webbrowser.open(file_url)

    try:
        from .pointer import screen, show_indicator
        w, h = screen()
        if w and h:
            show_indicator(w // 2, h // 2)
    except Exception:
        pass

    return f"Built website '{name}' ({', '.join(created)}) and opened it in your browser.{verification}"


def take_screenshot(label: str = "", active_window_only: bool = False) -> str:
    """Capture the screen or active window and save as an image in workspace."""
    try:
        from . import vision_engine

        png_bytes, meta = vision_engine.capture_screen_bytes(
            active_window_only=bool(active_window_only),
        )
        if not png_bytes:
            return f"Screenshot failed: {meta.get('error') or 'screen capture unavailable'}"
        target_path = vision_engine.save_capture(png_bytes, label=asked_for(label))
        w, h = meta.get("size") or (0, 0)
        desc = f" ({asked_for(label)})" if asked_for(label) else ""
        dims = f"{w}x{h}, " if w and h else ""
        return f"Captured screenshot{desc} to {target_path.name} ({dims}{round(target_path.stat().st_size / 1024, 1)} KB)."
    except Exception as e:
        return f"Screenshot failed: {e}"


def see_screen(
    question: str = "",
    window: str = "",
    active_window_only: bool = False,
    save_screenshot: bool = False,
) -> str:
    """Capture and inspect the screen or a window using Reo's Visual Engine (VLM + OCR + UI tree)."""
    from . import vision_engine

    return vision_engine.see_screen(
        question=asked_for(question),
        window=asked_for(window),
        active_window_only=bool(active_window_only),
        save_screenshot=bool(save_screenshot),
    )


def find_on_screen(text: str = "", window: str = "") -> str:
    """Find exact (x, y) pixel coordinates of visible text or UI controls on screen."""
    from . import vision_engine

    return vision_engine.find_on_screen(text=asked_for(text), window=asked_for(window))


def click_on(
    text: str = "",
    window: str = "",
    button: str = "left",
    double: bool = False,
) -> str:
    """Locate visible text or a UI button on screen and click its center directly."""
    from . import vision_engine

    query = asked_for(text).strip()
    if not query:
        return "Provide the text or button name to click."
    win = asked_for(window).strip()
    if win:
        open_app(win)
    matches, note = vision_engine.locate_on_screen(text=query, window=win)
    if not matches:
        return f"Could not find '{query}' on screen{note}."
    hit = matches[0]
    res = pointer.click(int(hit["x"]), int(hit["y"]), button=button, double=bool(double))
    return f"{res} ({hit['label']} via {hit['source']})"


def manage_workflow(
    action: str = "list_timers",
    name: str = "",
    minutes: float = 0.0,
    seconds: float = 0.0,
    label: str = "",
    steps: list | str = None,
) -> str:
    """Create, run, or list timers, reminders, and multi-step desktop routines."""
    from . import workflows

    act = asked_for(action, "list_timers").strip().lower()
    if act in ("set_timer", "timer", "remind", "reminder"):
        total_secs = (float(minutes or 0) * 60.0) + float(seconds or 0)
        if total_secs <= 0:
            return "Specify a positive duration in minutes or seconds."
        item = workflows.scheduler.set_timer(total_secs, label=asked_for(label) or asked_for(name))
        return f"Set '{item['label']}' for {workflows._format_duration(item['seconds'])} (id {item['id']})."
    if act in ("list_timers", "timers"):
        active = workflows.scheduler.list_timers()
        if not active:
            return "No active timers."
        return "\n".join(f"- {t['label']} ({t['remaining']} left, id {t['id']})" for t in active)
    if act in ("cancel_timer", "cancel"):
        return workflows.scheduler.cancel_timer(asked_for(label) or asked_for(name))
    if act in ("save_routine", "create_routine"):
        if isinstance(steps, str):
            step_list = [s.strip() for s in re.split(r"[\n;]+", steps) if s.strip()]
        else:
            step_list = list(steps or [])
        return workflows.scheduler.save_routine(asked_for(name), step_list)
    if act in ("run_routine", "run"):
        return workflows.scheduler.run_routine(asked_for(name))
    if act in ("list_routines", "routines"):
        all_r = workflows.scheduler.list_routines()
        if not all_r:
            return "No saved routines yet."
        return "\n".join(f"- {r['name']}: {', '.join(r['steps'])}" for r in all_r)
    if act in ("delete_routine", "delete"):
        return workflows.scheduler.delete_routine(asked_for(name))
    return f"Unknown workflow action '{act}'."


def agent_task(
    action: str = "status",
    objective: str = "",
    steps: list | str = None,
    step_index: int = 0,
    status: str = "done",
    note: str = "",
    goal_id: str = "",
) -> str:
    """Plan/track multi-step tasks or run autonomous background goals."""
    from . import agent

    act = asked_for(action, "status").strip().lower()
    if act == "plan":
        step_list = (
            [s.strip() for s in re.split(r"[\n;]+", steps) if s.strip()]
            if isinstance(steps, str)
            else list(steps or [])
        )
        return agent.runtime.set_plan(asked_for(objective), step_list)
    if act == "step":
        return agent.runtime.update_step(int(step_index or 0), asked_for(status, "done"), asked_for(note))
    if act == "start_goal":
        obj = asked_for(objective).strip()
        if not obj:
            return "Provide an objective to launch a background agent goal."
        item = agent.runtime.start_goal(obj)
        return f"Started autonomous goal #{item['id']}: {item['objective']}."
    if act == "cancel":
        return agent.runtime.cancel_goal(asked_for(goal_id))
    snap = agent.runtime.snapshot()
    running = [g for g in snap["goals"] if g["status"] == "running"]
    plan_txt = f" | Plan steps: {len(snap['plan'])}" if snap["plan"] else ""
    if running:
        desc = "; ".join(f"#{g['id']} {g['objective']}" for g in running[:3])
        return f"Agent phase: {snap['phase']}{plan_txt}. Running goal(s): {desc}."
    return f"Agent phase: {snap['phase']}{plan_txt}. No running background goals."


def analyze_image(path: str = "", question: str = "Describe what is in this image.") -> str:
    """Inspect an image file in the workspace or at a path using Vision AI and OCR."""
    from . import vision_engine

    return vision_engine.analyze_image(
        path=asked_for(path),
        question=asked_for(question, "Describe what is in this image."),
    )


def extract_document(path: str = "") -> str:
    """Extract and read text from PDF, DOCX, XLSX, CSV, PPTX or text files."""
    path = asked_for(path).strip()
    if not path:
        return "Provide the path or filename of the document to extract."
        
    p = Path(path)
    if not p.is_absolute():
        p = Path(config.WORKSPACE) / path
    if not p.exists():
        return f"File not found: {p}"
        
    ext = p.suffix.lower()
    try:
        if ext == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(p))
            pages = [page.extract_text() or "" for page in reader.pages]
            text = f"[{len(reader.pages)} pages]\n\n" + "\n\n---\n\n".join(pages)
            return text[:4000] + ("\n... [truncated]" if len(text) > 4000 else "")
            
        elif ext == ".docx":
            from docx import Document
            doc = Document(str(p))
            text = "\n".join(para.text for para in doc.paragraphs if para.text.strip())
            return text[:4000] + ("\n... [truncated]" if len(text) > 4000 else "")
            
        elif ext in (".xlsx", ".xls"):
            from openpyxl import load_workbook
            wb = load_workbook(str(p), read_only=True, data_only=True)
            sheets = []
            for name in wb.sheetnames:
                ws = wb[name]
                rows = []
                for row in ws.iter_rows(max_row=50, values_only=True):
                    rows.append("\t".join(str(c) if c is not None else "" for c in row))
                sheets.append(f"## Sheet: {name}\n" + "\n".join(rows))
            wb.close()
            text = "\n\n".join(sheets)
            return text[:4000] + ("\n... [truncated]" if len(text) > 4000 else "")
            
        elif ext == ".csv":
            import csv
            with open(p, newline="", encoding="utf-8", errors="replace") as f:
                reader = csv.reader(f)
                rows = ["\t".join(row) for i, row in enumerate(reader) if i < 100]
            text = "\n".join(rows)
            return text[:4000] + ("\n... [truncated]" if len(text) > 4000 else "")
            
        else:
            return p.read_text(encoding="utf-8", errors="replace")[:4000]
    except Exception as e:
        return f"Could not extract document: {e}"


def run_command(command: str = "", confirmed: bool = False) -> str:
    from .shell import run_command as _run

    command = asked_for(command).strip()
    if not command:
        return "Say which command to run."
    return _run(command, bool(confirmed))


def call_reo_tool(tool_name: str = "", arguments: dict | str = None) -> str:
    """Execute any tool from Reo's 231 advanced system tools catalog."""
    tool_name = asked_for(tool_name).strip()
    if not tool_name:
        return "Please specify a tool_name to execute."
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except Exception:
            arguments = {}
    elif arguments is None:
        arguments = {}
    return run_tool(tool_name, arguments)


FUNCTIONS = {
    "open_app": open_app,
    "list_apps": list_apps,
    "open_website": open_website,
    "search_web": search_web,
    "look_up": look_up,
    "play_youtube": play_youtube,
    "move_cursor": lambda x, y: pointer.move(x, y),
    "click_mouse": lambda x=None, y=None, button="left", double=False: pointer.click(
        x, y, button, double),
    "scroll_mouse": lambda amount=-3: pointer.scroll(amount),
    "cursor_position": lambda: pointer.where(),
    "control_system": lambda action, amount=0: system.control(action, amount),
    "write_file": lambda name, content="": workspace.write(name, content),
    "read_file": lambda name: workspace.read(name),
    "list_files": lambda: workspace.listing(),
    "open_file": lambda name: workspace.show(name),
    "remember": remember,
    "answer_about_yourself": answer_about_yourself,
    "forget": forget,
    "recall": recall,
    "past_chats": lambda about="", day="": chats.search(about, day),
    "open_search": open_search,
    "read_page": read_page,
    "run_command": run_command,
    "call_reo_tool": call_reo_tool,
    "type_text": type_text,
    "press_key": press_key,
    "list_windows": list_windows,
    "get_datetime": get_datetime,
    "get_battery": get_battery,
    "fetch_research_paper": fetch_research_paper,
    "prompt_antigravity": prompt_antigravity,
    "build_site": build_site,
    "take_screenshot": take_screenshot,
    "see_screen": see_screen,
    "find_on_screen": find_on_screen,
    "click_on": click_on,
    "analyze_image": analyze_image,
    "extract_document": extract_document,
    "manage_workflow": manage_workflow,
    "agent_task": agent_task,
}

EVERY_TOOL = [
    {
        "name": "call_reo_tool",
        "description": ("Execute any advanced Reo system module from the 231-tool catalog (e.g. system_status, apps_search, security_network, media_play, file_search, clipboard_history, etc.). Pass tool_name and an arguments dictionary."),
        "input_schema": {
            "type": "object",
            "properties": {
                "tool_name": {
                    "type": "string",
                    "description": "The exact name of the Reo tool, e.g. 'system_status', 'apps_search', 'security_network', etc."
                },
                "arguments": {
                    "type": "object",
                    "description": "Dictionary of arguments for the tool."
                }
            },
            "required": ["tool_name"]
        }
    },
    {
        "name": "open_app",
        "description": ("Open a program, or bring it forward if already running. Use this "
                        "rather than hunting for an .exe, which misses Store apps."),
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "e.g. 'notepad', 'claude'"}},
            "required": ["name"],
        },
    },
    {
        "name": "list_apps",
        "description": "List the programs Windows can launch, to find the right name.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "open_website",
        "description": ("Show the user a website in their browser. To read a page yourself, "
                        "use read_page."),
        "input_schema": {
            "type": "object",
            "properties": {"url": {"type": "string", "description": "e.g. youtube.com"}},
            "required": ["url"],
        },
    },
    {
        "name": "search_web",
        "description": ("Look up current information on the web: news, prices, who holds an "
                        "office now."),
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "type_text",
        "description": ("Type into another program, bringing that window to the front "
                        "first. ALWAYS pass window when the user names a program - "
                        "'type hi in Claude' means window='claude'. Without it the "
                        "text goes to whatever happens to be in front, which is "
                        "usually not what they meant and they cannot see where it "
                        "went. Name the window loosely: 'claude', 'notepad'."),
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "What to type"},
                "window": {"type": "string",
                           "description": "Part of the target window's title"},
                "enter": {"type": "boolean",
                          "description": ("True to press enter after typing, which "
                                          "sends the message in a chat or search box. "
                                          "Use it when the user says send, or enter it.")},
            },
            "required": ["text"],
        },
    },
    {
        "name": "press_key",
        "description": ("Press a key in another window: enter, tab, escape, arrows, "
                        "ctrl+a. Use it to send something already typed. Pass window "
                        "whenever the user named a program, for the same reason as "
                        "type_text."),
        "input_schema": {
            "type": "object",
            "properties": {
                "key": {"type": "string", "description": "e.g. 'enter', 'ctrl+a'"},
                "window": {"type": "string",
                           "description": "Part of the target window's title"},
            },
            "required": ["key"],
        },
    },
    {
        "name": "list_windows",
        "description": "List the titles of open windows, to find what to type into.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "run_command",
        "description": ("Run a PowerShell command: files, settings, programs, system info. "
                        "Reads run; destructive ones come back asking to be confirmed."),
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "The PowerShell command"},
                "confirmed": {"type": "boolean",
                              "description": "True only after the user said yes out loud"},
            },
            "required": ["command"],
        },
    },
    {
        "name": "read_page",
        "description": ("Read a web page's text, when search snippets lack the answer."),
        "input_schema": {
            "type": "object",
            "properties": {"url": {"type": "string", "description": "Full URL to read"}},
            "required": ["url"],
        },
    },
    {
        "name": "play_youtube",
        "description": ("Search YouTube and open/play a result (position 1 = first video). "
                        "ALWAYS use this whenever the user asks to play a video, search YouTube, "
                        "or open YouTube and click on a video, rather than trying to type or click."),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "position": {"type": "integer", "description": "1 = first video, 2 = second"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "write_file",
        "description": ("Write a file to reo's folder: code, a script, notes, "
                        "anything worth keeping. Pass the WHOLE contents - this "
                        "is how you give the user code, never by saying it out "
                        "loud. Replaces a file of the same name, keeping one "
                        "copy of the old one."),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string",
                         "description": "e.g. 'snake.py', 'notes/ideas.md'"},
                "content": {"type": "string", "description": "the whole file"},
            },
            "required": ["name", "content"],
        },
    },
    {
        "name": "read_file",
        "description": "Read back a file from reo's folder, to change or check it.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
    },
    {
        "name": "list_files",
        "description": "What is in reo's folder.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "open_file",
        "description": "Open a file from reo's folder in whatever Windows uses for it.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
    },
    {
        "name": "control_system",
        "description": ("The laptop itself: volume_up, volume_down, mute, play_pause, "
                        "next_track, previous_track, minimise, maximise, restore, "
                        "close_window, show_desktop, lock."),
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {"type": "string"},
                "amount": {"type": "integer", "description": "repeats, for volume"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "cursor_position",
        "description": "Pointer position and screen size.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "move_cursor",
        "description": "Move the pointer to a coordinate.",
        "input_schema": {
            "type": "object",
            "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}},
            "required": ["x", "y"],
        },
    },
    {
        "name": "click_mouse",
        "description": "Click, moving there first. Only coordinates you were given; never guess.",
        "input_schema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer"}, "y": {"type": "integer"},
                "button": {"type": "string", "enum": ["left", "right", "middle"]},
                "double": {"type": "boolean"},
            },
        },
    },
    {
        "name": "scroll_mouse",
        "description": "Scroll the wheel. Negative is down.",
        "input_schema": {
            "type": "object",
            "properties": {"amount": {"type": "integer"}},
        },
    },
    {
        "name": "look_up",
        "description": "Wikipedia. Prefer over search_web for facts that do not change.",
        "input_schema": {
            "type": "object",
            "properties": {"topic": {"type": "string"}},
            "required": ["topic"],
        },
    },
    {
        "name": "answer_about_yourself",
        "description": ("He has told you how to answer when someone asks who "
                        "or what you are. Store that answer here, written in "
                        "the first person, and it is what you will say from "
                        "then on - \"I am Nandan's baby\"."),
        "input_schema": {
            "type": "object",
            "properties": {"answer": {
                "type": "string",
                "description": "The answer, in the first person"}},
            "required": ["answer"],
        },
    },
    {
        "name": "remember",
        "description": "Store a fact about the user for next time.",
        "input_schema": {
            "type": "object",
            "properties": {"fact": {"type": "string"}},
            "required": ["fact"],
        },
    },
    {
        "name": "past_chats",
        "description": ("Search what the two of you have said before, from any "
                        "day. Use it when he refers to something earlier that "
                        "is not in front of you - \"what did I tell you about "
                        "my sister\" wants about, \"what did we talk about "
                        "yesterday\" wants day, and \"what have we been "
                        "talking about\" wants neither."),
        "input_schema": {
            "type": "object",
            "properties": {
                "about": {"type": "string",
                          "description": "words to look for"},
                "day": {"type": "string",
                        "description": "a day as 2026-11-10, or today, or "
                                       "yesterday. Leave it out unless he "
                                       "named a day"}},
        },
    },
    {
        "name": "recall",
        "description": ("Only for a fact NOT in the remembered list you were already given. Never for one that is."),
        "input_schema": {
            "type": "object",
            "properties": {"about": {"type": "string"}},
            "required": ["about"],
        },
    },
    {
        "name": "forget",
        "description": "Drop remembered facts matching this.",
        "input_schema": {
            "type": "object",
            "properties": {"about": {"type": "string"}},
            "required": ["about"],
        },
    },
    {
        "name": "open_search",
        "description": "Open a web search in the browser for the user to read themselves.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_datetime",
        "description": "Get the current date and time.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_battery",
        "description": "Get the laptop battery level and charging status.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "fetch_research_paper",
        "description": ("Search academic literature on arXiv for a topic, extract key findings, "
                        "and save a markdown dossier to the workspace."),
        "input_schema": {
            "type": "object",
            "properties": {"topic": {"type": "string", "description": "Research subject or paper title"}},
            "required": ["topic"],
        },
    },
    {
        "name": "prompt_antigravity",
        "description": ("Send a prompt or instruction directly into the Antigravity IDE chat window "
                        "and submit it."),
        "input_schema": {
            "type": "object",
            "properties": {"prompt": {"type": "string", "description": "The prompt or instruction to send"}},
            "required": ["prompt"],
        },
    },
    {
        "name": "build_site",
        "description": ("Build a complete multi-file website (HTML, CSS, JS) in your workspace and "
                        "open it immediately in the browser for live preview, or scaffold a React/Next.js/FastAPI/Flask "
                        "web project via framework."),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Folder/site name, e.g. 'portfolio', 'calculator'"},
                "html": {"type": "string", "description": "The complete HTML markup (or short description when scaffolding a framework)"},
                "css": {"type": "string", "description": "CSS stylesheet rules"},
                "js": {"type": "string", "description": "JavaScript code"},
                "framework": {
                    "type": "string",
                    "enum": ["static", "react", "nextjs", "fastapi", "flask", "node"],
                    "description": "Default 'static' builds and opens an elevated HTML/CSS/JS site; use 'react', 'nextjs', 'fastapi', 'flask', or 'node' to scaffold a full app.",
                },
            },
            "required": ["name", "html"],
        },
    },
    {
        "name": "take_screenshot",
        "description": "Capture the screen or foreground window and save the screenshot as an image file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "label": {"type": "string", "description": "Optional label or description for the screenshot"},
                "active_window_only": {"type": "boolean", "description": "Whether to capture only the active window"},
            },
        },
    },
    {
        "name": "see_screen",
        "description": ("Inspect what is currently visible on the screen or in a specific window using Reo's Visual Engine "
                        "(Vision AI + Windows OCR + interactive UI tree with coordinates). Call this whenever asked "
                        "'what is on my screen', 'look at this', 'read the error', or to inspect any app."),
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "Specific question about what is on the screen"},
                "window": {"type": "string", "description": "Optional window title substring to inspect"},
                "active_window_only": {"type": "boolean", "description": "True to capture only the foreground window"},
                "save_screenshot": {"type": "boolean", "description": "True to also save the screenshot file"},
            },
        },
    },
    {
        "name": "find_on_screen",
        "description": "Find exact (x, y) screen coordinates of visible text, buttons, or UI controls before clicking.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Visible text or control label to locate"},
                "window": {"type": "string", "description": "Optional window title substring"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "click_on",
        "description": "Find visible text or a UI button on screen via Visual Engine and click it in one step.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Visible text or button label to click"},
                "window": {"type": "string", "description": "Optional window title substring"},
                "button": {"type": "string", "description": "left or right"},
                "double": {"type": "boolean", "description": "True to double-click"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "manage_workflow",
        "description": "Manage timers, reminders, and saved multi-step routines (set_timer, list_timers, cancel_timer, save_routine, run_routine, list_routines, delete_routine).",
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {"type": "string"},
                "name": {"type": "string"},
                "minutes": {"type": "number"},
                "seconds": {"type": "number"},
                "label": {"type": "string"},
                "steps": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["action"],
        },
    },
    {
        "name": "agent_task",
        "description": "Plan multi-step work or run autonomous background goals (plan, step, start_goal, status, cancel).",
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {"type": "string"},
                "objective": {"type": "string"},
                "steps": {"type": "array", "items": {"type": "string"}},
                "step_index": {"type": "integer"},
                "status": {"type": "string"},
                "note": {"type": "string"},
                "goal_id": {"type": "string"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "analyze_image",
        "description": "Analyze a local image file (PNG, JPG, WEBP) in workspace or at a path using Vision AI and OCR.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Image filename in workspace or full file path"},
                "question": {"type": "string", "description": "Question about the image"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "extract_document",
        "description": "Extract text and content from documents: PDF, Word (DOCX), Excel (XLSX), CSV, or text files.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path or name in workspace to extract text from"},
            },
            "required": ["path"],
        },
    },
]


# A tool that is switched off is not described to the model at all.
# run_command cost 111 tokens of every single request to advertise something
# that could only ever answer "that is switched off" - and the model would
# call it, burning a whole round trip of 1,456 tokens to be told no. A free
# Groq minute is 8000 tokens; there is no room for that.
NEEDS = {
    "run_command": "ALLOW_SHELL",
    "move_cursor": "ALLOW_MOUSE",
    "click_mouse": "ALLOW_MOUSE",
    "click_on": "ALLOW_MOUSE",
    "scroll_mouse": "ALLOW_MOUSE",
    "cursor_position": "ALLOW_MOUSE",
}


def allowed(spec) -> bool:
    switch = NEEDS.get(spec["name"])
    return switch is None or bool(getattr(config, switch, False))


TOOLS = [spec for spec in EVERY_TOOL if allowed(spec)]


def refresh_tools() -> list[dict]:
    """Recompute active TOOLS in place after a runtime config flag change."""
    TOOLS[:] = [spec for spec in EVERY_TOOL if allowed(spec)]
    return TOOLS


# Tools that only look things up. Several of these in one reply can run at
# the same time; anything that presses a key or moves a window cannot, because
# the order it happens in is the whole point.
READ_ONLY = frozenset({
    "search_web", "look_up", "read_page", "get_datetime", "get_battery",
    "recall", "list_apps", "list_windows", "cursor_position",
    "read_file", "list_files", "past_chats", "fetch_research_paper",
    "extract_document", "take_screenshot", "see_screen", "find_on_screen", "analyze_image",
})


def asked_for(value, instead: str = "") -> str:
    """What the model meant, as text.

    It sends null for a parameter it has nothing to put in, and sometimes a
    number where a word belongs - "type 123". Eight tools raised on that,
    and because run_tool turns an exception into the answer, what he heard
    was "Tool search_web failed: \'NoneType\' object has no attribute
    \'strip\'".

    Whitespace is left exactly as it came: type_text types code, and
    collapsing it would be worse than the bug.
    """
    if value is None:
        return instead
    if isinstance(value, str):
        return value
    if isinstance(value, bool):          # before int: bool is an int
        return instead
    if isinstance(value, (int, float)):
        return str(value)
    return instead


TOOL_AUDIT_LOG: list[dict] = []


def get_recent_audit_log(limit: int = 50) -> list[dict]:
    """Return recent tool execution logs for the HUD Audit panel."""
    return list(reversed(TOOL_AUDIT_LOG[-limit:]))


TOOL_ALIASES: dict[str, object] = {}


def run_tool(name: str, args: dict) -> str:
    t0 = time.time()
    status = "success"
    result = ""
    try:
        fn = FUNCTIONS.get(name) or TOOL_ALIASES.get(name)
        if fn is not None:
            try:
                result = fn(**args)
            except Exception as e:
                status = "error"
                result = f"Tool {name} failed: {e}"
        else:
            # Check REO bridge for 231 advanced tools
            try:
                from .bridge import run_reo_tool, registry, ensure_loaded
                ensure_loaded()
                if name in registry.REGISTRY:
                    result = run_reo_tool(name, args)
                else:
                    status = "error"
                    result = f"Unknown tool {name}."
            except Exception as e:
                status = "error"
                result = f"Tool {name} execution failed: {e}"
    except Exception as e:
        status = "error"
        result = f"Execution exception: {e}"

    duration_ms = round((time.time() - t0) * 1000.0, 1)
    TOOL_AUDIT_LOG.append({
        "timestamp": datetime.datetime.now().strftime("%H:%M:%S"),
        "tool": name,
        "args": args or {},
        "status": status,
        "duration_ms": duration_ms,
        "result": str(result)[:350],
    })
    if len(TOOL_AUDIT_LOG) > 1000:
        TOOL_AUDIT_LOG.pop(0)

    return str(result)
