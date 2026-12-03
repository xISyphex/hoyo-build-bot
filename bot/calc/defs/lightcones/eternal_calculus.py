# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/EternalCalculus.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, Enemies, LC, LightConeDef, On, Tog, Toggle

# Params: [ATK%, ATK% per enemy hit, enemies for the SPD buff, SPD%, duration]
DEFINITION = LightConeDef(
    id="24004",
    name="Eternal Calculus",
    effects=[
        Effect("atk%", LC(1) * Tog("atkBuffStacks"), source="Eternal Calculus"),
        Effect("spd%", LC(3), when=On("spdBuff"), source="Eternal Calculus"),
    ],
    # 5 stacks at most: a literal of the game text (not a param).
    toggles=[Toggle("atkBuffStacks", "slider", default=5, max=5, text="Enemies hit by the last attack"),
             Toggle("spdBuff", default=0, text="SPD after hitting 3 or more enemies")],
    source="src/lib/conditionals/lightcone/5star/EternalCalculus.ts",
)
