# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1400/Evernight.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Evernight and her memosprite Evey. 11413xx are Evey's abilities."""

import math

from ...model import (Ability, Call, CharacterDef, Effect, Eidolon, EnemiesAtLeast, Hit, IfV, Memo, On, P, Scale, T,
                      Tag, TeamPath, Tog, TogAtLeast, Toggle, Trace)

MEMO_SKILL = "1{id}01"
MEMO_ENH = "1{id}07"   # "Dream, Dissolving, as Dew" (16+ Memoria)
MEMO_TALENT = "1{id}03"
RIDDLE = On("enhancedState")
ENHANCED = TogAtLeast("memoriaStacks", 16)
MEMO_HP = IfV(ENHANCED, P("memo_skill", 0, sid=MEMO_ENH) * Tog("memoriaStacks"),
              P("memo_skill", 0, sid=MEMO_SKILL)
              + P("memo_skill", 1, sid=MEMO_SKILL) * Call(lambda ctx: math.floor(round(ctx.toggle("memoriaStacks") / 4, 6)),
                                                          "Memoria / 4"))
# E1: memosprites' DMG x1.5 / 1.3 / 1.25 / 1.2 against 1 / 2 / 3 / 4+ enemies
E1_FINAL = IfV(EnemiesAtLeast(4), 0.20, IfV(EnemiesAtLeast(3), 0.25, IfV(EnemiesAtLeast(2), 0.30, 0.50)))
# A6: memosprites' CRIT DMG by the number of Remembrance characters (1 / 2 / 3 / 4)
A6_CD = IfV(TeamPath("Remembrance", 4), T(3, 3), IfV(TeamPath("Remembrance", 3), T(3, 2),
                                                     IfV(TeamPath("Remembrance", 2), T(3, 1), T(3, 0))))

DEFINITION = CharacterDef(
    id="1413",
    name="Evernight",
    source="src/lib/conditionals/character/1400/Evernight.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, hp=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", []),  # summons Evey and buffs; no damage
        "ult": Ability("ult", [Hit("crit", Tag.ULT | Tag.MEMO, entity="memo", hp=P("ult", 0), toughness=90)]),
        "memo_skill": Ability("memo_skill", [Hit("crit", Tag.MEMO, entity="memo", hp=MEMO_HP,
                                                 toughness=IfV(ENHANCED, 10, 30))]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cr", T(1, 0), target="self+memo", when=Trace(1) & On("traceCritBuffs"), source="Trace A2"),
        Effect("cd", T(1, 2), target="self+memo", when=Trace(1) & On("traceCritBuffs"), source="Trace A2"),
        Effect("cd", P("talent", 1), target="self+memo", when=On("talentMemoCdBuff"), source="Talent"),
        Effect("dmg", P("ult", 2), target="self+memo", when=RIDDLE, as_teammate="main_only", source="Ultimate"),
        Effect("dmg", P("memo_talent", 0, sid=MEMO_TALENT), target="self+memo", when=On("memoTalentDmgBuff"),
               as_teammate="main_only", source="Evey's Talent"),
        Effect("cd", 0.40, target="self+memo", when=Eidolon(2) & On("e2CdBuff"), as_teammate="main_only", source="E2"),
        # Skill: memosprites' CRIT DMG + #1 of Evernight's CRIT DMG
        Effect("cd", Scale("cd", P("skill", 0)), target="memo", when=On("skillMemoCdBuff"), as_teammate="main_only",
               unconvertible=True, source="Skill"),
        Effect("cd", P("skill", 0) * Tog("evernightCombatCD"), target="ally_memo", when=On("skillMemoCdBuff"),
               as_teammate="teammate_only", unconvertible=True, source="Skill"),
        Effect("vuln", P("ult", 3), target="team", when=RIDDLE, source="Ultimate"),
        Effect("final", E1_FINAL, target="memo", when=Eidolon(1) & On("e1FinalDmg"), as_teammate="main_only",
               source="E1"),
        Effect("final", E1_FINAL, target="ally_memo", when=Eidolon(1) & On("e1FinalDmg"),
               as_teammate="teammate_only", source="E1"),
        Effect("break_eff", 0.50, target="memo", when=Eidolon(4) & On("e4Buffs"), as_teammate="main_only",
               source="E4"),
        Effect("break_eff", 0.25, target="ally_memo", when=Eidolon(4) & On("e4Buffs"), as_teammate="teammate_only",
               source="E4"),
        Effect("cd", A6_CD, target="memo", when=Trace(3), as_teammate="main_only", source="Trace A6"),
        Effect("cd", A6_CD, target="ally_memo", when=Trace(3), as_teammate="teammate_only", source="Trace A6"),
        Effect("res_pen", 0.20, target="team", when=Eidolon(6) & On("e6ResPen"), source="E6"),
    ],
    toggles=[
        Toggle("memoTalentDmgBuff", default=1, text="Evey's Talent DMG"),
        Toggle("traceCritBuffs", default=1, text="A2: CRIT buffs"),
        Toggle("skillMemoCdBuff", default=1, text="Skill: memosprite CRIT DMG"),
        Toggle("talentMemoCdBuff", default=1, text="Talent CRIT DMG"),
        Toggle("memoriaStacks", "slider", default=16, max=40, text="Memoria"),
        Toggle("enhancedState", default=1, text="Darkest Riddle"),
        Toggle("evernightCombatCD", "slider", default=2.50, max=10, text="Evernight's CRIT DMG (as a teammate)"),
        Toggle("e1FinalDmg", default=1, text="E1: memosprite DMG"),
        Toggle("e2CdBuff", default=1, text="E2: CRIT DMG"),
        Toggle("e4Buffs", default=1, text="E4: Weakness Break Efficiency"),
        Toggle("e6ResPen", default=1, text="E6: RES PEN"),
    ],
    rotation=["ult", "skill", "memo_skill", "memo_skill", "skill", "memo_skill", "memo_skill"],
    memo=Memo("Evey", atk_scale=1.0, def_scale=1.0, hp_scale=0.5, spd_flat=160, summon=True),
    notes=["Cyrene's special effect and the buff-priority switch are not modelled."],
)
