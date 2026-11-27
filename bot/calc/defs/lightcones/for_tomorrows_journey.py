# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/ForTomorrowsJourney.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [ATK%, DMG after the Ultimate, duration]
DEFINITION = LightConeDef(
    id="22002",
    name="For Tomorrow's Journey",
    effects=[Effect("dmg", LC(1), when=On("ultDmgBuff"), source="For Tomorrow's Journey")],
    toggles=[Toggle("ultDmgBuff", default=1, text="DMG after the Ultimate")],
    source="src/lib/conditionals/lightcone/4star/ForTomorrowsJourney.ts",
)
