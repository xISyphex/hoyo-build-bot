# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/UponTheFirstEchoOfAha.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [base SPD, Punchline, turns, team DEF ignore]
DEFINITION = LightConeDef(
    id="23065",
    name="Upon the First Echo of \"Aha\"",
    effects=[Effect("def_pen", LC(3), target="team", when=On("teamDefPen"), source="Upon the First Echo of \"Aha\"")],
    toggles=[Toggle("teamDefPen", default=1, teammate_default=1, text="Team DEF ignore")],
    source="src/lib/conditionals/lightcone/5star/UponTheFirstEchoOfAha.ts",
)
