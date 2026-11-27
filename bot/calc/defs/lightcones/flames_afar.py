# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/FlamesAfar.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [HP loss threshold, DMG, heal, duration, cooldown]
DEFINITION = LightConeDef(
    id="21038",
    name="Flames Afar",
    effects=[Effect("dmg", LC(1), when=On("dmgBuff"), source="Flames Afar")],
    toggles=[Toggle("dmgBuff", default=1, text="DMG after losing HP")],
    source="src/lib/conditionals/lightcone/4star/FlamesAfar.ts",
)
