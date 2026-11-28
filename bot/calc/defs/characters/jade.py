# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1300/Jade.ts, branch main as of 2026-11-28. Numbers re-pointed to game data params.
"""Jade. Her Talent's Follow-up ATK (enhanced by the Ultimate) and Pawned Asset stacks (CRIT DMG, A6 ATK). As in
Fribbels she is not her own Debt Collector, so her Skill deals no damage; as a teammate it gives the main character
30 SPD."""

from ...model import Ability, AshHit, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, T, Tag, Tog, TogAtLeast, Toggle, Trace

STACKS = Tog("pawnedAssetStacks")


def _fua_hits(ctx) -> list[AshHit]:
    if ctx.toggle("enhancedFollowUp"):
        return [AshHit("aoe", 0.10)] * 4 + [AshHit("aoe", 0.60)]
    return [AshHit("aoe", 0.25)] * 4


DEFINITION = CharacterDef(
    id="1314",
    name="Jade",
    source="src/lib/conditionals/character/1300/Jade.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", []),  # makes an ally the Debt Collector; no damage of her own
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 2), toughness=20)]),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("talent", 4) + IfV(On("enhancedFollowUp"), P("ult", 0)),
                                   toughness=10)], ashblazing=_fua_hits),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cd", P("talent", 0) * STACKS, as_teammate="main_only", source="Talent"),
        Effect("atk%", T(3, 0) * STACKS, when=Trace(3), as_teammate="main_only", source="Trace A6"),
        Effect("cr", 0.18, when=Eidolon(2) & On("e2CrBuff") & TogAtLeast("pawnedAssetStacks", 15),
               as_teammate="main_only", source="E2"),
        Effect("dmg", 0.32, tags=Tag.FUA, when=Eidolon(1) & On("e1FuaDmgBoost"), as_teammate="main_only",
               source="E1"),
        Effect("def_pen", 0.12, when=Eidolon(4) & On("e4DefShredBuff"), as_teammate="main_only", source="E4"),
        Effect("res_pen", 0.20, element="Quantum", when=Eidolon(6) & On("e6ResShredBuff"), as_teammate="main_only",
               source="E6"),
        Effect("spd", P("skill", 0), target="ally", when=On("debtCollectorSpdBuff"), as_teammate="teammate_only",
               source="Skill"),
    ],
    toggles=[
        Toggle("enhancedFollowUp", default=1, text="Enhanced Follow-up ATK"),
        Toggle("pawnedAssetStacks", "slider", default=50, max=50, text="Pawned Asset stacks"),
        Toggle("e1FuaDmgBoost", default=1, text="E1: Follow-up DMG"),
        Toggle("e2CrBuff", default=1, text="E2: CRIT Rate at 15 stacks"),
        Toggle("e4DefShredBuff", default=1, text="E4: DEF ignore"),
        Toggle("e6ResShredBuff", default=1, text="E6: Quantum RES PEN"),
        Toggle("debtCollectorSpdBuff", default=1, text="Debt Collector SPD (as a teammate)"),
    ],
    rotation=["skill", "ult", "fua", "basic", "fua", "fua", "basic", "fua"],
    notes=["The Debt Collector's Additional DMG (Skill) is not counted, as in Fribbels."],
)
