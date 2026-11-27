# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/TomorrowTogether.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [CRIT DMG, team Elation after the Ultimate, duration]
DEFINITION = LightConeDef(
    id="22007",
    name="Tomorrow, Together",
    effects=[Effect("elation", LC(1), target="team", when=On("elationBuff"), source="Tomorrow, Together")],
    toggles=[Toggle("elationBuff", default=1, teammate_default=1, text="Team Elation after the Ultimate")],
    source="src/lib/conditionals/lightcone/4star/TomorrowTogether.ts",
)
