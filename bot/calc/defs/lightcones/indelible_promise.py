# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/IndeliblePromise.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [Break Effect, CRIT Rate after the Ultimate, duration]
DEFINITION = LightConeDef(
    id="21042",
    name="Indelible Promise",
    effects=[Effect("cr", LC(1), when=On("crBuff"), source="Indelible Promise")],
    toggles=[Toggle("crBuff", default=1, text="CRIT Rate after the Ultimate")],
    source="src/lib/conditionals/lightcone/4star/IndeliblePromise.ts",
)
