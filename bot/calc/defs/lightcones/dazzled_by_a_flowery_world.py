# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/DazzledByAFloweryWorld.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Tog, Toggle

# Params: [CRIT DMG, SP limit per Elation ally, max SP, team Elation (Stream Promo), max stacks, Elation DEF ignore
#          per SP consumed, SP for Stream Promo]
DEFINITION = LightConeDef(
    id="23053",
    name="Dazzled by a Flowery World",
    effects=[
        Effect("def_pen", LC(5) * Tog("spConsumedStacks"), tags=Tag.ELATION, as_teammate="main_only", source="Dazzled by a Flowery World"),
        Effect("elation", LC(3), target="team", when=On("elationBuff"), source="Dazzled by a Flowery World"),
    ],
    toggles=[Toggle("spConsumedStacks", "slider", default=4, max=4, text="Skill Points consumed"),
             Toggle("elationBuff", default=1, teammate_default=1, text="Stream Promo: team Elation")],
    source="src/lib/conditionals/lightcone/5star/DazzledByAFloweryWorld.ts",
)
