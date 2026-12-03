# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/MemorysCurtainNeverFalls.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [SPD%, team DMG after the Skill, duration]
DEFINITION = LightConeDef(
    id="24005",
    name="Memory's Curtain Never Falls",
    effects=[Effect("dmg", LC(1), target="team", when=On("teamDmgBoost"), source="Memory's Curtain Never Falls")],
    toggles=[Toggle("teamDmgBoost", default=1, teammate_default=1, text="Team DMG after the Skill")],
    source="src/lib/conditionals/lightcone/5star/MemorysCurtainNeverFalls.ts",
)
