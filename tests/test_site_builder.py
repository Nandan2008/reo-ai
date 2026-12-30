import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from reo.core import fast_path
from reo.core.tools import files, site_builder
from reo.core.tools.site_builder import _slug, add_motion, extract_html, is_app, shortfalls

PAGE = "<!DOCTYPE html><html><head><title>t</title></head><body><section><h1>Hi there</h1>" + "x" * 500 + \
       "</section></body></html>"


class Requests(unittest.TestCase):
    def test_build_requests_go_to_the_site_maker(self):
        for text in ("make a website for a coffee shop called bean there and open it",
                     "create a portfolio website for a photographer named Asha",
                     "build me a to-do list app as a web page", "make a birthday page for my friend Ravi",
                     "design a landing page for my startup", "can you build a site for my gym",
                     "build a snake game", "make a calculator app", "create a quiz about space",
                     "build me an expense tracker", "make a wedding invitation", "build a dashboard for my sales",
                     "I need a website for my bakery called Golden Crust in Hyderabad", "i want a portfolio",
                     "I'd like a landing page for my app", "i need you to build me a quiz",
                     "could you put together something online for my yoga studio Lotus Flow in Pune",
                     "whip up a quiz about cricket", "make a timer app"):
            m = fast_path.match(text)
            self.assertIsNotNone(m, text)
            self.assertEqual(m.tool, "website_build", text)

    def test_other_requests_do_not(self):
        for text in ("make a page in word", "create a file called page.txt", "make a folder called sites",
                     "create a file called app.py", "make it better", "i need you to open chrome", "i want to sleep",
                     "i need a break", "i need a new phone", "set up a timer for 5 minutes",
                     "make a timer for 10 minutes", "set up my printer", "put together a shopping list"):
            m = fast_path.match(text)
            self.assertFalse(m and m.tool == "website_build", text)
        self.assertEqual(fast_path.match("open the calculator app").tool, "apps_open")

    def test_folder_names(self):
        self.assertEqual(_slug("build me a to-do list app as a web page"), "todo-list")
        self.assertEqual(_slug("make a website for a coffee shop called bean there"), "coffee-shop-bean-there")
        self.assertEqual(_slug("A beautiful, responsive website for 'Golden Crust' bakery in Hyderabad, featuring a "
                               "hero"), "golden-crust-bakery-hyderabad")


class Pages(unittest.TestCase):
    def test_html_is_taken_from_a_fenced_reply(self):
        self.assertTrue(extract_html("Here you go:\n```html\n" + PAGE + "\n```\nEnjoy").startswith("<!DOCTYPE"))
        self.assertIsNone(extract_html("Sorry, I can't."))

    def test_weak_pages_are_caught(self):
        self.assertTrue(shortfalls(PAGE))
        good = ("<!DOCTYPE html><html><head><link href='https://fonts.googleapis.com/css2?family=Syne'><style>"
                "@keyframes f{} a:hover{}</style></head><body>" + "<section>" + "words " * 2500 + "</section>" * 1
                ) * 1
        good = good.replace("<section>", "<section></section>" * 4 + "<section>", 1) + "<footer></footer></body></html>"
        self.assertEqual(shortfalls(good), [])
        self.assertTrue(is_app("build a snake game"))
        self.assertTrue(is_app("build me a to-do list"))
        self.assertFalse(is_app("make a website for my bakery"))

    def test_motion_is_added_once(self):
        once = add_motion(PAGE)
        self.assertIn('id="reo-motion"', once)
        self.assertIn('id="reo-motion-js"', once)
        self.assertLess(once.index('id="reo-motion"'), once.index("</head>"))
        self.assertLess(once.index('id="reo-motion-js"'), once.index("</body>"))
        self.assertEqual(add_motion(once), once)

    def test_build_saves_and_checks(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(site_builder, "sites_folder", return_value=Path(tmp)), \
                mock.patch.object(site_builder, "check_page", new=mock.AsyncMock(return_value={"checked": False})), \
                mock.patch.object(site_builder, "_open") as opened:
            out = asyncio.run(site_builder._build(site_builder.SiteArgs(description="a site for my gym", html=PAGE)))
            page = Path(out["path"])
            self.assertEqual(page.parent.name, "gym")
            self.assertIn("reo-motion", page.read_text(encoding="utf-8"))
            opened.assert_called_once()

    def test_new_pages_written_directly_also_move(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(files, "_guard", side_effect=Path):
            new = Path(tmp) / "index.html"
            files._write(files.WriteArgs(path=str(new), content=PAGE))
            self.assertIn("reo-motion", new.read_text(encoding="utf-8"))
            theirs = Path(tmp) / "theirs.html"
            theirs.write_text(PAGE, encoding="utf-8")
            with mock.patch.object(files, "_can_recycle", return_value=False):
                files._write(files.WriteArgs(path=str(theirs), content=PAGE + " ", overwrite=True))
            self.assertNotIn("reo-motion", theirs.read_text(encoding="utf-8"))


class Claims(unittest.TestCase):
    def test_a_reply_that_says_it_acted_is_spotted(self):
        from reo.core.orchestrator import claims_done
        for text in ("Your Lotus Flow studio website is open in your browser.", "I have created the file.",
                     "I've opened Notepad for you.", "Your website is already open in your browser!"):
            self.assertTrue(claims_done(text), text)
        for text in ("Paris is the capital of France.", "Sure! What would you like the site to say?",
                     "Here's a joke: why did the scarecrow win an award?"):
            self.assertFalse(claims_done(text), text)


if __name__ == "__main__":
    unittest.main()
