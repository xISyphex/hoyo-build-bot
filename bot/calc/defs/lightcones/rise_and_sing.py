# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/RiseAndSing.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [HP%, action advance, team SPD% (New Melody), duration]
DEFINITION = LightConeDef(
    id="23063",
    name="Rise and Sing",
    effects=[Effect("spd%", LC(2), target="team", when=On("newMelodySpdBuff"), source="Rise and Sing")],
    toggles=[Toggle("newMelodySpdBuff", default=1, teammate_default=1, text="New Melody: team SPD")],
    source="src/lib/conditionals/lightcone/5star/RiseAndSing.ts",
)
