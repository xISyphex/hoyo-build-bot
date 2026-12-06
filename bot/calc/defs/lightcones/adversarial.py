# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/Adversarial.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [SPD% after a defeat, duration]
DEFINITION = LightConeDef(
    id="20014",
    name="Adversarial",
    effects=[Effect("spd%", LC(0), when=On("defeatedEnemySpdBuff"), source="Adversarial")],
    toggles=[Toggle("defeatedEnemySpdBuff", default=1, text="SPD after defeating an enemy")],
    source="src/lib/conditionals/lightcone/3star/Adversarial.ts",
)
