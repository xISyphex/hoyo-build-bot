# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/FlyIntoAPinkTomorrow.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, OwnerIs, Tag, Toggle

# Params: [CRIT DMG, team DMG, Enhanced Basic ATK DMG] (both only when worn by Trailblazer (Remembrance))
_TRAILBLAZER = OwnerIs("8007") | OwnerIs("8008")

DEFINITION = LightConeDef(
    id="22006",
    name="Fly Into a Pink Tomorrow",
    effects=[
        # Fribbels boosts every Basic ATK of the wearer (the Enhanced Basic ATK is its Basic ATK).
        Effect("dmg", LC(2), tags=Tag.BASIC, when=On("enhancedBasicBoost") & _TRAILBLAZER, as_teammate="main_only",
               source="Fly Into a Pink Tomorrow"),
        Effect("dmg", LC(1), target="team", when=On("dmgBoost") & _TRAILBLAZER, source="Fly Into a Pink Tomorrow"),
    ],
    toggles=[Toggle("dmgBoost", default=1, teammate_default=1, text="Team DMG (Trailblazer wearer)"),
             Toggle("enhancedBasicBoost", default=1, text="Enhanced Basic ATK DMG (Trailblazer wearer)")],
    source="src/lib/conditionals/lightcone/4star/FlyIntoAPinkTomorrow.ts",
)
