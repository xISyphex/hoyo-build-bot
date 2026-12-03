# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/3star/CollapsingSky.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [Basic ATK and Skill DMG]
DEFINITION = LightConeDef(
    id="20002",
    name="Collapsing Sky",
    effects=[Effect("dmg", LC(0), tags=Tag.BASIC | Tag.SKILL, when=On("basicSkillDmgBuff"), source="Collapsing Sky")],
    toggles=[Toggle("basicSkillDmgBuff", default=1, text="Basic ATK and Skill DMG")],
    source="src/lib/conditionals/lightcone/3star/CollapsingSky.ts",
)
