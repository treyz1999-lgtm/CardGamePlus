"""Focused criteria construction/persistence tests; never uses the game database."""
import unittest
from types import SimpleNamespace

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from database.base import Base
from database.models.user_model import UserModel
from database.models.search_model import SearchCriteriaModel
from enums.effect_type import EffectType
from enums.rank import Rank
from enums.suit import Suit
from enums.target import Target
from enums.trigger import Trigger
from models.effect import Effect
from models.search_criteria import SearchCriteria
from services.card_service import CardService
from services.effect_service import EffectService
from services.shop_services import ShopService
from templates.effect_templates import SEARCH_CRITERIA_TEMPLATES


class SearchCriteriaCreationTests(unittest.TestCase):
    def make_effect(self, criteria):
        return Effect(
            effect_type=EffectType.SEARCH_DECK,
            trigger=Trigger.ON_PLAY,
            target=Target.SELF,
            value=1,
            search_criteria=criteria,
        )

    def test_generated_tuples_create_independent_criteria(self):
        for key, values in SEARCH_CRITERIA_TEMPLATES.items():
            with self.subTest(template=key):
                first = self.make_effect(values)
                second = self.make_effect(values)
                self.assertIsInstance(first.search_criteria, SearchCriteria)
                self.assertEqual(
                    (first.search_criteria.rank, first.search_criteria.suit,
                     first.search_criteria.effect), values
                )
                self.assertIsNot(first.search_criteria, second.search_criteria)
                first.search_criteria.rank = None
                self.assertEqual(second.search_criteria.rank, values[0])

    def test_existing_object_and_no_criteria_remain_supported(self):
        criteria = SearchCriteria(rank=Rank.THREE, suit=Suit.HEARTS)
        self.assertIs(self.make_effect(criteria).search_criteria, criteria)
        self.assertIsNone(self.make_effect(None).search_criteria)

    def test_shop_description_accepts_tuple_template(self):
        template = {"effect": {
            "effect_type": EffectType.SEARCH_DECK, "trigger": Trigger.ON_PLAY,
            "target": Target.SELF, "value": 1,
            "duration": self.make_effect(None).duration, "condition": None,
            "search_criteria": SEARCH_CRITERIA_TEMPLATES["three_hearts"],
        }}
        shop = ShopService(None, None)
        self.assertEqual(
            shop._build_effect_description(template),
            "Search deck for up to 1 card(s)",
        )

    def test_custom_card_criteria_survive_new_database_session(self):
        engine = create_engine("sqlite:///:memory:")
        @event.listens_for(engine, "connect")
        def foreign_keys(dbapi_connection, connection_record):
            dbapi_connection.execute("PRAGMA foreign_keys=ON")

        try:
            Base.metadata.create_all(engine)
            cases = {
                "rank": SEARCH_CRITERIA_TEMPLATES["three"],
                "suit": SEARCH_CRITERIA_TEMPLATES["hearts"],
                "combined": SEARCH_CRITERIA_TEMPLATES["three_hearts"],
                "effect": (None, None, EffectType.HEAL),
                "none": None,
            }
            with Session(engine) as session:
                user = UserModel(username="criteria-test", password_hash="not-a-login-hash")
                session.add(user)
                session.commit()
                user_id = user.user_id

            for key, values in cases.items():
                with self.subTest(criteria=key):
                    template = {"effect": {
                        "effect_type": EffectType.SEARCH_DECK,
                        "trigger": Trigger.ON_PLAY, "target": Target.SELF,
                        "value": 1, "duration": self.make_effect(None).duration,
                        "condition": None, "search_criteria": values,
                    }}
                    # Ownership is not the behavior under test; use a controlled shop.
                    shop = SimpleNamespace(
                        owns_effect=lambda *args: True,
                        get_effect_template=lambda *args: template,
                    )
                    with Session(engine) as session:
                        service = CardService(session, EffectService(session), shop)
                        saved = service.create_custom_card(user_id, "3H", [key])
                        card_id = saved.card_id

                    # A fresh session ensures reconstruction comes from saved rows.
                    with Session(engine) as session:
                        service = CardService(session, EffectService(session), shop)
                        restored = service.get_card(card_id)
                        self.assertEqual(restored.get_rank(), 3)
                        self.assertIs(restored.get_suit(), Suit.HEARTS)
                        self.assertEqual(len(restored.effects), 1)
                        effect = restored.effects[0]
                        self.assertEqual(effect.effect_key, key)
                        self.assertIs(effect.effect_type, EffectType.SEARCH_DECK)
                        if values is None:
                            self.assertIsNone(effect.search_criteria)
                        else:
                            self.assertIsInstance(effect.search_criteria, SearchCriteria)
                            self.assertEqual(
                                (effect.search_criteria.rank, effect.search_criteria.suit,
                                 effect.search_criteria.effect), values
                            )
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()

