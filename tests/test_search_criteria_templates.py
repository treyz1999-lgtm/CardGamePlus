import unittest
from itertools import product

from enums.rank import Rank
from enums.suit import Suit
from enums.effect_type import EffectType
from templates.effect_templates import SEARCH_CRITERIA_TEMPLATES


class SearchCriteriaTemplateTests(unittest.TestCase):
    def test_every_nonempty_combination_exists_once(self):
        expected = set(product((None, *Rank), (None, *Suit), (None, *EffectType)))
        expected.remove((None, None, None))
        self.assertEqual(set(SEARCH_CRITERIA_TEMPLATES.values()), expected)
        self.assertEqual(len(SEARCH_CRITERIA_TEMPLATES), len(expected))

    def test_legacy_keys_and_joker_collision(self):
        self.assertEqual(SEARCH_CRITERIA_TEMPLATES["three"], (Rank.THREE, None, None))
        self.assertEqual(SEARCH_CRITERIA_TEMPLATES["hearts"], (None, Suit.HEARTS, None))
        self.assertEqual(SEARCH_CRITERIA_TEMPLATES["three_hearts"],
                         (Rank.THREE, Suit.HEARTS, None))
        self.assertEqual(SEARCH_CRITERIA_TEMPLATES["joker"], (None, Suit.JOKER, None))
        self.assertEqual(SEARCH_CRITERIA_TEMPLATES["rank_joker"], (Rank.JOKER, None, None))

    def test_effect_combination_examples(self):
        for key, expected in {
            "with_heal": (None, None, EffectType.HEAL),
            "three_with_heal": (Rank.THREE, None, EffectType.HEAL),
            "hearts_with_heal": (None, Suit.HEARTS, EffectType.HEAL),
            "three_hearts_with_heal": (Rank.THREE, Suit.HEARTS, EffectType.HEAL),
        }.items():
            with self.subTest(key=key):
                self.assertEqual(SEARCH_CRITERIA_TEMPLATES[key], expected)


if __name__ == "__main__":
    unittest.main()
