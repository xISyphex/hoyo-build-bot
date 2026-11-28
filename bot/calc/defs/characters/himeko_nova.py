# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1500/HimekoNova.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Himeko • Nova. "assist" is her Assist Skill (151022, at her Skill level); 151025 / 151026 are the Companion
Protocols Verdict and Decimation."""

from ...model import (Ability, CharacterDef, Effect, Eidolon, Enemies, Hit, IfV, On, P, T, Tag, Toggle, Trace)

ASSIST = "{id}22"
VERDICT = "{id}25"
DECIMATION = "{id}26"
E6 = Eidolon(6) & On("e6")
SOURCE = IfV(Eidolon(6), 6, 3)  # Source Energy at each Orbital Annihilation Pulse
# Ultimate: 6 Hyperluminal Particle Beams, 3 Orbital Annihilation Pulses (AoE + one bounce per Source Energy, A6 +30%
# with 3 or more; E6 +160% AoE with 6) and the Final Hit (#6 bounces of #7)
PULSE = P("ult", 2) + (P("ult", 4) + IfV(Trace(3), T(3, 2))) * SOURCE / Enemies() + IfV(E6, 1.60)
ULT = P("ult", 6) * P("ult", 5) / Enemies() + 3 * PULSE + 6 * P("ult", 0)
SELF_ASSIST = On("selfUseAssistSkill")
SELF_BOUNCES = P("skill", 4, sid=ASSIST) + IfV(Eidolon(1), 1)
ALLY_BOUNCES = P("skill", 1, sid=ASSIST)
TALENT_BUFF = On("assistSkillBuff")

DEFINITION = CharacterDef(
    id="1510",
    name="Himeko • Nova",
    source="src/lib/conditionals/character/1500/HimekoNova.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [], turn=False),  # buffs and recovers Assist Skill uses; no damage
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=ULT, toughness=20)]),
        "assist": Ability("assist", [
            Hit("crit", Tag.ASSIST, atk=P("skill", 3, sid=ASSIST) + P("skill", 5, sid=ASSIST) * SELF_BOUNCES / Enemies(),
                toughness=10 + 5 * SELF_BOUNCES / Enemies(), when=SELF_ASSIST),
            Hit("crit", Tag.ASSIST, atk=P("skill", 0, sid=ASSIST) + P("skill", 2, sid=ASSIST) * ALLY_BOUNCES / Enemies(),
                toughness=10 + 5 * ALLY_BOUNCES / Enemies(), when=~SELF_ASSIST),
        ], name="Assist Skill"),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cd", P("talent", 0), when=TALENT_BUFF, as_teammate="main_only", source="Talent"),
        Effect("res_pen", P("talent", 1), when=TALENT_BUFF, as_teammate="main_only", source="Talent"),
        Effect("res_pen", 0.10, when=Eidolon(4) & On("e4ResPen") & TALENT_BUFF, as_teammate="main_only", source="E4"),
        Effect("res_pen", 0.20, element="Fire", when=E6, as_teammate="main_only", source="E6"),
        Effect("dmg", 0.75, tags=Tag.ASSIST, when=E6, as_teammate="main_only", source="E6"),
        Effect("final", 0.30, tags=Tag.ULT | Tag.ASSIST, when=Eidolon(2), as_teammate="main_only", source="E2"),
        Effect("dmg", P("skill", 7, sid=VERDICT), when=On("companionVerdict"), as_teammate="main_only",
               source="Companion Protocol: Verdict"),
        Effect("dmg", P("skill", 9, sid=VERDICT), tags=Tag.ULT, when=On("companionVerdict"), as_teammate="main_only",
               source="Companion Protocol: Verdict"),
        Effect("cd", P("skill", 7, sid=DECIMATION), target="team", when=On("companionDecimation"),
               source="Companion Protocol: Decimation"),
        Effect("cd", P("skill", 9, sid=DECIMATION), target="team", tags=Tag.SKILL, when=On("companionDecimation"),
               source="Companion Protocol: Decimation"),
        Effect("dmg", P("skill", 0), target="team", when=On("navigatorsSemaphore"), source="Skill (Navigator's Semaphore)"),
        Effect("res_pen", P("talent", 1), target="team", when=Eidolon(4) & On("e4ResPen") & TALENT_BUFF,
               as_teammate="teammate_only", source="E4"),
    ],
    toggles=[
        Toggle("navigatorsSemaphore", default=1, text="Navigator's Semaphore"),
        Toggle("selfUseAssistSkill", default=1, text="Assist Skill used by Himeko • Nova"),
        Toggle("assistSkillBuff", default=1, text="Talent: CRIT DMG and RES PEN"),
        Toggle("companionVerdict", default=1, text="Companion Protocol: Verdict"),
        Toggle("companionDecimation", default=0, teammate_default=1, text="Companion Protocol: Decimation"),
        Toggle("e4ResPen", default=1, text="E4: RES PEN"),
        Toggle("e6", default=1, text="E6: buffs"),
    ],
    rotation=["skill", "ult", "assist", "assist", "assist"],
    notes=["Source Energy is 3 at every Orbital Annihilation Pulse (E6: 6), as in Fribbels."],
)
