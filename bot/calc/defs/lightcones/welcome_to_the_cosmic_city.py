# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/WelcomeToTheCosmicCity.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [SPD%, Elation DEF ignore, Punchline, Basic ATK count]
DEFINITION = LightConeDef(
    id="23057",
    name="Welcome to the Cosmic City",
    effects=[Effect("def_pen", LC(1), tags=Tag.ELATION, when=On("elationDefPen"), as_teammate="main_only",
                    source="Welcome to the Cosmic City")],
    toggles=[Toggle("elationDefPen", default=1, text="Elation DMG DEF ignore")],
    source="src/lib/conditionals/lightcone/5star/WelcomeToTheCosmicCity.ts",
    notes=["The Punchline points are not counted (as in Fribbels)."],
)
