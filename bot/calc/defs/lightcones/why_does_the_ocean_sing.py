# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/WhyDoesTheOceanSing.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Tog, Toggle

# Params: [EHR, Enthrallment chance, duration, DoT vulnerability per debuff, max stacks, SPD% for attackers, duration]
DEFINITION = LightConeDef(
    id="23047",
    name="Why Does the Ocean Sing",
    effects=[
        Effect("vuln", LC(3) * Tog("dotVulnStacks"), target="team", tags=Tag.DOT, source="Why Does the Ocean Sing"),
        Effect("spd%", LC(5), target="team", when=On("spdBuff"), source="Why Does the Ocean Sing"),
    ],
    toggles=[Toggle("dotVulnStacks", "slider", default=6, teammate_default=6, max=6, text="Enthrallment DoT stacks"),
             Toggle("spdBuff", default=1, teammate_default=1, text="SPD after attacking an Enthralled enemy")],
    source="src/lib/conditionals/lightcone/5star/WhyDoesTheOceanSing.ts",
)
