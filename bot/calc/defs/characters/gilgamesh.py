# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1500/Gilgamesh.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Gilgamesh. 150905 is the Joint Follow-up ATK with Saber (his part only)."""

from ...model import (Ability, Call, CharacterDef, Effect, Eidolon, Enemies, Hit, IfV, Min, On, P, T, Tag, TeamHas,
                      Tog, Toggle, Trace)

SABER = "1014"
JOINT = "{id}05"
ACK = On("kingsAcknowledgement")
# Ultimate: AoE #1 + #3 bounces of #2 (E6: +80%) spread over the enemies
BOUNCE = P("ult", 1) + IfV(Eidolon(6), 0.80)


def _energy_bonus(ctx) -> float:
    """A6: +1% ATK and CRIT DMG per Max Energy of the main character above 140, 100% at most."""
    energy = float(ctx.gd.character(str(ctx.team.main_id).split("b")[0]).get("max_sp", 0) or 0)
    return min(T(3, 4).resolve(ctx), max(0.0, energy - T(3, 2).resolve(ctx)) * T(3, 3).resolve(ctx))


A6 = T(3, 0) + Call(_energy_bonus, "A6 Max Energy bonus")

DEFINITION = CharacterDef(
    id="1509",
    name="Gilgamesh",
    source="src/lib/conditionals/character/1500/Gilgamesh.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0) + IfV(Eidolon(2), 1.00), toughness=20)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0) + BOUNCE * P("ult", 2) / Enemies(),
                                   toughness=40 + 2 * P("ult", 2) / Enemies())]),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("talent", 0, sid=JOINT), toughness=20, when=TeamHas(SABER))],
                       name="Joint Follow-up ATK"),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cd", T(2, 0) * Min(Tog("herosHauteurStacks"), T(2, 1)), when=Trace(2), as_teammate="main_only",
               source="Trace A4"),
        Effect("spd%", P("talent", 3) * Tog("interestSpdStacks"), as_teammate="main_only", source="Talent (Interest)"),
        Effect("dmg", P("talent", 2), tags=Tag.ULT, when=On("kingsBurden"), as_teammate="main_only",
               source="Talent (King's Burden)"),
        Effect("def_pen", P("skill", 4), when=~Eidolon(1) & ACK, as_teammate="main_only",
               source="Skill (King's Acknowledgement)"),
        Effect("atk%", 0.60, when=Eidolon(1) & ACK, as_teammate="main_only", source="E1"),
        Effect("err", 0.20, when=Eidolon(4), as_teammate="main_only", source="E4"),
        Effect("cd", 1.00 * Tog("goldenRuleStacks"), tags=Tag.ULT, when=Eidolon(6), as_teammate="main_only",
               source="E6 (Golden Rule)"),
        Effect("atk%", A6, target="team", when=Trace(3) & On("a6TeamBuff"), source="Trace A6"),
        Effect("cd", A6, target="team", when=Trace(3) & On("a6TeamBuff"), source="Trace A6"),
        Effect("def_pen", P("skill", 4), target="team", when=Eidolon(1) & ACK, source="E1 (King's Acknowledgement)"),
        Effect("res_pen", 0.20, target="team", when=Eidolon(6) & On("e6ResPen"), source="E6"),
    ],
    toggles=[
        Toggle("herosHauteurStacks", "slider", default=6, max=6, text="A4: Interest gained (CRIT DMG stacks)"),
        Toggle("interestSpdStacks", "slider", default=10, max=10, text="Interest (SPD)"),
        Toggle("kingsAcknowledgement", default=1, text="King's Acknowledgement"),
        Toggle("kingsBurden", default=1, text="King's Burden"),
        Toggle("a6TeamBuff", default=1, text="A6: team ATK and CRIT DMG"),
        Toggle("e6ResPen", default=1, text="E6: RES PEN"),
        Toggle("goldenRuleStacks", "slider", default=2, max=3, text="E6: Golden Rule"),
    ],
    rotation=["ult", "skill", "fua", "skill", "skill"],
    notes=["The Joint Follow-up ATK counts only with Saber in the team, and only Gilgamesh's part of it."],
)
