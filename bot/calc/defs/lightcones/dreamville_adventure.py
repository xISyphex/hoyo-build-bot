# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/DreamvilleAdventure.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [team DMG of the ability type the wearer used last (Childishness)]
DEFINITION = LightConeDef(
    id="21036",
    name="Dreamville Adventure",
    effects=[
        Effect("dmg", LC(0), target="team", tags=Tag.BASIC, when=On("basicDmgBuff"), source="Dreamville Adventure"),
        Effect("dmg", LC(0), target="team", tags=Tag.SKILL, when=On("skillDmgBuff"), source="Dreamville Adventure"),
        Effect("dmg", LC(0), target="team", tags=Tag.ULT, when=On("ultDmgBuff"), source="Dreamville Adventure"),
    ],
    toggles=[Toggle("ultDmgBuff", default=0, teammate_default=0, text="Childishness: Ult DMG"),
             Toggle("skillDmgBuff", default=0, teammate_default=0, text="Childishness: Skill DMG"),
             Toggle("basicDmgBuff", default=0, teammate_default=0, text="Childishness: Basic ATK DMG")],
    source="src/lib/conditionals/lightcone/4star/DreamvilleAdventure.ts",
)
