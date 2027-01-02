"""v10 examples for the three places v9 slipped.

1. Typing what was asked for (a poem, a letter) into Notepad's editor by its ref.
2. A question answered from the web: open the search, read the page, then answer from what it says.
3. Files already written: open them before saying they're open (the history is shown, not learned).

Every task uses the MULTI shape: {"user", "steps": [(tool, args, result)], "reply"}.
"history": n means the first n steps are context only.
"""
from __future__ import annotations

from scripts.core_examples import NOTEPAD


def _g(q: str) -> str:
    return "https://www.google.com/search?q=" + q.replace(" ", "+")


def _typed(text: str) -> dict:
    return {"typed_chars": len(text), "into": "Text editor"}


_TYPE = [
    ("open notepad and write a poem about the sea",
     "The sea rolls in with silver light,\nIt hums a song from day to night.\nThe gulls fly low, the waves run free,\nAnd every shell remembers me.\n",
     "Done. Notepad is open with a short poem about the sea."),
    ("open notepad and write a short story about a lost cat",
     "Milo slipped out through the open gate one rainy evening.\nHe wandered past the bakery, the bus stop and the old temple.\nWhen the rain stopped, he followed the smell of fish home,\nand curled up on the doorstep as if nothing had happened.\n",
     "Wrote a short story about Milo the lost cat in Notepad."),
    ("open notepad and write a leave letter to my manager",
     "Dear Sir/Madam,\n\nI would like to request leave from Monday to Wednesday next week for a family function.\nI will finish my pending work before I leave and stay reachable by phone.\n\nThank you,\n",
     "Your leave letter is typed into Notepad. Add your name at the end before sending it."),
    ("open notepad and write a poem about winter",
     "Soft white flakes come drifting down,\nA quiet coat for every town.\nThe kettle sings, the fire glows,\nAnd winter tiptoes on its toes.\n",
     "Notepad is open with a poem about winter."),
    ("open notepad and write my to do list: call mom, pay rent, buy fruits",
     "Call mom\nPay rent\nBuy fruits\n",
     "Your to-do list is in Notepad: call mom, pay rent and buy fruits."),
    ("open notepad and write a birthday wish for my friend",
     "Happy birthday! May this year bring you big laughs, good health\nand every little thing you've been hoping for. Have the best day!\n",
     "Typed a birthday wish into Notepad."),
    ("open notepad and write four lines about the moon",
     "The moon climbs up the evening sky,\nA lamp that never asks us why.\nIt lights the road, it lights the sea,\nAnd keeps a watch on you and me.\n",
     "Wrote four lines about the moon in Notepad."),
    ("open notepad and write a thank you note to my teacher",
     "Dear Teacher,\n\nThank you for your patience and for every lesson this year.\nYou made hard things feel easy, and I learned more than I expected.\n\nWith thanks,\n",
     "Your thank-you note is in Notepad."),
    ("open notepad and write a python program that adds two numbers",
     "a = float(input(\"First number: \"))\nb = float(input(\"Second number: \"))\nprint(\"Sum:\", a + b)\n",
     "Notepad is open with a Python program that adds two numbers."),
]

TYPE_TASKS = [{"user": u, "steps": [("apps_open", {"name": "notepad"}, {"opened": "notepad"}),
                                    ("ui_snapshot", {}, NOTEPAD),
                                    ("ui_type", {"text": t, "ref": "e3"}, _typed(t))],
               "reply": r} for u, t, r in _TYPE]
# The same requests from the step after the snapshot, so the typing turn gets extra weight.
TYPE_TASKS += [dict(t, history=2) for t in TYPE_TASKS]


_SEARCH = [
    ("who is the ceo of microsoft", "ceo of microsoft",
     "Satya Nadella - Chairman and CEO of Microsoft since February 2014. Microsoft Corporation, Redmond, Washington.",
     "Satya Nadella is the CEO of Microsoft. He has led it since 2014."),
    ("who is the ceo of google", "ceo of google",
     "Sundar Pichai is the CEO of Google and its parent company Alphabet. He became Google's CEO in 2015.",
     "Sundar Pichai is the CEO of Google, and of its parent company Alphabet."),
    ("who founded amazon", "who founded amazon",
     "Amazon was founded by Jeff Bezos in July 1994 in Bellevue, Washington, as an online bookstore.",
     "Jeff Bezos founded Amazon in 1994. It started as an online bookstore."),
    ("what is the capital of australia", "capital of australia",
     "Canberra is the capital city of Australia. Sydney is the largest city.",
     "The capital of Australia is Canberra, not Sydney."),
    ("what is the tallest building in the world", "tallest building in the world",
     "Burj Khalifa, Dubai - 828 metres (2,717 ft). Tallest building in the world since 2010.",
     "The tallest building in the world is the Burj Khalifa in Dubai, at 828 metres."),
    ("who won the 2023 cricket world cup", "2023 cricket world cup winner",
     "Australia won the 2023 ICC Men's Cricket World Cup, beating India by 6 wickets in the final at Ahmedabad.",
     "Australia won the 2023 Cricket World Cup. They beat India by 6 wickets in the final."),
    ("how far is the moon from earth", "distance from earth to moon",
     "The average distance from Earth to the Moon is about 384,400 km (238,855 miles).",
     "The Moon is about 384,400 kilometres from Earth on average."),
    ("what is the dollar to rupee rate", "usd to inr",
     "1 United States Dollar equals 85.62 Indian Rupee. Updated a few minutes ago.",
     "One US dollar is about 85.6 rupees right now."),
    ("who wrote harry potter", "who wrote harry potter",
     "Harry Potter is a series of seven fantasy novels written by British author J. K. Rowling. The first book came out in 1997.",
     "J. K. Rowling wrote the Harry Potter books. The first one came out in 1997."),
    ("who is the ceo of tesla", "ceo of tesla",
     "Elon Musk - CEO of Tesla, Inc. He has led the company since 2008.",
     "Elon Musk is the CEO of Tesla."),
    ("what is the gold rate today", "gold rate today",
     "Gold rate today in India: 24K gold Rs 7,842 per gram, 22K gold Rs 7,188 per gram.",
     "24 carat gold is about 7,842 rupees a gram today, and 22 carat is about 7,188."),
    ("when did india get independence", "when did india get independence",
     "India gained independence from British rule on 15 August 1947.",
     "India became independent on 15 August 1947."),
    ("who is the founder of infosys", "founder of infosys",
     "Infosys was founded in 1981 by N. R. Narayana Murthy and six other engineers in Pune.",
     "N. R. Narayana Murthy founded Infosys in 1981, with six other engineers."),
]

SEARCH_TASKS = []
for _u, _q, _text, _r in _SEARCH:
    _url = _g(_q)
    _title = f"{_q} - Google Search"
    SEARCH_TASKS.append({"user": _u, "steps": [
        ("browser_open", {"url": _url}, {"url": _url, "title": _title}),
        ("browser_read", {}, {"title": _title, "text": _text})], "reply": _r})
# Again from the step after the page opened: read it next, don't answer from memory.
SEARCH_TASKS += [dict(t, history=1) for t in SEARCH_TASKS]


def _wrote(folder: str, files: list[str]) -> list[tuple]:
    steps = [("files_mkdir", {"path": folder}, {"created": folder})]
    for f in files:
        p = f"{folder}/{f}"
        body = "<!DOCTYPE html>..." if f.endswith(".html") else ("body{}" if f.endswith(".css") else "//")
        steps.append(("files_write", {"path": p, "content": body}, {"written": p}))
    return steps


_OPEN = [
    ("make me a website for my tea stall", "~/Desktop/tea-stall-site", ["index.html", "styles.css", "script.js"],
     "Your tea stall website is ready. I've opened it in your browser."),
    ("make a web page for my study notes", "~/Desktop/study-notes", ["index.html"],
     "Your study notes page is open now."),
    ("create a landing page for my app", "~/Documents/app-landing", ["index.html", "styles.css"],
     "The landing page for your app is open."),
    ("build a simple page with my contact details", "~/Desktop/contact-page", ["index.html"],
     "Your contact page is open in the browser."),
    ("make a page for our cricket team", "~/Desktop/cricket-team", ["index.html", "styles.css", "script.js"],
     "Your cricket team's page is ready and open."),
    ("write an html page that says hello world", "~/Desktop/hello-page", ["index.html"],
     "The hello world page is open."),
    ("make a website for my tuition classes", "~/Desktop/tuition-site", ["index.html", "styles.css"],
     "Your tuition website is open now."),
    ("create a recipe page for my mom's biryani", "~/Desktop/biryani-recipe", ["recipe.html"],
     "The biryani recipe page is open."),
]

OPEN_TASKS = []
for _u, _folder, _files, _r in _OPEN:
    _steps = _wrote(_folder, _files)
    _page = f"{_folder}/{_files[0]}"
    OPEN_TASKS.append({"user": _u, "steps": _steps + [("files_open", {"path": _page}, {"opened": _page})],
                       "reply": _r, "history": len(_steps)})
# If opening fails, say it's saved and where; never claim it's open.
OPEN_TASKS.append({"user": "make a web page for my poems", "history": 2,
                   "steps": _wrote("~/Desktop/poems-page", ["index.html"]) + [
                       ("files_open", {"path": "~/Desktop/poems-page/index.html"}, {"error": "No app is set to open this file."})],
                   "reply": "I saved the page as index.html in the poems-page folder on your Desktop, but I couldn't open it. Double-click it there to see it."})

FIX_TASKS = TYPE_TASKS + SEARCH_TASKS + OPEN_TASKS
