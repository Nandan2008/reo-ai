"""Dragging and drawing with the mouse: pictures, shapes kept inside the canvas, and paint requests."""

import math
import unittest

from reo.core import fast_path, tools
from reo.core.policy import Tier
from reo.core.tools import drawing


class PictureTests(unittest.TestCase):
    def test_subjects_find_their_picture(self):
        for subject, name in (("a house", "house"), ("a red car", "car"), ("the mountains", "mountains"),
                              ("a nice flower", "flower"), ("smiley face", "smiley face"), ("boat", "boat")):
            self.assertEqual(drawing.picture_for(subject)[0], name, subject)

    def test_something_picks_a_picture(self):
        for subject in ("something", "anything", "", "a picture"):
            name, shapes = drawing.picture_for(subject)
            self.assertIn(name, drawing.PICTURES)
            self.assertTrue(shapes)

    def test_unknown_subject_is_none(self):
        self.assertIsNone(drawing.picture_for("a dragon"))
        self.assertIn("dragon", drawing.cannot_paint("a dragon"))

    def test_every_picture_stays_on_the_canvas(self):
        for name, make in drawing.PICTURES.items():
            for shape in make():
                for x, y in drawing._outline(shape, 1.6):
                    self.assertTrue(-5 <= x <= 105 and -5 <= y <= 105, (name, x, y))


class ShapeTests(unittest.TestCase):
    def test_rect_is_closed(self):
        pts = drawing._outline(drawing.Shape(kind="rect", x=10, y=10, w=20, h=10), 1.0)
        self.assertEqual(pts[0], pts[-1])
        self.assertEqual(len(pts), 5)

    def test_circle_is_round_on_a_wide_canvas(self):
        pts = drawing._outline(drawing.Shape(kind="circle", x=50, y=50, r=10), 2.0)
        top = min(y for _, y in pts)
        self.assertAlmostEqual(50 - top, 20, delta=0.5)  # 10 percent of the width is 20 percent of the height
        self.assertLess(math.dist(pts[0], pts[-1]), 0.01)

    def test_points_are_clamped_inside_the_area(self):
        area = drawing._Area(100, 100, 1000, 500)
        self.assertEqual(area.px((-50, 200)), (115, 592))

    def test_bad_line_is_refused(self):
        with self.assertRaises(ValueError):
            drawing.Shape(kind="line", points=[[1, 2]])


class ToolTests(unittest.TestCase):
    def test_tools_are_registered(self):
        if "paint_picture" not in tools.REGISTRY:
            self.skipTest("drawing is Windows only")
        for name in ("ui_drag", "ui_draw", "paint_picture"):
            self.assertEqual(tools.REGISTRY[name].tier, Tier.T2)
        args = tools.REGISTRY["ui_draw"].validate({"shapes": [{"kind": "circle", "x": 50, "y": 50, "r": 10}]})
        self.assertEqual(args.shapes[0].kind, "circle")

    def test_paint_requests_are_instant(self):
        for text, subject in (("paint something", "something"), ("draw a house", "a house"),
                              ("open paint and draw a house", "a house"), ("draw me a flower", "a flower"),
                              ("paint a red car in paint", "a red car"), ("draw", "something")):
            m = fast_path.match(text)
            self.assertEqual((m.tool, m.args), ("paint_picture", {"subject": subject}), text)


if __name__ == "__main__":
    unittest.main()
