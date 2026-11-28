# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1500/RobinSummeretto.ts, branch main as of 2026-11-28. Numbers re-pointed to game data params.
"""Robin • Summeretto and her memosprite "Summer Songbirds". 11512xx are the Songbirds' abilities. Scored as a damage
dealer (Fribbels' simulation); as a teammate she gives Deviated Chords' ATK or CRIT DMG branch (a select)."""

from ...model import (Ability, CharacterDef, Effect, Eidolon, Hit, IfV, Memo, On, P, T, Tag, Tog, TogAtLeast, Toggle,
                      Trace)

MEMO_SKILL = "1{id}01"
MEMO_TALENT = "1{id}03"
FEVER = On("feverState")
VIBES = Tog("vibes")
SONGBIRDS = IfV(TogAtLeast("songbirdCount", 3), P("memo_talent", 4, sid=MEMO_TALENT),
                IfV(TogAtLeast("songbirdCount", 2), P("memo_talent", 3, sid=MEMO_TALENT),
                    IfV(TogAtLeast("songbirdCount", 1), P("memo_talent", 2, sid=MEMO_TALENT))))
ATK_BRANCH = TogAtLeast("deviatedChordBranch", 1)  # 1: ATK, 0: CRIT DMG

DEFINITION = CharacterDef(
    id="1512",
    name="Robin • Summeretto",
    source="src/lib/conditionals/character/1500/RobinSummeretto.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, hp=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", []),  # summons the Songbirds; no damage
        "ult": Ability("ult", [], turn=False),
        "memo_skill": Ability("memo_skill", [Hit("crit", Tag.MEMO, entity="memo", scale="memo", toughness=10,
                                                 hp=P("memo_skill", 1, sid=MEMO_SKILL)
                                                 * IfV(Eidolon(6) & On("e6MemoSkillBuff"), 2, 1))]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("cr", T(3, 0), target="self+memo", when=Trace(3), as_teammate="main_only", source="Trace A6"),
        Effect("dmg", P("memo_talent", 0, sid=MEMO_TALENT) + VIBES * P("memo_talent", 1, sid=MEMO_TALENT),
               target="self+memo", when=FEVER, as_teammate="main_only", source="Songbirds' Talent (Fever)"),
        Effect("cd", T(1, 2) + VIBES * T(1, 3), target="self+memo", when=Trace(1) & On("deviatedChordCdBuff"),
               as_teammate="main_only", source="Trace A2 (CRIT DMG branch)"),
        Effect("spd%", 0.20 + VIBES * 0.005, target="memo", when=Eidolon(4) & On("e4MemoSpdBuff") & FEVER,
               as_teammate="main_only", source="E4"),
        Effect("dmg", 0.30, target="team", when=On("techniqueDmgBuff"), source="Technique"),
        Effect("def_pen", P("talent", 7) + VIBES * P("talent", 8), target="team", when=FEVER, source="Talent (Zone)"),
        Effect("vuln", SONGBIRDS, target="team", source="Songbirds' Talent"),
        Effect("res_pen", 0.18, target="team", when=Eidolon(2) & On("e2ResPen"), source="E2"),
        # Deviated Chords on the main character (her Max HP is an input as a teammate)
        Effect("atk", (T(1, 0) + VIBES * T(1, 1)) * Tog("teammateHPValue"), target="team", when=Trace(1) & ATK_BRANCH,
               as_teammate="teammate_only", unconvertible=True, source="Trace A2 (ATK branch)"),
        Effect("cd", T(1, 2) + VIBES * T(1, 3), target="team", when=Trace(1) & ~ATK_BRANCH,
               as_teammate="teammate_only", unconvertible=True, source="Trace A2 (CRIT DMG branch)"),
    ],
    toggles=[
        Toggle("feverState", default=1, text="Fever"),
        Toggle("vibes", "slider", default=30, max=70, text="Vibes (50, E2: 70)"),
        Toggle("songbirdCount", "slider", default=3, max=3, text="Summer Songbirds on the field"),
        Toggle("deviatedChordCdBuff", default=1, text="A2: CRIT DMG"),
        Toggle("deviatedChordBranch", "select", default=0, max=1, text="A2 branch for the main character",
               options={0: "CRIT DMG", 1: "ATK"}),
        Toggle("teammateHPValue", "slider", default=8000, max=30000, text="Robin • Summeretto's Max HP (as a teammate)"),
        Toggle("techniqueDmgBuff", default=0, text="Technique DMG"),
        Toggle("e2ResPen", default=1, text="E2: RES PEN"),
        Toggle("e4MemoSpdBuff", default=1, text="E4: Songbirds' SPD"),
        Toggle("e6MemoSkillBuff", default=1, text="E6: Memosprite Skill multiplier"),
    ],
    rotation=["ult", "skill", "memo_skill", "memo_skill", "basic", "memo_skill", "memo_skill"],
    memo=Memo("Summer Songbirds", atk_scale=1.0, def_scale=1.0, hp_scale=0.70, spd_scale=1.80, summon=True),
    notes=["Fribbels picks the A2 branch for a teammate from the main character's ATK weight; here it is a select "
           "(CRIT DMG by default).", "Vibes default to Fribbels' E0 value (30; E2+: 60).",
           "E1's True DMG tally and the buff-priority switch are not modelled."],
)
