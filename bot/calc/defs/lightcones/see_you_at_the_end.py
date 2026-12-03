# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/SeeYouAtTheEnd.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [CRIT DMG, Skill and FUA DMG]
DEFINITION = LightConeDef(
    id="21062",
    name="See You at the End",
    effects=[Effect("dmg", LC(1), tags=Tag.SKILL | Tag.FUA, when=On("skillFuaDmgBoost"), source="See You at the End")],
    toggles=[Toggle("skillFuaDmgBoost", default=1, text="Skill and FUA DMG")],
    source="src/lib/conditionals/lightcone/4star/SeeYouAtTheEnd.ts",
)
