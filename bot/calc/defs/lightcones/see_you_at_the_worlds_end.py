# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/SeeYouAtTheWorldsEnd.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Call, Effect, LC, LightConeDef, TeamHas

# Params: [CRIT DMG per Elation character, extra CRIT DMG with Aeon ★ Aha]


def _elation_cd(ctx) -> float:
    """Fribbels: countTeamPath(Elation) x LC(0)."""
    return ctx.team_path_count("Elation") * ctx.cone_param(0)


DEFINITION = LightConeDef(
    id="22009",
    name="See You at the World's End!",
    effects=[
        Effect("cd", Call(_elation_cd, "Elation characters x LC(0)"), as_teammate="main_only", source="See You at the World's End!"),
        Effect("cd", LC(1), when=TeamHas("1511"), as_teammate="main_only", source="See You at the World's End!"),
    ],
    source="src/lib/conditionals/lightcone/4star/SeeYouAtTheWorldsEnd.ts",
)
