# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/ThisLoveForever.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, IfV, LC, LightConeDef, On, Toggle

# Params: [SPD%, team CRIT DMG (Verse), enemy vulnerability (Blank), boost of both when both are held]
DEFINITION = LightConeDef(
    id="23052",
    name="This Love, Forever",
    effects=[
        Effect("vuln", LC(2) * IfV(On("cdBoost"), 1 + LC(3), 1), target="team", when=On("vulnerability"),
               source="This Love, Forever"),
        Effect("cd", LC(1) * IfV(On("vulnerability"), 1 + LC(3), 1), target="team", when=On("cdBoost"),
               source="This Love, Forever"),
    ],
    toggles=[Toggle("vulnerability", default=1, teammate_default=1, text="Blank: enemy vulnerability"),
             Toggle("cdBoost", default=1, teammate_default=1, text="Verse: team CRIT DMG")],
    source="src/lib/conditionals/lightcone/5star/ThisLoveForever.ts",
)
