# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1300/TheDahlia.ts, branch main as of 2026-11-28. Numbers re-pointed to game data params.
"""The Dahlia. Her Talent gives Dance Partners Super Break (E1: every ally, partners +40%); her Follow-up ATK is
5 (E4: 10) random hits split over the enemies, each with its own 200% Super Break. As a teammate she gives Break
Efficiency, DEF and (E2) RES reduction, (E4) vulnerability, Super Break and A2's Break Effect from her own Break
Effect (teammateBeValue) when the team has a sustain."""

from ...model import (Ability, AshHit, Call, CharacterDef, Effect, Eidolon, Enemies, Hit, IfV, On, P, T, Tag, TeamPath,
                      Tog, Toggle, Trace)

SUPER = On("superBreakDmg")
PARTNER = On("dancePartner")
E1 = Eidolon(1) & On("e1Buffs")
FUA_HITS = IfV(Eidolon(4), 10, 5) / Enemies()
FUA_TOUGH = 3 * FUA_HITS
# characters that implant Weakness (A6's SPD), from Fribbels' IMPLANT_CHARACTERS
IMPLANTERS = ("1310", "1315", "1408", "1405", "1006")
SUSTAIN = TeamPath("Abundance", 1) | TeamPath("Preservation", 1)


def _sb(toughness, label, fixed=0.0):
    return Hit("super_break", Tag.SUPER_BREAK, toughness=toughness, fixed_toughness=fixed, when=SUPER, label=label)


def _fua_order(ctx) -> list[AshHit]:
    hits = (10 if ctx.eidolon >= 4 else 5) / max(1, ctx.enemies)
    return [AshHit("aoe", 1.0)] * max(1, round(hits))


DEFINITION = CharacterDef(
    id="1321",
    name="The Dahlia",
    source="src/lib/conditionals/character/1300/TheDahlia.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10),
                                   _sb(10, "basic (Super Break)")]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=10),
                                   _sb(10, "skill (Super Break)")]),
        # the Ultimate's DMG is split evenly over the enemies (game text; Fribbels counts it whole on the target)
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0) / Enemies(), toughness=30, fixed_toughness=20),
                               _sb(30, "ult (Super Break)", fixed=20)]),
        "fua": Ability("fua", [
            Hit("crit", Tag.FUA, atk=P("talent", 0) * FUA_HITS, toughness=FUA_TOUGH),
            _sb(FUA_TOUGH, "fua (Super Break)"),
            Hit("super_break", Tag.SUPER_BREAK, toughness=FUA_TOUGH, extra_super_break=P("talent", 2), when=SUPER,
                label="fua (Talent Super Break)"),
        ], ashblazing=_fua_order),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("spd%", T(3, 2), when=Trace(3) & On("spdBuff"), as_teammate="main_only", source="Trace A6"),
        Effect("spd%", T(3, 2) * Call(lambda c: 1.0 if c.team.main_id in IMPLANTERS else 0.0,
                                      "main character implants Weakness"),
               target="ally", when=Trace(3) & On("spdBuff"), as_teammate="teammate_only", source="Trace A6"),
        Effect("break_eff", P("skill", 2), target="team", when=On("zoneActive"), source="Skill"),
        Effect("def_pen", P("ult", 2), target="team", when=On("ultDefPen"), source="Ultimate"),
        Effect("super_break", P("talent", 4) + IfV(E1 & PARTNER, 0.40), target="team", when=SUPER & (PARTNER | E1),
               source="Talent"),
        Effect("res_pen", 0.20, target="team", when=Eidolon(2) & On("e2ResPen"), source="E2"),
        Effect("vuln", 0.12, target="team", when=Eidolon(4) & On("e4Vuln"), source="E4"),
        Effect("be", 1.50, target="team", when=Eidolon(6) & On("e6BeBuff") & PARTNER, source="E6"),
        # A2: other characters' Break Effect + 24% of hers + 50%, when the team has a sustain
        Effect("be", Tog("teammateBeValue") * T(1, 0) + T(1, 2), target="team",
               when=Trace(1) & On("beConversion") & SUSTAIN, as_teammate="teammate_only", unconvertible=True,
               source="Trace A2"),
    ],
    toggles=[
        Toggle("zoneActive", default=1, text="Skill Zone (Break Efficiency)"),
        Toggle("ultDefPen", default=1, text="Ultimate: Wilt DEF reduction"),
        Toggle("dancePartner", default=1, text="Dance Partner (the main character)"),
        Toggle("superBreakDmg", default=1, text="Super Break (enemy Weakness Broken)"),
        Toggle("spdBuff", default=1, text="A6: SPD after a Weakness implant"),
        Toggle("e1Buffs", default=1, text="E1: Super Break for all allies"),
        Toggle("e2ResPen", default=1, text="E2: RES reduction"),
        Toggle("e4Vuln", default=1, text="E4: vulnerability"),
        Toggle("e6BeBuff", default=1, text="E6: Dance Partner Break Effect"),
        Toggle("beConversion", default=1, text="A2: Break Effect for the team (as a teammate)"),
        Toggle("teammateBeValue", "slider", default=3.0, max=7.5, text="The Dahlia's Break Effect (as a teammate)"),
    ],
    rotation=["ult", "skill", "break", "fua", "basic", "fua", "basic", "fua", "basic"],
    broken_when=SUPER,
    notes=["E1's extra fixed Toughness reduction (25% of the enemy's Max Toughness) is not counted.",
           "As a teammate her Super Break counts only when the enemy is Weakness Broken in the request (or by the "
           "main character's own switch)."],
)
