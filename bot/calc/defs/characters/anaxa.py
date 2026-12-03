# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1400/Anaxa.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Anaxa."""

from ...model import (Ability, CharacterDef, Effect, Eidolon, Enemies, Hit, IfV, Min, On, P, T, Tag, TeamPath, Tog,
                      Toggle, Trace)

E6 = Eidolon(6) & On("e6Buffs")
# Skill: one hit plus skillHits bounces of the same multiplier; Toughness 10 + 5 per bounce (4 at most)
SKILL_HITS = 1 + Tog("skillHits")
SKILL = Hit("crit", Tag.SKILL, atk=P("skill", 0) * SKILL_HITS, toughness=10 + 5 * Min(Tog("skillHits"), 4))

DEFINITION = CharacterDef(
    id="1405",
    name="Anaxa",
    source="src/lib/conditionals/character/1400/Anaxa.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [SKILL]),
        # Talent: the extra Skill in the same turn (Fribbels' DEFAULT_SKILL before END_SKILL)
        "skill_extra": Ability("skill", [SKILL], turn=False),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("dmg", P("skill", 2) * Enemies(), tags=Tag.SKILL, source="Skill (per enemy)"),
        Effect("def_pen", T(3, 0) * Tog("enemyWeaknessTypes"), when=Trace(3), source="Trace A6"),
        Effect("dmg", P("talent", 0), when=On("exposedNature"), source="Talent (Qualitative Disclosure)"),
        Effect("atk%", 0.30 * Tog("e4AtkBuffStacks"), when=Eidolon(4), source="E4"),
        Effect("final", 0.30, when=E6, source="E6"),
        Effect("cd", T(2, 0), when=Trace(2) & ((On("eruditionTeammateBuffs") & ~TeamPath("Erudition", 2)) | E6),
               as_teammate="main_only", source="Trace A4 (1 Erudition)"),
        Effect("dmg", T(2, 1), target="team",
               when=Trace(2) & ((On("eruditionTeammateBuffs") & TeamPath("Erudition", 2)) | E6),
               source="Trace A4 (2+ Erudition)"),
        Effect("def_pen", 0.16, target="team", when=Eidolon(1) & On("e1DefPen"), source="E1"),
        Effect("res_pen", 0.20, target="team", when=Eidolon(2) & On("e2ResPen"), source="E2"),
    ],
    toggles=[
        Toggle("skillHits", "slider", default=4, max=4, text="Skill bounces"),
        Toggle("exposedNature", default=1, text="Qualitative Disclosure on the target"),
        Toggle("eruditionTeammateBuffs", default=1, text="A4: Erudition team buffs"),
        Toggle("enemyWeaknessTypes", "slider", default=7, max=7, text="A6: enemy Weakness types"),
        Toggle("e1DefPen", default=1, text="E1: DEF reduction"),
        Toggle("e2ResPen", default=1, text="E2: RES reduction"),
        Toggle("e4AtkBuffStacks", "slider", default=2, max=2, text="E4: ATK stacks"),
        Toggle("e6Buffs", default=1, text="E6: buffs"),
    ],
    rotation=["ult", "skill_extra", "skill", "skill_extra", "skill"],
    notes=["Cyrene's special effect (extra Skill bounces, ATK and Skill DMG) is not modelled."],
)
