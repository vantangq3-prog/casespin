import unittest

from cases import get_all_cases
from currency import gram_to_stars, stars_to_gram, CURRENCY_RULES


class CurrencyCatalogTests(unittest.TestCase):
    def test_existing_rate_is_preserved(self):
        self.assertEqual(gram_to_stars("1"), 33)
        self.assertEqual(stars_to_gram(33), 1.00)

    def test_all_builtin_cases_have_both_prices(self):
        cases = get_all_cases()
        self.assertGreater(len(cases), 0)
        for case in cases:
            self.assertIn("price_gram", case, case["id"])
            self.assertIn("price_stars", case, case["id"])
            self.assertGreaterEqual(case["price_gram"], 0)
            self.assertGreaterEqual(case["price_stars"], 0)
            if case["price_gram"] == 0:
                self.assertEqual(case["price_stars"], 0)

    def test_original_tongift_case_prices_convert_to_expected_stars(self):
        prices = {case["id"]: (case["price_gram"], case["price_stars"]) for case in get_all_cases()}
        self.assertEqual(prices, {
            "free": (0.0, 0),
            "marriage": (8.98, 296),
            "egg": (7.5, 248),
            "spider": (12.0, 396),
            "pepe": (5.0, 165),
        })

    def test_case_items_expose_currency_values_when_known(self):
        for case in get_all_cases():
            for item in case["items"]:
                if item.get("kind") == "balance":
                    self.assertIn("value_gram", item)
                    self.assertIn("value_stars", item)
                elif item.get("price_stars") is not None:
                    self.assertIn("value_gram", item)
                    self.assertEqual(item["value_stars"], item["price_stars"])

    def test_internal_minimums_are_point_one(self):
        self.assertEqual(CURRENCY_RULES["GRAM"]["minimum_bet"], "0.1")
        self.assertEqual(CURRENCY_RULES["STARS"]["minimum_bet"], "0.1")
        self.assertEqual(CURRENCY_RULES["STARS"]["telegram_payment_decimals"], 0)


if __name__ == "__main__":
    unittest.main()
