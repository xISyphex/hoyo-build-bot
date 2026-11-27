# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/NeverForgetHerFlame.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [Break Effect, Break DMG for the wearer and one teammate]
DEFINITION = LightConeDef(
    id="23050",
    name="Never Forget Her Flame",
    effects=[
        Effect("dmg", LC(1), tags=Tag.BREAK, when=On("breakDmgBuff"), as_teammate="main_only", source="Never Forget Her Flame"),
        Effect("dmg", LC(1), target="ally", tags=Tag.BREAK, when=On("breakDmgBuff"), as_teammate="teammate_only",
               source="Never Forget Her Flame"),
    ],
    toggles=[Toggle("breakDmgBuff", default=1, teammate_default=1, text="Break DMG on entering combat")],
    source="src/lib/conditionals/lightcone/5star/NeverForgetHerFlame.ts",
)
