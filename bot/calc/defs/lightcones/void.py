# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/Void.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [EHR at battle start, duration]
DEFINITION = LightConeDef(
    id="20004",
    name="Void",
    effects=[Effect("ehr", LC(0), when=On("initialEhrBuff"), source="Void")],
    toggles=[Toggle("initialEhrBuff", default=1, text="EHR at battle start")],
    source="src/lib/conditionals/lightcone/3star/Void.ts",
)
