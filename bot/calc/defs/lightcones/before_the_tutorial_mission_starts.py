# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/BeforeTheTutorialMissionStarts.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import LightConeDef

# Params: [EHR, energy]
# Fribbels counts nothing beyond the plain stats (energy, healing or other effects it does not model).
DEFINITION = LightConeDef(
    id="22000",
    name="Before the Tutorial Mission Starts",
    effects=[],
    source="src/lib/conditionals/lightcone/4star/BeforeTheTutorialMissionStarts.ts",
)
