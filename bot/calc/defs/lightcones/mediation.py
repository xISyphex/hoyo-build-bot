# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/Mediation.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [team SPD at battle start, duration]
DEFINITION = LightConeDef(
    id="20019",
    name="Mediation",
    effects=[Effect("spd", LC(0), target="team", when=On("initialSpdBuff"), source="Mediation")],
    toggles=[Toggle("initialSpdBuff", default=0, teammate_default=0, text="Team SPD at battle start")],
    source="src/lib/conditionals/lightcone/3star/Mediation.ts",
)
