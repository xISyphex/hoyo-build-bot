# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/Feixiao.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""Feixiao. Her Ultimate is 6 Boltsunder Blitz / Waraxe Skyward hits (122008, with the bonus multiplier) and a final
hit, counted as Ultimate and Follow-up DMG (A4). The weaknessBrokenUlt switch counts the enemy as Weakness Broken."""

from ...model import Ability, AshHit, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, T, Tag, Toggle, Trace

BLITZ = "{id}08"
E6 = Eidolon(6) & On("e6Buffs")
FUA_ATK = P("talent", 0) + IfV(E6, 1.40)
FUA_TOUGH = 5 + IfV(Eidolon(4), 5)



def _ult_hits(broken: bool) -> list[AshHit]:
    """Fribbels' Ultimate hit order: 6 Blitz/Skyward hits (split 10/90 on a broken target) and the final hit."""
    each = [AshHit("single", 0.1285 * 0.1), AshHit("single", 0.1285 * 0.9)] if broken else [AshHit("single", 0.1285)]
    return each * 6 + [AshHit("single", 0.2285)]


DEFINITION = CharacterDef(
    id="1220",
    name="Feixiao",
    source="src/lib/conditionals/character/1200/Feixiao.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0), toughness=20)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT | Tag.FUA,
                                   atk=6 * (P("ult", 0, sid=BLITZ) + P("ult", 1, sid=BLITZ)) + P("ult", 0),
                                   toughness=30)],
                       ashblazing=lambda ctx: _ult_hits(bool(ctx.toggle("weaknessBrokenUlt")))),
        # E6: the Talent's Follow-up ATK also counts as Ultimate DMG
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=FUA_ATK, toughness=FUA_TOUGH, when=~E6),
                               Hit("crit", Tag.FUA | Tag.ULT, atk=FUA_ATK, toughness=FUA_TOUGH, when=E6)],
                       ashblazing=[AshHit("single", 1.0)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("break_eff", 1.00, tags=Tag.ULT, when=~On("weaknessBrokenUlt"), as_teammate="main_only",
               source="Ultimate"),
        Effect("cd", T(2, 0), tags=Tag.FUA, when=Trace(2), as_teammate="main_only", source="Trace A4"),
        Effect("atk%", T(3, 0), when=Trace(3) & On("skillAtkBuff"), as_teammate="main_only", source="Trace A6"),
        Effect("dmg", P("talent", 4), when=On("talentDmgBuff"), as_teammate="main_only", source="Talent"),
        # E1: +10% of the original DMG per Blitz/Skyward hit, 5 stacks: Fribbels' 0.3071 Final DMG on the Ultimate
        Effect("final", 0.3071, tags=Tag.ULT, when=Eidolon(1) & On("e1OriginalDmgBoost"), as_teammate="main_only",
               source="E1"),
        Effect("spd%", 0.08, when=Eidolon(4) & On("e4Buffs"), as_teammate="main_only", source="E4"),
        Effect("res_pen", 0.20, tags=Tag.ULT, when=E6, as_teammate="main_only", source="E6"),
    ],
    toggles=[
        Toggle("weaknessBrokenUlt", default=1, text="Enemy Weakness Broken during the Ultimate"),
        Toggle("talentDmgBuff", default=1, text="Talent DMG buff"),
        Toggle("skillAtkBuff", default=1, text="A6: ATK after the Skill"),
        Toggle("e1OriginalDmgBoost", default=1, text="E1: Ultimate DMG"),
        Toggle("e4Buffs", default=1, text="E4: SPD"),
        Toggle("e6Buffs", default=1, text="E6: Ultimate RES PEN and Follow-up as Ultimate DMG"),
    ],
    rotation=["ult", "skill", "fua", "fua", "ult", "skill", "fua", "fua"],
    broken_when=On("weaknessBrokenUlt"),
)
