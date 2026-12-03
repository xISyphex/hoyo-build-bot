# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/ThisIsMe.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import LightConeDef

# Params: [DEF%, Ult DMG increase as a share of DEF]
DEFINITION = LightConeDef(
    id="21030",
    name="This Is Me!",
    effects=[],
    source="src/lib/conditionals/lightcone/4star/ThisIsMe.ts",
    notes=["The Ultimate's DEF-scaling extra DMG is not counted (not implemented in Fribbels either)."],
)
