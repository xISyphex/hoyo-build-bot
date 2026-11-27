# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/OnTheFallOfAnAeon.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tog, Toggle

# Params: [ATK% per stack, max stacks, DMG after breaking a Weakness, duration]
DEFINITION = LightConeDef(
    id="24000",
    name="On the Fall of an Aeon",
    effects=[
        Effect("atk%", LC(0) * Tog("atkBoostStacks"), source="On the Fall of an Aeon"),
        Effect("dmg", LC(2), when=On("weaknessBreakDmgBuff"), source="On the Fall of an Aeon"),
    ],
    toggles=[Toggle("atkBoostStacks", "slider", default=4, max=4, text="ATK stacks"),
             Toggle("weaknessBreakDmgBuff", default=1, text="DMG after breaking a Weakness")],
    source="src/lib/conditionals/lightcone/5star/OnTheFallOfAnAeon.ts",
)
