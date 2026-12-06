# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/Chorus.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [team ATK%]
DEFINITION = LightConeDef(
    id="20005",
    name="Chorus",
    effects=[Effect("atk%", LC(0), target="team", when=On("inBattleAtkBuff"), source="Chorus")],
    toggles=[Toggle("inBattleAtkBuff", default=1, teammate_default=1, text="Team ATK in battle")],
    source="src/lib/conditionals/lightcone/3star/Chorus.ts",
)
