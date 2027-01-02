import json
import re
import unittest

from reo.core.tools.site_apps import APPS, app_html, builtin_app, quiz_questions, title_for
from reo.core.tools.site_builder import add_motion
from reo.core.tools.site_templates import (PHOTOS, extract_app, is_personal, parse_content, photos_for, render_site,
                                           theme_for, wrap_app)

CONTENT = {
    "name": "Lotus Flow", "kind": "yoga studio", "tagline": "Pune's calm corner", "headline": "Find your peace",
    "subline": "Classes for every body.", "cta": "Book a class",
    "about": {"title": "Our story", "text": "Founded in 2019.", "points": ["Small classes", "Expert teachers"]},
    "stats": [{"value": "1,200", "suffix": "+", "label": "Students"}, {"value": "6", "label": "Teachers"},
              {"value": "", "label": "Empty"}],
    "items_title": "Our Classes",
    "items": [{"name": "Hatha", "text": "Gentle", "price": "₹400", "tag": "slow"},
              {"name": "Vinyasa", "text": "Flowing", "price": "₹500", "tag": "fast"},
              {"name": "Yin", "text": "Deep", "price": "₹450", "tag": "slow"}],
    "features": [{"icon": "hear", "title": "Certified teachers", "text": "All trained"}],
    "testimonials": [{"quote": "Lovely <b>place</b>", "name": "Sara", "role": "Student"}],
    "contact": {"address": "Koregaon Park, Pune", "phone": "+91 98200 00000"},
}


class Choosing(unittest.TestCase):
    def test_themes_fit_the_subject(self):
        self.assertEqual(theme_for("a website for my bakery"), "warm")
        self.assertEqual(theme_for("yoga studio in Pune"), "calm")
        self.assertEqual(theme_for("birthday page for Ravi"), "vibrant")
        self.assertEqual(theme_for("my gym"), "bold")
        self.assertEqual(theme_for("something else"), "fresh")

    def test_photos_fit_the_subject_and_are_never_missing(self):
        self.assertIn(photos_for("yoga studio")[0], PHOTOS["yoga"][1])
        self.assertIn(photos_for("a bakery called Golden Crust")[0], PHOTOS["bakery"][1])
        self.assertTrue(photos_for("zzz"))
        self.assertNotIn("1621236378699-8599fac6e1d7", json.dumps(PHOTOS))  # it no longer loads

    def test_personal_pages_are_spotted(self):
        self.assertTrue(is_personal("make a birthday page for my friend Ravi"))
        self.assertTrue(is_personal("a wedding invitation for Priya and Arjun"))
        self.assertFalse(is_personal("a website for my bakery"))

    def test_built_in_apps(self):
        self.assertEqual(builtin_app("build a snake game"), "snake")
        self.assertEqual(builtin_app("build me a to-do list app as a web page"), "todo")
        self.assertEqual(builtin_app("create a quiz about space"), "quiz")
        self.assertEqual(builtin_app("build me an expense tracker"), "expenses")
        self.assertEqual(builtin_app("i need a calculator in the browser"), "calculator")
        self.assertIsNone(builtin_app("build a bmi calculator page"))
        self.assertEqual(title_for("build me an expense tracker", "x"), "Expense tracker")
        self.assertEqual(title_for("build a pomodoro timer web app", "x"), "Pomodoro timer")
        for name, _, code in APPS:
            if code:
                self.assertIn('id="app"', code, name)
                self.assertIn("<script>", code, name)


class Reading(unittest.TestCase):
    def test_json_is_found_in_a_messy_reply(self):
        self.assertEqual(parse_content('Sure!\n```json\n{"name": "A", "items": [1, 2,],}\n```'),
                         {"name": "A", "items": [1, 2]})
        self.assertEqual(parse_content("no json here"), {})

    def test_quiz_keeps_only_good_questions(self):
        reply = json.dumps({"title": "Space", "questions": [
            {"q": "Closest planet to the Sun?", "options": ["Venus", "Mercury", "Mars", "Earth"], "answer": 1},
            {"q": "Broken", "options": ["only one"], "answer": 0},
            {"q": "Red planet?", "options": ["Mars", "Venus"], "answer": "Mars"},
            {"q": "Out of range", "options": ["a", "b"], "answer": 5}]})
        title, qs = quiz_questions(reply)
        self.assertEqual(title, "Space")
        self.assertEqual([q["answer"] for q in qs], [1, 0])
        self.assertIn("Mercury", app_html("quiz", qs))
        self.assertIn("Red Planet", app_html("quiz", []))  # general questions when none came back


class Rendering(unittest.TestCase):
    def test_a_full_site_from_content(self):
        page = render_site(CONTENT, "make a website for my yoga studio Lotus Flow in Pune")
        self.assertIn("Find your peace", page)
        self.assertIn("₹400", page)
        self.assertIn("Lovely &lt;b&gt;place&lt;/b&gt;", page)  # the brain's words are escaped
        self.assertIn("data-count='1200'", page)
        self.assertNotIn("Empty", page)  # a stat with no number is left out
        self.assertIn("🎓", page)  # a word where an emoji belongs is replaced
        self.assertIn("data-f='slow'", page)  # shared tags give filters
        self.assertIn("images.unsplash.com", page)
        self.assertIn("fonts.googleapis.com", page)
        self.assertEqual(page.count("<section"), 6)

    def test_features_that_repeat_the_items_are_dropped(self):
        copy = dict(CONTENT, features=[{"title": "Hatha", "text": "x"}, {"title": "Yin", "text": "y"}])
        self.assertNotIn("class='features'", render_site(copy, "yoga studio"))
        self.assertIn("class='features'", render_site(CONTENT, "yoga studio"))

    def test_a_couple_keeps_both_names(self):
        page = render_site(dict(CONTENT, name="Priya and Arjun"), "a wedding invitation for Priya and Arjun")
        self.assertIn("Send Priya and Arjun some love", page)

    def test_nothing_from_the_brain_still_gives_a_whole_page(self):
        page = render_site({}, "make a website for my bakery called Golden Crust in Hyderabad")
        self.assertIn("Golden Crust", page)
        self.assertIn("<footer", page)
        self.assertIn('id="reo-motion"', add_motion(page))

    def test_a_personal_page_has_no_business_parts(self):
        content = dict(CONTENT, name="Ravi", stats=[{"value": "5", "label": "Children"}, {"value": "3", "label": "x"}],
                       plans=[{"name": "Gold", "price": "₹1"}], contact={"address": "123 Happy Lane"})
        page = render_site(content, "make a birthday page for my friend Ravi")
        self.assertNotIn("123 Happy Lane", page)
        self.assertNotIn("Children", page)
        self.assertNotIn("Gold", page)
        self.assertIn("id='wish'", page)
        self.assertIn("reoConfetti", page)

    def test_an_app_from_a_small_model_is_put_in_order(self):
        raw = ("<style>body{background:#222} #app{color:red}</style><script>document.getElementById('app')"
               ".append('x'); /* track spending by category and month, saved in this browser */</script><div id=\"app\"><h2>Spending</h2></div>")
        page = wrap_app(extract_app(raw), "build me an expense tracker", "Expense tracker")
        body = page.split("<main", 1)[1]
        self.assertLess(body.index('id="app"'), body.index("<script>"))  # the markup is there before the script
        self.assertNotIn("background:#222", page)
        self.assertIn("#app{color:red}", page)
        self.assertTrue(re.search(r"<h1[^>]*>Expense tracker</h1>", page))


if __name__ == "__main__":
    unittest.main()
