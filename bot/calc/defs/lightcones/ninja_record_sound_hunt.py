# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/NinjaRecordSoundHunt.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [HP%, CRIT DMG after losing or restoring HP, duration]
DEFINITION = LightConeDef(
    id="22003",
    name="Ninja Record: Sound Hunt",
    effects=[Effect("cd", LC(1), when=On("cdBuff"), source="Ninja Record: Sound Hunt")],
    toggles=[Toggle("cdBuff", default=1, text="CRIT DMG after losing or restoring HP")],
    source="src/lib/conditionals/lightcone/4star/NinjaRecordSoundHunt.ts",
)
