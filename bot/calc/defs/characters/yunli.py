# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/Yunli.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Yunli. Her Follow-up ATK is, by the switches, "Intuit: Cull" (Ultimate + Follow-up DMG: main hit and ultCullHits
extra hits on the target), "Intuit: Slash" or the Talent's plain Counter."""

from ...model import Ability, AshHit, CharacterDef, Effect, Eidolon, Hit, On, P, T, Tag, Tog, Toggle, Trace

BLOCK = On("blockActive")
CULL = BLOCK & On("ultCull")
SLASH = BLOCK & ~On("ultCull")
HITS = Tog("ultCullHits")

DEFINITION = CharacterDef(
    id="1221",
    name="Yunli",
    source="src/lib/conditionals/character/1200/Yunli.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20)]),
        "fua": Ability("fua", [
            Hit("crit", Tag.ULT | Tag.FUA, atk=P("ult", 0) + HITS * P("ult", 6), toughness=20 + 5 * HITS, when=CULL,
                label="Intuit: Cull"),
            Hit("crit", Tag.FUA, atk=P("ult", 0), toughness=20, when=SLASH, label="Intuit: Slash"),
            Hit("crit", Tag.FUA, atk=P("talent", 0), toughness=10, when=~BLOCK, label="Counter"),
        ], ashblazing=lambda ctx: ([AshHit("aoe", 0.12)] * 7 + [AshHit("aoe", 0.16)]
                                              if ctx.toggle("blockActive") and ctx.toggle("ultCull")
                                              else [AshHit("aoe", 1.0)])),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cd", P("ult", 1), tags=Tag.FUA, when=BLOCK, as_teammate="main_only", source="Ultimate"),
        Effect("atk%", T(3, 0), when=Trace(3) & On("counterAtkBuff"), as_teammate="main_only", source="Trace A6"),
        Effect("dmg", 0.20, tags=Tag.FUA, when=Eidolon(1) & On("e1UltBuff") & BLOCK, as_teammate="main_only",
               source="E1"),
        Effect("def_pen", 0.20, tags=Tag.FUA, when=Eidolon(2) & On("e2DefShred"), as_teammate="main_only",
               source="E2"),
        Effect("res", 0.50, when=Eidolon(4) & On("e4ResBuff"), as_teammate="main_only", source="E4"),
        Effect("cr", 0.15, tags=Tag.FUA, when=Eidolon(6) & On("e6Buffs") & BLOCK, as_teammate="main_only",
               source="E6"),
        Effect("res_pen", 0.20, tags=Tag.FUA, when=Eidolon(6) & On("e6Buffs") & BLOCK, as_teammate="main_only",
               source="E6"),
    ],
    toggles=[
        Toggle("blockActive", default=1, text="Parry"),
        Toggle("ultCull", default=1, text="Intuit: Cull (else Intuit: Slash)"),
        Toggle("ultCullHits", "slider", default=6, max=9, text="Cull extra hits on the target (E1: 9)"),
        Toggle("counterAtkBuff", default=1, text="A6: ATK after a Counter"),
        Toggle("e1UltBuff", default=1, text="E1: Slash and Cull DMG"),
        Toggle("e2DefShred", default=1, text="E2: Counter DEF ignore"),
        Toggle("e4ResBuff", default=1, text="E4: Effect RES"),
        Toggle("e6Buffs", default=1, text="E6: CRIT Rate and RES PEN"),
    ],
    rotation=["skill", "fua", "fua"],
    notes=["Cull extra hits default to 6 whatever the eidolon (Fribbels: 9 at E1).",
           "Fribbels' combo starts with her Ultimate, which deals no damage itself; it is left out of the rotation."],
)
