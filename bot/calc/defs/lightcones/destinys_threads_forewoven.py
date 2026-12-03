# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/DestinysThreadsForewoven.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, Scale

# Params: [Effect RES, DEF step, DMG per step, max DMG]
# Fribbels' finalizer reads the full combat DEF: floor(DEF / LC(1)) x LC(2), at most LC(3).
DEFINITION = LightConeDef(
    id="21039",
    name="Destiny's Threads Forewoven",
    effects=[Effect("dmg", Scale("def", LC(2), step=LC(1), cap=LC(3), convertible=False), source="Destiny's Threads Forewoven")],
    source="src/lib/conditionals/lightcone/4star/DestinysThreadsForewoven.ts",
)
