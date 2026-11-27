# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/DayOneOfMyNewLife.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [DEF%, team All-Type RES]
DEFINITION = LightConeDef(
    id="21002",
    name="Day One of My New Life",
    # Fribbels counts the All-Type RES as DMG reduction.
    effects=[Effect("dmg_red", LC(1), target="team", when=On("dmgResBuff"), source="Day One of My New Life")],
    toggles=[Toggle("dmgResBuff", default=1, teammate_default=1, text="Team All-Type RES")],
    source="src/lib/conditionals/lightcone/4star/DayOneOfMyNewLife.ts",
)
