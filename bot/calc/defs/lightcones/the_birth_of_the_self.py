# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/TheBirthOfTheSelf.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [FUA DMG, enemy HP threshold, extra FUA DMG]
DEFINITION = LightConeDef(
    id="21006",
    name="The Birth of the Self",
    effects=[
        Effect("dmg", LC(0), tags=Tag.FUA, source="The Birth of the Self"),
        Effect("dmg", LC(2), tags=Tag.FUA, when=On("enemyHp50FuaBuff"), source="The Birth of the Self"),
    ],
    toggles=[Toggle("enemyHp50FuaBuff", default=1, text="Enemy HP at 50% or less")],
    source="src/lib/conditionals/lightcone/4star/TheBirthOfTheSelf.ts",
)
