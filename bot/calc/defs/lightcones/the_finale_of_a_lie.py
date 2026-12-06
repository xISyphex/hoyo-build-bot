# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/TheFinaleOfALie.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [CRIT Rate, FUA count, duration, ATK% (Umbra Devourer), enemy vulnerability]
DEFINITION = LightConeDef(
    id="23056",
    name="The Finale of a Lie",
    effects=[
        Effect("atk%", LC(3), when=On("umbraDevourerBuff"), as_teammate="main_only", source="The Finale of a Lie"),
        Effect("vuln", LC(4), target="team", when=On("umbraDevourerBuff"), source="The Finale of a Lie"),
    ],
    toggles=[Toggle("umbraDevourerBuff", default=1, teammate_default=1, text="Umbra Devourer")],
    source="src/lib/conditionals/lightcone/5star/TheFinaleOfALie.ts",
)
