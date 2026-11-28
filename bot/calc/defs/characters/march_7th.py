# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1000/March7th.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""March 7th (Preservation). Fribbels scores her by her Skill Shield (DEF x scaling + flat); Shield bonuses are not
modelled."""

from ...model import Ability, CharacterDef, Eidolon, Hit, IfV, P, Tag

DEFINITION = CharacterDef(
    id="1001",
    name="March 7th",
    source="src/lib/conditionals/character/1000/March7th.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=20)]),
        # Talent Counter (E4: + 30% of DEF)
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=P("talent", 0), def_=IfV(Eidolon(4), 0.30), toughness=10)]),
        # Fribbels' sort: the Skill Shield, 57% of DEF + 760 at Lv. 10
        "shield": Ability("shield", [Hit("buff", Tag.NONE, src="def", ratio=P("skill", 0), flat=P("skill", 3),
                                         label="Skill Shield")], turn=False),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[],
    rotation=["shield"],
    notes=["As the main character she is scored by her Skill Shield (Fribbels' combo is two Skill Shields)."],
)
