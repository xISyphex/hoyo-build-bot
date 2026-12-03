# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/Xueyi.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Xueyi. Her Talent's Follow-up ATK is fuaHits hits on the target; A2 turns her Break Effect into DMG."""

from ...model import (Ability, AshHit, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, Scale, T, Tag, Tog, Toggle,
                      Trace)

HITS = Tog("fuaHits")

DEFINITION = CharacterDef(
    id="1214",
    name="Xueyi",
    source="src/lib/conditionals/character/1200/Xueyi.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=40)]),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("talent", 1) * HITS, toughness=5 * HITS)],
                       ashblazing=[AshHit("single", 1.0)] * 3),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        # A2: DMG + 100% of Break Effect, at most 240% (Fribbels reads the full Break Effect)
        Effect("dmg", Scale("be", T(1, 0), cap=T(1, 1), convertible=False), when=Trace(1) & On("beToDmgBoost"),
               as_teammate="main_only", source="Trace A2"),
        Effect("be", 0.40, when=Eidolon(4) & On("e4BeBuff"), as_teammate="main_only", source="E4"),
        # Ultimate: up to 60% more DMG the more Toughness it reduces (the switch counts the maximum)
        Effect("dmg", IfV(On("toughnessReductionDmgBoost"), P("ult", 2)), tags=Tag.ULT, as_teammate="main_only",
               source="Ultimate"),
        Effect("dmg", T(2, 1), tags=Tag.ULT, when=Trace(2) & On("enemyToughness50"), as_teammate="main_only",
               source="Trace A4"),
        Effect("dmg", 0.40, tags=Tag.FUA, when=Eidolon(1), as_teammate="main_only", source="E1"),
    ],
    toggles=[
        Toggle("beToDmgBoost", default=1, text="A2: Break Effect to DMG"),
        Toggle("enemyToughness50", default=1, text="A4: target Toughness at 50% or more"),
        Toggle("toughnessReductionDmgBoost", default=1, text="Ultimate: full Toughness-reduction DMG bonus"),
        Toggle("fuaHits", "slider", default=3, max=3, text="Follow-up ATK hits on the target"),
        Toggle("e4BeBuff", default=1, text="E4: Break Effect"),
    ],
    rotation=["ult", "break", "fua", "skill", "fua", "skill", "fua", "skill"],
    notes=["The Ultimate's Toughness-reduction DMG bonus is a switch for its maximum (Fribbels: a slider)."],
)
