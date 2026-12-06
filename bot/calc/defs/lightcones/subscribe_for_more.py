# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/SubscribeForMore.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [Basic ATK and Skill DMG, extra at full Energy]
DEFINITION = LightConeDef(
    id="21017",
    name="Subscribe for More!",
    effects=[
        Effect("dmg", LC(0), tags=Tag.BASIC | Tag.SKILL, source="Subscribe for More!"),
        Effect("dmg", LC(1), tags=Tag.BASIC | Tag.SKILL, when=On("maxEnergyDmgBoost"), source="Subscribe for More!"),
    ],
    toggles=[Toggle("maxEnergyDmgBoost", default=1, text="Energy at max")],
    source="src/lib/conditionals/lightcone/4star/SubscribeForMore.ts",
)
