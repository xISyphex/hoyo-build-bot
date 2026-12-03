# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/ColorsForTomorrow.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [DEF%, energy, duration, enemy vulnerability, heal]
DEFINITION = LightConeDef(
    id="23055",
    name="Colors for Tomorrow",
    effects=[Effect("vuln", LC(3), target="team", when=On("inkSplashVulnerability"), source="Colors for Tomorrow")],
    toggles=[Toggle("inkSplashVulnerability", default=1, teammate_default=1,
                    text="Enemy vulnerability after the Elation Skill")],
    source="src/lib/conditionals/lightcone/5star/ColorsForTomorrow.ts",
    notes=["The energy and the heal are not counted (as in Fribbels)."],
)
