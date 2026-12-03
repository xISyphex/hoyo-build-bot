# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/FlickeringStars.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [CRIT Rate, Skill DMG (Radiant Crown), SP count, duration, team DEF ignore]
DEFINITION = LightConeDef(
    id="23061",
    name="Flickering Stars",
    effects=[
        Effect("dmg", LC(1), tags=Tag.SKILL, when=On("radiantCrown"), as_teammate="main_only", source="Flickering Stars"),
        Effect("def_pen", LC(4), target="team", when=On("radiantCrown"), source="Flickering Stars"),
    ],
    toggles=[Toggle("radiantCrown", default=1, teammate_default=1, text="Radiant Crown")],
    source="src/lib/conditionals/lightcone/5star/FlickeringStars.ts",
)
