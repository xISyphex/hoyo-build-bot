# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/InPursuitOfTheWind.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [team Break DMG]
DEFINITION = LightConeDef(
    id="21056",
    name="In Pursuit of the Wind",
    effects=[Effect("dmg", LC(0), target="team", tags=Tag.BREAK, when=On("breakDmgBoost"), source="In Pursuit of the Wind")],
    toggles=[Toggle("breakDmgBoost", default=1, teammate_default=1, text="Team Break DMG")],
    source="src/lib/conditionals/lightcone/4star/InPursuitOfTheWind.ts",
)
