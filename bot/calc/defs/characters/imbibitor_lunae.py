# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/ImbibitorLunae.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Dan Heng • Imbibitor Lunae. His Basic ATK is enhanced 0-3 times: Transcendence (121308), Divine Spear (121310) and
Fulgurant Leap (121312); their main-target multipliers are used, as in Fribbels. Fribbels' beta "EX1" Follow-up ATK
is not ported."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, Min, On, P, T, Tag, Tog, TogAtLeast, Toggle, Trace

N = Tog("basicEnhanced")
BASIC = IfV(TogAtLeast("basicEnhanced", 3), P("basic", 0, sid="{id}12"),
            IfV(TogAtLeast("basicEnhanced", 2), P("basic", 0, sid="{id}10"),
                IfV(TogAtLeast("basicEnhanced", 1), P("basic", 0, sid="{id}08"), P("basic", 0))))

DEFINITION = CharacterDef(
    id="1213",
    name="Dan Heng • Imbibitor Lunae",
    source="src/lib/conditionals/character/1200/ImbibitorLunae.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=BASIC, toughness=10 + 10 * N)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        # A6 "Jolt Anew": CRIT DMG against Imaginary-weak enemies
        Effect("cd", T(3, 0), when=Trace(3) & On("enemyImaginaryWeak"), as_teammate="main_only", source="Trace A6"),
        Effect("cd", P("skill", 0) * Tog("skillOutroarStacks"), as_teammate="main_only", source="Skill"),
        Effect("dmg", P("talent", 0) * Min(Tog("talentRighteousHeartStacks"), IfV(Eidolon(1), 10, 6)),
               as_teammate="main_only", source="Talent"),
        Effect("res_pen", 0.20 * Tog("e6ResPenStacks"), tags=Tag.BASIC, actions=("basic",),
               when=Eidolon(6) & TogAtLeast("basicEnhanced", 3), as_teammate="main_only", source="E6"),
    ],
    toggles=[
        Toggle("basicEnhanced", "slider", default=3, max=3, text="Basic ATK enhancements"),
        Toggle("skillOutroarStacks", "slider", default=4, max=4, text="Outroar stacks"),
        Toggle("talentRighteousHeartStacks", "slider", default=6, max=10, text="Righteous Heart stacks (E1: 10)"),
        Toggle("enemyImaginaryWeak", default=1, text="A6: target has Imaginary Weakness"),
        Toggle("e6ResPenStacks", "slider", default=3, max=3, text="E6: RES PEN stacks"),
    ],
    rotation=["ult", "basic", "basic", "basic"],
    notes=["Righteous Heart stacks default to 6 whatever the eidolon (Fribbels: 10 at E1)."],
)
