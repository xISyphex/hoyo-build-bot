# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1400/Cyrene.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Cyrene and her memosprite Demiurge. 141508 is the enhanced Basic ATK; 11415xx are Demiurge's abilities.

Her "Ode to ..." special effect for each Chrysos Heir is ported in Fribbels inside that character's file; here only
the generic effect (non-Chrysos Heirs: DMG dealt) and the Trailblazer (Remembrance) one are ported."""

from ...model import (Ability, Call, CharacterDef, Effect, Eidolon, Hit, IfV, Memo, Not, On, P, Scale, StatAtLeast, T,
                      Tag, Tog, Toggle, Trace)

DEMIURGE = On("memospriteActive")
ENH_BASIC = "{id}08"
MEMO_SKILL = "1{id}01"
MEMO_ODE = "1{id}02"
MEMO_TALENT = "1{id}03"
MEMO_TB = "1{id}13"  # Ode to Genesis (Trailblazer Remembrance)
MEMO_EGO = "1{id}26"  # Ode to Ego: the bounces
CHRYSOS_HEIRS = {"1402", "1403", "1404", "1405", "1406", "1407", "1408", "1409", "1410", "1412", "1413", "1414",
                 "1415", "8007", "8008"}
TRAILBLAZER_REMEMBRANCE = {"8007", "8008"}


def _main_is(ids):
    return lambda ctx: 1.0 if str(ctx.team.main_id).split("b")[0] in ids else 0.0


NOT_HEIR = 1 - Call(_main_is(CHRYSOS_HEIRS), "main character is not a Chrysos Heir")
IS_TB = Call(_main_is(TRAILBLAZER_REMEMBRANCE), "main character is Trailblazer (Remembrance)")
# Minuet of Blooms and Plumes + Ode to Ego bounces (E1: +12; E4: +6% per stack on each bounce)
BOUNCE = P("memo_skill", 0, sid=MEMO_EGO) + IfV(Eidolon(4), 0.06 * Tog("e4BounceStacks"))
BOUNCES = Tog("odeToEgoExtraBounces") + IfV(Eidolon(1), Tog("e1ExtraBounces"))
SPD180 = StatAtLeast("spd", 180)

DEFINITION = CharacterDef(
    id="1415",
    name="Cyrene",
    source="src/lib/conditionals/character/1400/Cyrene.ts",
    abilities={
        "basic": Ability("basic", [
            Hit("crit", Tag.BASIC, hp=P("basic", 0), toughness=10, when=Not(DEMIURGE)),
            Hit("crit", Tag.BASIC, hp=P("basic", 0, sid=ENH_BASIC) + P("basic", 2, sid=ENH_BASIC), toughness=15,
                when=DEMIURGE),
        ]),
        "ult": Ability("ult", [], turn=False),  # summons Demiurge; no damage
        "memo_skill": Ability("memo_skill", [Hit("crit", Tag.MEMO, entity="memo", scale="memo",
                                                 hp=P("memo_skill", 0, sid=MEMO_SKILL) + BOUNCES * BOUNCE,
                                                 toughness=10 + 5 / 3 * BOUNCES)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cr", P("ult", 2), target="self+memo", when=DEMIURGE, as_teammate="main_only", source="Ultimate"),
        Effect("hp%", P("memo_talent", 0, sid=MEMO_TALENT), target="self+memo", when=DEMIURGE,
               as_teammate="main_only", source="Demiurge's Talent"),
        Effect("dmg", P("talent", 1), target="team", when=On("talentDmgBuff"), source="Talent"),
        Effect("true", P("skill", 0), target="team", when=On("zoneActive"), source="Skill (Zone)"),
        Effect("true", 0.06 * Tog("e2TrueDmgStacks"), target="team", when=Eidolon(2) & On("zoneActive"), source="E2"),
        Effect("def_pen", 0.20, target="team", when=Eidolon(6) & On("e6DefPen"), source="E6"),
        # A6 at 180 SPD or more
        Effect("dmg", T(3, 3), target="self+memo", when=Trace(3) & On("traceSpdBasedBuff") & SPD180,
               as_teammate="main_only", source="Trace A6"),
        Effect("res_pen", Scale("spd", T(3, 1), above=T(3, 0), step=1, cap=T(3, 1) * T(3, 2), convertible=False),
               target="self+memo", element="Ice", when=Trace(3) & On("traceSpdBasedBuff") & SPD180,
               as_teammate="main_only", source="Trace A6 (SPD over 180)"),
        Effect("dmg", T(3, 3), target="team", when=Trace(3) & On("cyreneSpdDmg"), as_teammate="teammate_only",
               source="Trace A6"),
        # Demiurge's Memosprite Skill on the main character
        Effect("dmg", P("memo_skill", 1, sid=MEMO_ODE) * NOT_HEIR, target="ally+memo", when=On("specialEffect"),
               as_teammate="teammate_only", source="This Ode, to All Lives"),
        Effect("atk", P("memo_skill", 0, sid=MEMO_TB) * Tog("cyreneHp") * IS_TB, target="ally+memo",
               when=On("specialEffect"), as_teammate="teammate_only", unconvertible=True, source="Ode to Genesis"),
        Effect("cr", P("memo_skill", 1, sid=MEMO_TB) * Tog("cyreneCr") * IS_TB, target="ally+memo",
               when=On("specialEffect"), as_teammate="teammate_only", unconvertible=True, source="Ode to Genesis"),
    ],
    toggles=[
        Toggle("memospriteActive", default=1, text="Demiurge on the field"),
        Toggle("zoneActive", default=1, text="Skill Zone"),
        Toggle("talentDmgBuff", default=1, text="Talent DMG"),
        Toggle("traceSpdBasedBuff", default=1, text="A6: SPD buffs"),
        Toggle("odeToEgoExtraBounces", "slider", default=3, max=3, text="Ode to Ego bounces"),
        Toggle("cyreneSpdDmg", default=0, teammate_default=1, text="A6: Cyrene at 180 SPD (as a teammate)"),
        Toggle("specialEffect", default=0, teammate_default=1, text="Demiurge's Skill on the main character"),
        Toggle("cyreneHp", "slider", default=10000, max=50000, text="Cyrene's HP (as a teammate)"),
        Toggle("cyreneCr", "slider", default=1.00, max=2, text="Demiurge's CRIT Rate (as a teammate)"),
        Toggle("e1ExtraBounces", "slider", default=12, max=12, text="E1: extra bounces"),
        Toggle("e2TrueDmgStacks", "slider", default=2, max=4, text="E2: True DMG stacks"),
        Toggle("e4BounceStacks", "slider", default=24, max=24, text="E4: bounce multiplier stacks"),
        Toggle("e6DefPen", default=1, text="E6: DEF ignore"),
    ],
    rotation=["ult", "memo_skill", "basic", "memo_skill", "basic", "memo_skill"],
    memo=Memo("Demiurge", atk_scale=1.0, def_scale=1.0, hp_scale=1.0, summon=True),
    notes=["The Chrysos Heirs' own Ode effects are not modelled.", "The buff-priority switch is not modelled."],
)
