# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/TheMolesWelcomeYou.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, Tog, Toggle

# Params: [ATK% per Mischievous stack]
DEFINITION = LightConeDef(
    id="21005",
    name="The Moles Welcome You",
    # 3 stacks at most (Basic ATK, Skill, Ultimate): a literal of the game text.
    effects=[Effect("atk%", LC(0) * Tog("atkBuffStacks"), source="The Moles Welcome You")],
    toggles=[Toggle("atkBuffStacks", "slider", default=3, max=3, text="Mischievous stacks")],
    source="src/lib/conditionals/lightcone/4star/TheMolesWelcomeYou.ts",
)
