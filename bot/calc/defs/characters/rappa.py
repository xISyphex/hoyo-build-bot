# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1300/Rappa.ts, branch main as of 2026-11-28. Numbers re-pointed to game data params.
"""Rappa. In Sealform her Basic ATK is Ningu: Demonbane Petalblade (131718: the first two hits and the third on the
main target), with the Talent's Break DMG (60% + 50% per Charge) and A4's Super Break."""

from ...model import Ability, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, Scale, T, Tag, Tog, Toggle, Trace

SEAL = On("sealformActive")
CHARGE = Tog("chargeStacks")
PETAL = "{id}18"
ENH_TOUGH = 25 + 2 + CHARGE  # Fribbels' Toughness reduction of the enhanced Basic ATK

DEFINITION = CharacterDef(
    id="1317",
    name="Rappa",
    source="src/lib/conditionals/character/1300/Rappa.ts",
    abilities={
        "basic": Ability("basic", [
            Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10, when=~SEAL),
            Hit("crit", Tag.BASIC, atk=P("basic", 0, sid=PETAL) + P("basic", 2, sid=PETAL), toughness=ENH_TOUGH,
                when=SEAL, label="Demonbane Petalblade"),
            Hit("break", Tag.BREAK, special=P("talent", 2) + CHARGE * P("talent", 4), when=SEAL,
                label="Talent Break DMG"),
            Hit("super_break", Tag.SUPER_BREAK, toughness=ENH_TOUGH, when=SEAL, label="Demonbane Petalblade (Super Break)"),
        ]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=10)]),
        "ult": Ability("ult", [], turn=False),  # enters Sealform; no damage
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("be", P("ult", 1), when=SEAL, as_teammate="main_only", source="Ultimate"),
        Effect("break_eff", P("ult", 0), when=SEAL, as_teammate="main_only", source="Ultimate"),
        Effect("def_pen", 0.15, when=Eidolon(1) & SEAL & On("e1DefPen"), as_teammate="main_only", source="E1"),
        Effect("super_break", T(2, 0), when=Trace(2) & SEAL, as_teammate="main_only", source="Trace A4"),
        # A6: Break DMG taken + 2%, + 1% per 100 ATK above 2400 (at most 8%), from her final ATK
        Effect("vuln", T(3, 0), tags=Tag.BREAK, when=Trace(3) & On("atkToBreakVulnerability"),
               as_teammate="main_only", source="Trace A6"),
        Effect("vuln", Scale("atk", T(3, 2), above=T(3, 1), step=100, cap=T(3, 3), convertible=False), tags=Tag.BREAK,
               when=Trace(3) & On("atkToBreakVulnerability"), as_teammate="main_only", source="Trace A6"),
        Effect("vuln", Tog("teammateBreakVulnerability"), target="team", tags=Tag.BREAK, when=Trace(3),
               as_teammate="teammate_only", source="Trace A6"),
        Effect("spd%", 0.12, target="team", when=Eidolon(4) & SEAL & On("e4SpdBuff"), source="E4"),
    ],
    toggles=[
        Toggle("sealformActive", default=1, text="Sealform (enhanced Basic ATK, enemy Weakness Broken)"),
        Toggle("atkToBreakVulnerability", default=1, text="A6: Break DMG taken from ATK"),
        Toggle("chargeStacks", "slider", default=5, max=15, text="Talent Charge (E6: up to 15)"),
        Toggle("e1DefPen", default=1, text="E1: DEF ignore"),
        Toggle("e4SpdBuff", default=1, text="E4: team SPD"),
        Toggle("teammateBreakVulnerability", "slider", default=0.10, max=0.10,
               text="A6: Break DMG taken (as a teammate)"),
    ],
    rotation=["ult", "basic", "basic", "basic", "break", "skill"],
    broken_when=SEAL,
    notes=["Charge defaults to 5 whatever the eidolon (Fribbels: 10 at E6).",
           "The enhanced Basic ATK multiplier is the game's (200%, 216% at E5); Fribbels writes 232% at E5."],
)
