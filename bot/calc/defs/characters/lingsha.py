# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/Lingsha.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Lingsha and her summon Fuyuan. Fribbels sorts her builds by her Follow-up heal, which the engine does not model
(no Outgoing Healing formula); as the main character she is scored by her SPD, like Luocha. Fuyuan's Follow-up ATK
(2 x 75% at Lv. 10, E6 + 50%) is defined for reference. As a teammate she gives Befog, Break Effect (E2), DEF
reduction on broken enemies (E1) and RES reduction (E6)."""

from ...model import (Ability, AshHit, Broken, CharacterDef, Effect, Eidolon, Hit, IfV, Memo, On, P, Scale, T, Tag,
                      Toggle, Trace)

E6 = Eidolon(6) & On("e6ResShred")

DEFINITION = CharacterDef(
    id="1222",
    name="Lingsha",
    source="src/lib/conditionals/character/1200/Lingsha.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=10)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20)]),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=2 * P("talent", 1) + IfV(E6, 0.50),
                                   toughness=20 + IfV(Eidolon(6), 5), entity="memo", scale="self",
                                   label="fua (Fuyuan)")],
                       ashblazing=[AshHit("aoe", 0.5), AshHit("single", 0.5)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="spd", ratio=1.0, label="SPD")], turn=False),
    },
    effects=[
        # A2 "Vermilion Waft": ATK + 25% of Break Effect (at most 50%), Outgoing Healing + 10% (at most 20%)
        Effect("atk%", Scale("be", T(1, 0), cap=T(1, 2)), when=Trace(1) & On("beConversion"), as_teammate="main_only",
               source="Trace A2"),
        Effect("ohb", Scale("be", T(1, 1), cap=T(1, 3)), when=Trace(1) & On("beConversion"), as_teammate="main_only",
               source="Trace A2"),
        Effect("break_eff", 0.50, when=Eidolon(1), as_teammate="main_only", source="E1"),
        Effect("def_pen", 0.20, target="team", when=Eidolon(1) & On("e1DefShred") & Broken(), source="E1"),
        Effect("vuln", P("ult", 3), target="team", tags=Tag.BREAK, when=On("befogState"), source="Ultimate"),
        Effect("be", 0.40, target="team", when=Eidolon(2) & On("e2BeBuff"), source="E2"),
        Effect("res_pen", 0.20, target="team", when=E6, source="E6"),
    ],
    toggles=[
        Toggle("beConversion", default=1, text="A2: Break Effect to ATK and Outgoing Healing"),
        Toggle("befogState", default=1, text="Ultimate: Befog (Break DMG taken)"),
        Toggle("e1DefShred", default=1, text="E1: DEF reduction on Weakness Broken enemies"),
        Toggle("e2BeBuff", default=1, text="E2: team Break Effect"),
        Toggle("e6ResShred", default=1, text="E6: RES reduction and extra Fuyuan hits"),
    ],
    rotation=["buff"],
    memo=Memo("Fuyuan", atk_scale=1.0, hp_scale=1.0, def_scale=1.0, spd_flat=90, summon=True),
    notes=["Her heals are not modelled; as the main character she is scored by SPD."],
)
