# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/ALittleGetaway.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [Elation, DEF ignore during the Elation Skill]
DEFINITION = LightConeDef(
    id="21066",
    name="A Little Getaway",
    effects=[Effect("def_pen", LC(1), actions=("elation_skill",), when=On("elationSkillDefPen"), source="A Little Getaway")],
    toggles=[Toggle("elationSkillDefPen", default=1, text="DEF ignore during the Elation Skill")],
    source="src/lib/conditionals/lightcone/4star/ALittleGetaway.ts",
)
