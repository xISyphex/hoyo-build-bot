# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/WhenSheDecidedToSee.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [SPD%, team CRIT Rate, team CRIT DMG, duration, wearer's ERR, energy]
DEFINITION = LightConeDef(
    id="23054",
    name="When She Decided to See",
    effects=[
        Effect("err", LC(4), when=On("greatFortune"), as_teammate="main_only", source="When She Decided to See"),
        Effect("cr", LC(1), target="team", when=On("greatFortune"), source="When She Decided to See"),
        Effect("cd", LC(2), target="team", when=On("greatFortune"), source="When She Decided to See"),
    ],
    toggles=[Toggle("greatFortune", default=1, teammate_default=1, text="Great Fortune")],
    source="src/lib/conditionals/lightcone/5star/WhenSheDecidedToSee.ts",
)
