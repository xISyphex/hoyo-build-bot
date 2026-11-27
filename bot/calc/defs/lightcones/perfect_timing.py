# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/PerfectTiming.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Scale, Toggle

# Params: [Effect RES, Outgoing Healing per Effect RES, max Outgoing Healing]
DEFINITION = LightConeDef(
    id="21014",
    name="Perfect Timing",
    effects=[Effect("ohb", Scale("res", LC(1), cap=LC(2)), when=On("resToHealingBoost"), source="Perfect Timing")],
    toggles=[Toggle("resToHealingBoost", default=1, text="Outgoing Healing from Effect RES")],
    source="src/lib/conditionals/lightcone/4star/PerfectTiming.ts",
)
