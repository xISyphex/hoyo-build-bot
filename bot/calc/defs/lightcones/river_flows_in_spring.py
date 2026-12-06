# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/RiverFlowsInSpring.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [SPD%, DMG]
DEFINITION = LightConeDef(
    id="21024",
    name="River Flows in Spring",
    effects=[
        Effect("spd%", LC(0), when=On("spdDmgBuff"), source="River Flows in Spring"),
        Effect("dmg", LC(1), when=On("spdDmgBuff"), source="River Flows in Spring"),
    ],
    toggles=[Toggle("spdDmgBuff", default=1, text="SPD and DMG until hit")],
    source="src/lib/conditionals/lightcone/4star/RiverFlowsInSpring.ts",
)
