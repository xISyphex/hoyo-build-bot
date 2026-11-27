# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/Sneering.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [Elation during the Elation Skill]
DEFINITION = LightConeDef(
    id="20023",
    name="Sneering",
    effects=[Effect("elation", LC(0), actions=("elation_skill",), when=On("elationBuff"), source="Sneering")],
    toggles=[Toggle("elationBuff", default=1, text="Elation during the Elation Skill")],
    source="src/lib/conditionals/lightcone/3star/Sneering.ts",
)
