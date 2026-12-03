# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/TheFlowerRemembers.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [CRIT DMG, memosprite CRIT DMG]
DEFINITION = LightConeDef(
    id="21057",
    name="The Flower Remembers",
    effects=[Effect("cd_boost", LC(1), target="memo", when=On("memoCdBoost"), source="The Flower Remembers")],
    toggles=[Toggle("memoCdBoost", default=1, text="Memosprite CRIT DMG")],
    source="src/lib/conditionals/lightcone/4star/TheFlowerRemembers.ts",
)
