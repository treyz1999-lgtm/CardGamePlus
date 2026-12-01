import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from database.base import Base
from database.models.user_model import UserModel
from enums.effect_type import EffectType
from enums.rank import Rank
from enums.suit import Suit
from engines.effect_engine import EffectEngine
from engines.game_engine import GameEngine
from models.card import Card
from models.deck import Deck
from models.player import Player
from services.card_service import CardService
from services.effect_service import EffectService
from services.shop_services import ShopService
from services.user_service import UserService
from templates.effect_templates import EFFECT_TEMPLATES
from templates.standard_deck import STANDARD_DECK, DEFAULT_SEARCH_EFFECTS, create_standard_card


class SearchReleaseTests(unittest.TestCase):
    def test_shop_selection_matches_agreed_inventory(self):
        inventory = EFFECT_TEMPLATES[EffectType.SEARCH_DECK]
        expected = {(r, None, None) for r in Rank if r is not Rank.JOKER}
        expected |= {(None, s, None) for s in Suit if s is not Suit.JOKER}
        expected |= {(None, None, e) for e in
                     (EffectType.HEAL, EffectType.RANK_UP, EffectType.DRAW_CARD, EffectType.SEARCH_DECK)}
        for e, ranks in [(EffectType.RANK_UP, range(2, 6)),
                         (EffectType.HEAL, range(2, 6)),
                         (EffectType.DRAW_CARD, range(5, 11)),
                         (EffectType.SEARCH_DECK, [2])]:
            expected |= {(Rank(r), s, e) for r in ranks for s in Suit if s is not Suit.JOKER}
        actual = [t["effect"]["search_criteria"] for t in inventory.values()]
        self.assertEqual(set(actual), expected)
        self.assertEqual(len(actual), len(expected))

    def test_default_assignments_and_fresh_effects(self):
        self.assertEqual(len(DEFAULT_SEARCH_EFFECTS), 40)
        for key, t in STANDARD_DECK.items():
            card = create_standard_card(key, include_default_effects=True)
            if t["rank"] is Rank.ACE:
                self.assertIs(card.effects[0].search_criteria.effect, EffectType.HEAL)
            elif 2 <= t["rank"].value <= 10:
                c = card.effects[0].search_criteria
                self.assertEqual(sum(x is not None for x in (c.rank, c.suit, c.effect)), 1)
            else:
                self.assertEqual(card.effects, [])
        first = create_standard_card("2H", include_default_effects=True)
        second = create_standard_card("2H", include_default_effects=True)
        self.assertIsNot(first.effects[0], second.effects[0])
        self.assertIsNot(first.effects[0].search_criteria, second.effects[0].search_criteria)

    def test_first_match_transfers_exact_instance(self):
        source = create_standard_card("AH", include_default_effects=True)
        target = Card(Suit.CLUBS, Rank.FIVE)
        from models.effect import Effect
        from enums.target import Target
        from enums.trigger import Trigger
        target.add_effect(Effect(EffectType.HEAL, Trigger.ON_PLAY, Target.SELF, 1))
        later = Card(Suit.CLUBS, Rank.FIVE, effects=list(target.effects))
        nonmatch = Card(Suit.SPADES, Rank.TWO)
        player = Player(Deck([nonmatch, target, later]))
        opponent = Player(Deck([]))
        EffectEngine().resolve(player, opponent, [(source, source.effects[0])])
        self.assertEqual(player.deck.cards, [nonmatch, later])
        self.assertEqual(player.hand, [target])
        self.assertIs(player.hand[0], target)
        self.assertEqual(len(player.hand) + player.deck.deck_size, 3)

    def test_no_target_still_allows_normal_play(self):
        source = create_standard_card("AH", include_default_effects=True)
        engine = GameEngine()
        engine.user = Player(Deck([]))
        engine.ai = Player(Deck([]))
        engine.user.hand = [source]
        engine.play_phase(engine.user, engine.ai, source)
        self.assertEqual(engine.user.hand, [])
        self.assertEqual(engine.user.field.cards, [source])
        self.assertEqual(engine.user.actions, 0)
        self.assertEqual(engine.user.deck.cards, [])

    def test_starters_and_purchased_search_survive_reload(self):
        engine = create_engine("sqlite:///:memory:")
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as session:
                users = UserService(session)
                user = users.create_user("release-test", "not-a-login-hash")
                uid = user.user_id
                shop = ShopService(session, users)
                cards = CardService(session, EffectService(session), shop)
                cards.create_starter_collection(uid)
                collection = cards.get_card_collection(uid)
                self.assertEqual(len(collection), 52)
                self.assertEqual(sum(len(c["effects"]) for c in collection), 40)
                cards.create_starter_collection(uid)
                self.assertEqual(len(cards.get_card_collection(uid)), 52)
                shop.purchase_effect(uid, "search_three_hearts_with_heal")
                custom = cards.create_custom_card(uid, "KH", ["search_three_hearts_with_heal"])
                cid = custom.card_id
            with Session(engine) as session:
                shop = ShopService(session, UserService(session))
                cards = CardService(session, EffectService(session), shop)
                restored = cards.get_card(cid)
                self.assertEqual(len(restored.effects), 1)
                criteria = restored.effects[0].search_criteria
                self.assertEqual((criteria.rank, criteria.suit, criteria.effect),
                                 (Rank.THREE, Suit.HEARTS, EffectType.HEAL))
                self.assertTrue(shop.owns_effect(uid, "search_three_hearts_with_heal"))
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
