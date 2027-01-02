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


class TopicPageTests(unittest.TestCase):
    """A page about a famous person or thing: true facts and real photos, and none of a shop's parts."""

    FACTS = ("Enzo Ferrari (1898-1988) founded Scuderia Ferrari in 1929. Ferrari won nine World Drivers' "
             "Championships and 8 World Constructors' Championships during his lifetime. The 125 S of 1947 ...")
    CONTENT = {
        "name": "Enzo Ferrari", "kind": "founder of Ferrari", "headline": "The man behind the red car",
        "about": {"title": "The Commendatore", "text": "A made-up retelling.",
                  "points": ["Founded Scuderia Ferrari in 1929", "Won 23 championships"]},
        "stats": [{"value": "9", "label": "Drivers' titles"}, {"value": "8", "label": "Constructors' titles"},
                  {"value": "1947", "label": "First road car"}, {"value": "23", "label": "Invented number"}],
        "timeline": [{"year": "1898", "text": "Born in Modena"}, {"year": "1929", "text": "Founds Scuderia Ferrari"},
                     {"year": "1666", "text": "A date that is not in the article"}],
        "items_title": "Legendary cars",
        "items": [{"name": "Ferrari 250 GTO", "text": "A wrong line from the brain", "tag": "classic"},
                  {"name": "Ferrari F40", "text": "Its own line", "tag": "modern"}],
        "testimonials": [{"quote": "Best shop ever", "name": "Rajesh"}],
        "contact": {"address": "Ferrari World, Bengaluru", "email": "info@ferrari.com", "phone": "+91 80 4962 5000"},
        "_photos": {"subject": "https://upload.wikimedia.org/enzo.jpg",
                    "items": ["https://upload.wikimedia.org/250gto.jpg", ""]},
        "_item_text": ["The Ferrari 250 GTO is a V12 grand tourer produced from 1962 to 1964.", ""],
        "_source": "https://en.wikipedia.org/wiki/Enzo_Ferrari", "_facts": FACTS,
        "_lead": "Enzo Ferrari was an Italian racing driver and entrepreneur. He founded Scuderia Ferrari.",
    }

    def test_the_subject_is_found_in_the_request(self):
        from reo.core.tools.site_templates import topic_subject
        cases = {
            "build me a site based on enzo ferrari as he is the creator of ferrari and also display about the ferrari cars":
                "Enzo Ferrari",
            "make a website about the history of the taj mahal": "Taj Mahal",
            "make a fan site for Lionel Messi": "Lionel Messi",
            "a tribute to A. P. J. Abdul Kalam": "A. P. J. Abdul Kalam",
            "make a site about the life of mahatma gandhi": "Mahatma Gandhi",
        }
        for request, subject in cases.items():
            self.assertEqual(topic_subject(request), subject, request)
        for request in ("create a page about my bakery", "make a website about our yoga studio",
                        "make a website about a cafe", "make a website for my flower shop Petal Lane in Pune",
                        "make a birthday page for my brother Karan"):
            self.assertEqual(topic_subject(request), "", request)

    def test_no_shop_parts_and_only_checked_facts(self):
        from reo.core.tools.site_templates import render_topic
        page = render_topic(self.CONTENT, "make a website about enzo ferrari")
        for shop in ("info@ferrari.com", "Bengaluru", "+91", "Best shop ever", "What people say", "<form"):
            self.assertNotIn(shop, page)
        self.assertIn("data-count='9'", page)
        self.assertNotIn("data-count='1947'", page)  # a year is not a counter
        self.assertNotIn("data-count='23'", page)    # a number the article does not give
        self.assertIn("Born in Modena", page)
        self.assertNotIn("1666", page)               # a date the article does not give
        self.assertNotIn("Won 23 championships", page)
        self.assertIn("Italian racing driver and entrepreneur", page)  # Wikipedia's opening, not the retelling
        self.assertNotIn("A made-up retelling", page)
        self.assertIn("produced from 1962 to 1964", page)  # the car's own Wikipedia line
        self.assertNotIn("A wrong line from the brain", page)
        self.assertIn("Its own line", page)               # kept where Wikipedia had nothing
        self.assertIn("https://upload.wikimedia.org/250gto.jpg", page)
        self.assertIn("Wikipedia", page)                  # credit for the facts and photos

    def test_a_thin_answer_still_gives_a_whole_page(self):
        from reo.core.tools.site_templates import render_topic
        page = render_topic({}, "make a website about the taj mahal")
        self.assertIn("<h1", page)
        self.assertIn("Taj Mahal", page)


if __name__ == "__main__":
    unittest.main()
