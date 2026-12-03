# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/LingeringTear.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [energy, CRIT DMG]
DEFINITION = LightConeDef(
    id="20024",
    name="Lingering Tear",
    effects=[Effect("cd", LC(1), when=On("cdBuff"), source="Lingering Tear")],
    toggles=[Toggle("cdBuff", default=1, text="CRIT DMG")],
    source="src/lib/conditionals/lightcone/3star/LingeringTear.ts",
)
