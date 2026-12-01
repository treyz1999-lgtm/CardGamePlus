
from enums.suit import Suit
from enums.effect_duration import EffectDuration
from enums.effect_type import EffectType
from enums.target import Target
from enums.trigger import Trigger
from enums.rank import Rank

def _generate_search_templates() -> dict:
    """Generate every nonempty rank/suit/effect criteria combination.

    Existing rank/suit keys are retained. Rank.JOKER uses rank_joker
    because the legacy joker key already refers to Suit.JOKER.
    Availability in the shop is configured separately in EFFECT_TEMPLATES.
    """
    templates = {}

    for rank in (None, *Rank):
        for suit in (None, *Suit):
            for effect_type in (None, *EffectType):
                if rank is None and suit is None and effect_type is None:
                    continue

                parts = []
                if rank is not None:
                    parts.append(
                        "rank_joker"
                        if rank is Rank.JOKER and suit is None
                        else rank.name.lower()
                    )
                if suit is not None:
                    parts.append(suit.name.lower())
                if effect_type is not None:
                    parts.append(f"with_{effect_type.name.lower()}")

                key = "_".join(parts)
                if key in templates:
                    raise ValueError(f"Duplicate search criteria key: {key}")
                templates[key] = (rank, suit, effect_type)

    return templates


SEARCH_CRITERIA_TEMPLATES = _generate_search_templates()


EFFECT_TEMPLATES = {

    EffectType.HEAL: {

        "heal_1": {
            "cost": 50,
            "effect": {
                "effect_type": EffectType.HEAL,
                "trigger": Trigger.ON_PLAY,
                "target": Target.SELF,
                "value": 1,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": None,
            },
        },

        "heal_2": {
            "cost": 100,
            "effect": {
                "effect_type": EffectType.HEAL,
                "trigger": Trigger.ON_PLAY,
                "target": Target.SELF,
                "value": 2,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": None,
            },
        },

        "heal_3": {
            "cost": 200,
            "effect": {
                "effect_type": EffectType.HEAL,
                "trigger": Trigger.ON_PLAY,
                "target": Target.SELF,
                "value": 3,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": None,
            },
        },
    },

    EffectType.DRAW_CARD: {

        "draw_1": {
            "cost": 100,
            "effect": {
                "effect_type": EffectType.DRAW_CARD,
                "trigger": Trigger.ON_PLAY,
                "target": Target.SELF,
                "value": 1,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": None,
            },
        },

        "draw_2": {
            "cost": 225,
            "effect": {
                "effect_type": EffectType.DRAW_CARD,
                "trigger": Trigger.ON_PLAY,
                "target": Target.SELF,
                "value": 2,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": None,
            },
        },

        "draw_3": {
            "cost": 450,
            "effect": {
                "effect_type": EffectType.DRAW_CARD,
                "trigger": Trigger.ON_PLAY,
                "target": Target.SELF,
                "value": 3,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": None,
            },
        },
    },

    EffectType.RANK_UP: {

        "rank_up_1": {
            "cost": 50,
            "effect": {
                "effect_type": EffectType.RANK_UP,
                "trigger": Trigger.ON_PLAY,
                "target": Target.SELF,
                "value": 1,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": None,
            },
        },

        "rank_up_2": {
            "cost": 100,
            "effect": {
                "effect_type": EffectType.RANK_UP,
                "trigger": Trigger.ON_PLAY,
                "target": Target.SELF,
                "value": 2,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": None,
            },
        },

        "rank_up_5": {
            "cost": 300,
            "effect": {
                "effect_type": EffectType.RANK_UP,
                "trigger": Trigger.ON_PLAY,
                "target": Target.SELF,
                "value": 5,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": None,
            },
        },

        "rank_up_10": {
            "cost": 800,
            "effect": {
                "effect_type": EffectType.RANK_UP,
                "trigger": Trigger.ON_PLAY,
                "target": Target.SELF,
                "value": 10,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": None,
            },
        },
        "rank_up_100": {
            "cost": 8000,
            "effect": {
                "effect_type": EffectType.RANK_UP,
                "trigger": Trigger.ON_PLAY,
                "target": Target.SELF,
                "value": 100,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": None,
            },
        },
    },


    EffectType.STUN: {

        "stun": {
            "cost": 500,
            "effect": {
                "effect_type": EffectType.STUN,
                "trigger": Trigger.ON_DEATH,
                "target": Target.OPPONENT,
                "value": 1,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": None,
            },
        },
    },
}

# Release inventory is intentionally smaller than the full criteria catalogue.
# Stun searches and Joker criteria are excluded from this release.
def _generate_shop_search_effects() -> dict:
    standard_ranks = [rank for rank in Rank if rank is not Rank.JOKER]
    standard_suits = [suit for suit in Suit if suit is not Suit.JOKER]
    supported_effects = [
        EffectType.RANK_UP, EffectType.HEAL,
        EffectType.DRAW_CARD, EffectType.SEARCH_DECK,
    ]
    keys = [rank.name.lower() for rank in standard_ranks]
    keys += [suit.name.lower() for suit in standard_suits]
    keys += [f"with_{effect.name.lower()}" for effect in supported_effects]

    combinations = [
        (EffectType.RANK_UP, range(2, 6)),
        (EffectType.HEAL, range(2, 6)),
        (EffectType.DRAW_CARD, range(5, 11)),
        (EffectType.SEARCH_DECK, [2]),
    ]
    for effect_type, ranks in combinations:
        for value in ranks:
            for suit in standard_suits:
                keys.append(
                    f"{Rank(value).name.lower()}_{suit.name.lower()}"
                    f"_with_{effect_type.name.lower()}"
                )

    return {
        f"search_{key}": {
            "cost": 100,  # Initial uniform price; gameplay balancing can follow.
            "effect": {
                "effect_type": EffectType.SEARCH_DECK,
                "trigger": Trigger.ON_PLAY,
                "target": Target.SELF,
                "value": 1,
                "duration": EffectDuration.IMMEDIATE,
                "condition": None,
                "search_criteria": SEARCH_CRITERIA_TEMPLATES[key],
            },
        }
        for key in keys
    }


EFFECT_TEMPLATES[EffectType.SEARCH_DECK] = _generate_shop_search_effects()
