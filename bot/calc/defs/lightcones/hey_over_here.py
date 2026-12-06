# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/HeyOverHere.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [HP%, Outgoing Healing after the Skill, duration]
DEFINITION = LightConeDef(
    id="22001",
    name="Hey, Over Here",
    effects=[Effect("ohb", LC(1), when=On("postSkillHealBuff"), source="Hey, Over Here")],
    toggles=[Toggle("postSkillHealBuff", default=1, text="Outgoing Healing after the Skill")],
    source="src/lib/conditionals/lightcone/4star/HeyOverHere.ts",
)
