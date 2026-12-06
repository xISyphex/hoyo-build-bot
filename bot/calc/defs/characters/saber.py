# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1000/Saber.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.
"""Saber. Skill id 101408 is the Enhanced Basic ATK "Release, the Golden Scepter"."""

from ...model import (Ability, CharacterDef, Effect, Eidolon, Enemies, EnemiesAtLeast, Hit, IfV, Not, On, P, T, Tag,
                      TeamHas, Tog, Toggle, Trace)

ENH_BASIC = "{v}{id}08"
GILGAMESH = "1509"
E2 = Eidolon(2) & On("e2Buffs")

# Skill: the main target's multiplier, + #4 per Core Resonance point when enhanced, + 7% per point at E2 (Fribbels
# counts only the main target, not the adjacent hits).
SKILL = (P("skill", 0) + IfV(On("enhancedSkill"), P("skill", 3) * Tog("coreResonanceStacks"))
         + IfV(E2, 0.07 * Tog("coreResonanceStacks")))
# Ultimate: the AoE hit plus #3 (10) bounces of #2 on random enemies, split over the enemies.
ULT = P("ult", 0) + P("ult", 1) * P("ult", 2) / Enemies()

DEFINITION = CharacterDef(
    id="1014",
    name="Saber",
    source="src/lib/conditionals/character/1000/Saber.ts",
    abilities={
        "basic": Ability("basic", [
            Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10, when=Not(On("enhancedBasic"))),
            # Enhanced Basic: #1 to all, plus #4 more when there is a single enemy (Fribbels skips the 2-enemy #3)
            Hit("crit", Tag.BASIC, atk=P("basic", 0, sid=ENH_BASIC)
                + IfV(Not(EnemiesAtLeast(2)), P("basic", 3, sid=ENH_BASIC)),
                toughness=20, when=On("enhancedBasic")),
        ]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=SKILL, toughness=20)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=ULT, toughness=40 + 20 / Enemies())], turn=False),
        # Joint follow-up with Gilgamesh: 400% (440% at Gilgamesh's E5), Fribbels' literal (it is Gilgamesh's skill)
        "unique": Ability("unique", [
            Hit("crit", Tag.FUA, atk=IfV(TeamHas(GILGAMESH, 5), 4.40, 4.00), toughness=0, when=TeamHas(GILGAMESH)),
        ], name="Joint follow-up (Gilgamesh)", turn=False),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cd", T(3, 0), when=Trace(3) & On("cdBuff"), source="Trace A6"),
        Effect("cr", T(1, 0), when=Trace(1) & On("crBuff"), source="Trace A2"),
        # A6: 4% CRIT DMG per Core Resonance point gained, up to 8 stacks
        Effect("cd", T(3, 2) * T(3, 3), when=Trace(3) & On("coreResonanceCdBuff"), source="Trace A6 (stacks)"),
        Effect("dmg", P("talent", 2), when=On("talentDmgBuff"), source="Talent"),
        Effect("dmg", 0.60, tags=Tag.ULT, when=Eidolon(1) & On("e1DmgBuff"), source="E1"),
        Effect("def_pen", 0.01 * 15, when=E2, source="E2"),
        Effect("res_pen", 0.08 + 0.04 * 3, element="Wind", when=Eidolon(4) & On("e4ResPen"), source="E4"),
        Effect("res_pen", 0.20, tags=Tag.ULT, element="Wind", when=Eidolon(6) & On("e6ResPen"), source="E6"),
        # Gilgamesh's joint follow-up makes the next Ultimate deal 200% (216% at Gilgamesh's E5)
        Effect("final", IfV(TeamHas(GILGAMESH, 5), 1.16, 1.00), tags=Tag.ULT,
               when=TeamHas(GILGAMESH) & On("gilgameshFuaBuff"), as_teammate="main_only", source="Gilgamesh"),
    ],
    toggles=[
        Toggle("enhancedBasic", default=1, text="Enhanced Basic ATK"),
        Toggle("enhancedSkill", default=1, text="Enhanced Skill (Core Resonance)"),
        Toggle("coreResonanceCdBuff", default=1, text="A6: CRIT DMG stacks"),
        Toggle("coreResonanceStacks", "slider", default=12, max=45, text="Core Resonance consumed by the Skill"),
        Toggle("talentDmgBuff", default=1, text="Talent DMG buff"),
        Toggle("crBuff", default=1, text="A2: CRIT Rate"),
        Toggle("cdBuff", default=1, text="A6: CRIT DMG after Skill"),
        Toggle("gilgameshFuaBuff", default=1, text="Gilgamesh joint follow-up: Ultimate DMG x2"),
        Toggle("e1DmgBuff", default=1, text="E1: Ultimate DMG"),
        Toggle("e2Buffs", default=1, text="E2: DEF ignore and Skill multiplier"),
        Toggle("e4ResPen", default=1, text="E4: Wind RES PEN"),
        Toggle("e6ResPen", default=1, text="E6: Ultimate RES PEN"),
    ],
    rotation=["ult", "basic", "skill", "skill", "unique"],
    notes=["Ashblazing Grand Duke stacks are not counted on the Ultimate (Fribbels applies them only to follow-up "
           "hits, so they change nothing here)."],
)
