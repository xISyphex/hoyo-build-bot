# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/HolidayThermaeEscapade.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [DMG, Vulnerability chance, enemy vulnerability, duration]
DEFINITION = LightConeDef(
    id="21061",
    name="Holiday Thermae Escapade",
    effects=[Effect("vuln", LC(2), target="team", when=On("vulnerability"), source="Holiday Thermae Escapade")],
    toggles=[Toggle("vulnerability", default=1, teammate_default=1, text="Enemy Vulnerability")],
    source="src/lib/conditionals/lightcone/4star/HolidayThermaeEscapade.ts",
)
