# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/ElationBrimmingWithBlessings.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [ATK%, Elation for the Skill or Ult target, duration]
DEFINITION = LightConeDef(
    id="24006",
    name="Elation Brimming With Blessings",
    effects=[
        Effect("elation", LC(1), when=On("elationBuff"), as_teammate="main_only", source="Elation Brimming With Blessings"),
        Effect("elation", LC(1), target="ally", when=On("elationBuff"), as_teammate="teammate_only", source="Elation Brimming With Blessings"),
    ],
    toggles=[Toggle("elationBuff", default=0, teammate_default=1, text="Elation from the wearer's Skill or Ult")],
    source="src/lib/conditionals/lightcone/5star/ElationBrimmingWithBlessings.ts",
)
