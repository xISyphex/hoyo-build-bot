# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/UntoTomorrowsMorrow.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [Outgoing Healing, HP threshold, DMG of allies above it]
DEFINITION = LightConeDef(
    id="21055",
    name="Unto Tomorrow's Morrow",
    effects=[Effect("dmg", LC(2), target="team", when=On("hp50DmgBoost"), source="Unto Tomorrow's Morrow")],
    toggles=[Toggle("hp50DmgBoost", default=1, teammate_default=1, text="Allies at 50% HP or more")],
    source="src/lib/conditionals/lightcone/4star/UntoTomorrowsMorrow.ts",
)
