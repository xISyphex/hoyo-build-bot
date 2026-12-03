# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1500/RinTohsaka.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Rin Tohsaka. 150809 is the enhanced Skill; 150805 the Joint Follow-up ATK with Archer (her part only)."""

from ...model import (Ability, Call, CharacterDef, Effect, Eidolon, Enemies, Hit, Not, On, P, T, Tag, TeamHas, Tog,
                      Toggle, Trace)

ARCHER = "1015"
ENH_SKILL = "{id}09"
JOINT = "{id}05"
ENH = On("enhancedSkill")
CONDUCT = Trace(1) & On("elegantConduct")
MAIN_IS_ARCHER = Call(lambda ctx: 1.0 if str(ctx.team.main_id).split("b")[0] == ARCHER else 0.0, "main character is Archer")

DEFINITION = CharacterDef(
    id="1508",
    name="Rin Tohsaka",
    source="src/lib/conditionals/character/1500/RinTohsaka.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [
            Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20, when=Not(ENH)),
            # AoE #1 + bounces of #3 spread over the enemies
            Hit("crit", Tag.SKILL, atk=P("skill", 0, sid=ENH_SKILL)
                + P("skill", 2, sid=ENH_SKILL) * Tog("skillBounces") / Enemies(),
                toughness=20 + 2 * Tog("skillBounces") / Enemies(), when=ENH),
        ]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=30)]),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("talent", 0, sid=JOINT), toughness=20, when=TeamHas(ARCHER))],
                       name="Joint Follow-up ATK"),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("atk%", T(1, 1), when=CONDUCT, as_teammate="main_only", source="Trace A2"),
        Effect("res_pen", T(1, 2), element="Quantum", when=CONDUCT, as_teammate="main_only", source="Trace A2"),
        Effect("spd%", T(2, 0), when=Trace(2) & On("ladylikePoise"), as_teammate="main_only", source="Trace A4"),
        Effect("dmg", 0.30, tags=Tag.SKILL, when=Eidolon(2) & On("e2Buffs"), as_teammate="main_only", source="E2"),
        Effect("cd", P("talent", 2), when=Eidolon(4) & On("e4TalentCdStacks") & On("talentCdBuff"),
               as_teammate="main_only", source="E4"),
        Effect("res_pen", 0.20, when=Eidolon(6) & On("e6ResPen"), as_teammate="main_only", source="E6"),
        Effect("cd", P("talent", 2), target="team", when=On("talentCdBuff"), source="Talent"),
        Effect("vuln", P("ult", 4), target="team", when=On("ultDmgTakenDebuff"), source="Ultimate"),
        Effect("final", 0.30, target="team", tags=Tag.SKILL, when=Eidolon(2) & On("e2Buffs"), source="E2"),
        # A2 reaches Archer too
        Effect("atk%", T(1, 1) * MAIN_IS_ARCHER, target="team", when=CONDUCT, as_teammate="teammate_only",
               source="Trace A2 (Archer)"),
        Effect("res_pen", T(1, 2) * MAIN_IS_ARCHER, target="team", element="Quantum", when=CONDUCT,
               as_teammate="teammate_only", source="Trace A2 (Archer)"),
    ],
    toggles=[
        Toggle("enhancedSkill", default=1, text="Enhanced Skill"),
        Toggle("skillBounces", "slider", default=10, max=33, text="Enhanced Skill bounces"),
        Toggle("talentCdBuff", default=1, text="Talent CRIT DMG"),
        Toggle("elegantConduct", default=1, text="A2: ATK and Quantum RES PEN"),
        Toggle("ladylikePoise", default=1, text="A4: SPD"),
        Toggle("ultDmgTakenDebuff", default=1, text="Ultimate DMG taken"),
        Toggle("e2Buffs", default=1, text="E2: Skill DMG"),
        Toggle("e4TalentCdStacks", default=1, text="E4: Talent CRIT DMG stacks twice"),
        Toggle("e6ResPen", default=1, text="E6: RES PEN"),
    ],
    rotation=["ult", "skill", "fua", "skill", "fua"],
    notes=["The Joint Follow-up ATK counts only with Archer in the team, and only Rin's part of it."],
)
