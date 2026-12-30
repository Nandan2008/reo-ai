"""Clicking a buy, pay or order button always asks first, in every mode, whatever the brain decides."""

import unittest

from reo.core import tools
from reo.core.policy import Tier, decide, spends_money
from reo.core.tools import browser, computer


class SpendsMoneyTests(unittest.TestCase):
    def test_spending_labels(self):
        for label in ("Buy now", "Pay ₹499", "Place your order", "Proceed to Pay", "Book now", "Confirm booking",
                      "Reserve", "Pay with PayPal", "Complete purchase", "Donate", "Buy it again", "BUY NOW"):
            self.assertIsNotNone(spends_money(label), label)

    def test_ordinary_labels(self):
        for label in ("Add to cart", "Payment methods", "Buyer protection", "Proceed to checkout", "Subscribe",
                      "Search", "PayPal", "All rights reserved", "Sign in", "", "Next"):
            self.assertIsNone(spends_money(label), label)


class ClickTests(unittest.TestCase):
    def setUp(self):
        browser._labels.clear()
        computer._names.clear()

    def tearDown(self):
        browser._labels.clear()
        computer._names.clear()

    def _tier(self, name, args):
        tool = tools.REGISTRY[name]
        return tool.classify_call(tool.validate(args))

    def test_browser_buy_button_asks_in_every_mode(self):
        browser._labels.update({"b4": "Black headphones - Rs 1,499", "b7": "Buy now"})
        tier, reason = self._tier("browser_click", {"ref": "b7"})
        self.assertEqual(tier, Tier.T3)
        self.assertIn("Buy now", reason)
        for mode in ("guarded", "trusted", "autopilot"):
            self.assertEqual(decide("browser_click", tier, reason, tainted=False, session_grants={"browser_click"},
                                    autonomy=mode).action, "ask", mode)

    def test_browser_ordinary_link_is_unchanged(self):
        browser._labels.update({"b4": "Black headphones - Rs 1,499"})
        self.assertEqual(self._tier("browser_click", {"ref": "b4"})[0], Tier.T2)
        self.assertEqual(self._tier("browser_click", {"ref": "b9"})[0], Tier.T2)  # not in the snapshot

    def test_browser_summary_names_the_button(self):
        browser._labels.update({"b7": "Buy now"})
        tool = tools.REGISTRY["browser_click"]
        self.assertIn("Buy now", tool.summary(tool.validate({"ref": "b7"})))

    def test_desktop_pay_button_asks(self):
        if "ui_click" not in tools.REGISTRY:
            self.skipTest("desktop control is not available on this platform")
        computer._names.update({"e3": "Pay now", "e4": "Cancel"})
        self.assertEqual(self._tier("ui_click", {"ref": "e3"})[0], Tier.T3)
        self.assertEqual(self._tier("ui_click", {"ref": "e4"})[0], Tier.T2)

    def test_chrome_buy_selector_asks(self):
        self.assertEqual(self._tier("chrome_click", {"selector": "#buy-now"})[0], Tier.T3)
        self.assertEqual(self._tier("chrome_click", {"selector": "button.place-order"})[0], Tier.T3)
        self.assertEqual(self._tier("chrome_click", {"selector": "#search"})[0], Tier.T1)


if __name__ == "__main__":
    unittest.main()
