# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/MutualDemise.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [HP threshold, CRIT Rate below it]
DEFINITION = LightConeDef(
    id="20016",
    name="Mutual Demise",
    effects=[Effect("cr", LC(1), when=On("selfHp80CrBuff"), source="Mutual Demise")],
    toggles=[Toggle("selfHp80CrBuff", default=1, text="Wearer's HP below 80%")],
    source="src/lib/conditionals/lightcone/3star/MutualDemise.ts",
)
