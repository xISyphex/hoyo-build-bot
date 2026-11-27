# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/NightOnTheMilkyWay.ts, branch main as of 2026-11-16. Numbers re-pointed to game data params.

from ...model import LC, Effect, Enemies, LightConeDef, On, Toggle

# Params: [DMG after a Weakness Break, ATK% per enemy on the field]
# Fribbels: enemyCount x LC(1) (the request's enemy count, 1 / 3 / 5, so the 5-stack cap never binds).
DEFINITION = LightConeDef(
    id="23000",
    name="Night on the Milky Way",
    effects=[
        Effect("atk%", LC(1) * Enemies(), when=On("enemyCountAtkBuff"), source="Night on the Milky Way"),
        Effect("dmg", LC(0), when=On("enemyWeaknessBreakDmgBuff"), source="Night on the Milky Way"),
    ],
    toggles=[Toggle("enemyCountAtkBuff", default=1, text="ATK per enemy on the field"),
             Toggle("enemyWeaknessBreakDmgBuff", default=1, text="DMG after a Weakness Break")],
    source="src/lib/conditionals/lightcone/5star/NightOnTheMilkyWay.ts",
)
