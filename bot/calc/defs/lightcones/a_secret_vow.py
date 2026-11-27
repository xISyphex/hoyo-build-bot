# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/ASecretVow.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [DMG, extra DMG against enemies with a higher HP percentage]
DEFINITION = LightConeDef(
    id="21012",
    name="A Secret Vow",
    effects=[Effect("dmg", LC(1), when=On("enemyHpHigherDmgBoost"), source="A Secret Vow")],
    toggles=[Toggle("enemyHpHigherDmgBoost", default=1, text="Enemy HP percentage at or above the wearer's")],
    source="src/lib/conditionals/lightcone/4star/ASecretVow.ts",
)
