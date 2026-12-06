# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1100/Luka.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Luka. Skill 111108 is Sky-Shatter Fist, the enhanced Basic ATK (3 Direct Punch hits, extra A6 hits and the Rising
Uppercut). Bleed scales with its ATK cap, as in Fribbels; the Talent's detonations are folded into tickCoefficient."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, Tag, Tog, Toggle

ENH = On("basicEnhanced")
SKY = "{id}08"
ENH_SCALING = (3 + Tog("basicEnhancedExtraHits")) * P("basic", 0, sid=SKY) + P("basic", 1, sid=SKY)

DEFINITION = CharacterDef(
    id="1111",
    name="Luka",
    source="src/lib/conditionals/character/1100/Luka.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=IfV(ENH, ENH_SCALING, P("basic", 0)),
                                       toughness=IfV(ENH, 20, 10))]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=30)]),
        "dot": Ability("dot", [Hit("dot", Tag.DOT, atk=P("skill", 3), dot_chance=1.0, tick=Tog("tickCoefficient"),
                                   label="Bleed")]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("atk%", 0.05 * Tog("e4TalentStacks"), when=Eidolon(4), as_teammate="main_only", source="E4"),
        Effect("dmg", 0.15, when=Eidolon(1) & On("e1TargetBleeding"), as_teammate="main_only", source="E1"),
        Effect("vuln", P("ult", 2), target="team", when=On("targetUltDebuffed"), source="Ultimate"),
    ],
    toggles=[
        Toggle("tickCoefficient", "slider", default=1, max=5, text="DoT ticks counted per DoT entry"),
        Toggle("basicEnhanced", default=1, text="Enhanced Basic ATK"),
        Toggle("targetUltDebuffed", default=1, text="Ultimate: target DMG taken"),
        Toggle("e1TargetBleeding", default=1, text="E1: target Bleeding"),
        Toggle("basicEnhancedExtraHits", "slider", default=3, max=3, text="A6: extra Direct Punch hits"),
        Toggle("e4TalentStacks", "slider", default=4, max=4, text="E4: Fighting Will ATK stacks"),
    ],
    rotation=["ult", "skill", "break", "dot", "basic", "dot", "dot", "basic", "dot", "dot"],
)
