# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/MemoriesOfThePast.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LightConeDef

# Params: [Break Effect, energy]
# Fribbels counts nothing beyond the plain stats (energy, healing or other effects it does not model).
DEFINITION = LightConeDef(
    id="21004",
    name="Memories of the Past",
    effects=[],
    source="src/lib/conditionals/lightcone/4star/MemoriesOfThePast.ts",
)
