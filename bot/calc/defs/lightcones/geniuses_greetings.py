# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/GeniusesGreetings.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [ATK%, Basic ATK DMG of the wearer and memosprite, duration]
DEFINITION = LightConeDef(
    id="21051",
    name="Geniuses' Greetings",
    effects=[Effect("dmg", LC(1), target="self+memo", tags=Tag.BASIC, when=On("basicDmgBoost"), source="Geniuses' Greetings")],
    toggles=[Toggle("basicDmgBoost", default=1, text="Basic ATK DMG after the Ultimate")],
    source="src/lib/conditionals/lightcone/4star/GeniusesGreetings.ts",
)
