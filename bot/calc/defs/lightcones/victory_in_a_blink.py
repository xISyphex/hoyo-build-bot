# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/VictoryInABlink.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [CRIT DMG, team DMG, duration]
DEFINITION = LightConeDef(
    id="21050",
    name="Victory In a Blink",
    effects=[Effect("dmg", LC(1), target="team", when=On("teamDmgBuff"), source="Victory In a Blink")],
    toggles=[Toggle("teamDmgBuff", default=1, teammate_default=1, text="Team DMG after the memosprite's ally ability")],
    source="src/lib/conditionals/lightcone/4star/VictoryInABlink.ts",
)
