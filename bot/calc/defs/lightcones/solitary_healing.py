# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/SolitaryHealing.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [Break Effect, DoT DMG after the Ultimate, duration, energy]
DEFINITION = LightConeDef(
    id="24003",
    name="Solitary Healing",
    effects=[Effect("dmg", LC(1), tags=Tag.DOT, when=On("postUltDotDmgBuff"), source="Solitary Healing")],
    toggles=[Toggle("postUltDotDmgBuff", default=1, text="DoT DMG after the Ultimate")],
    source="src/lib/conditionals/lightcone/5star/SolitaryHealing.ts",
)
