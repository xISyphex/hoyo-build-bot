# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/PoisedToBloom.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Call, Effect, LC, LightConeDef, On, Toggle

# Params: [ATK%, CRIT DMG for characters sharing a Path]


def _shared_path_cd(ctx) -> float:
    """Fribbels: LC(1) when countTeamPath(context, context.path) >= 2, the main character's Path."""
    paths = ctx.team.paths
    return ctx.cone_param(1) if paths and paths.count(paths[0]) >= 2 else 0.0


DEFINITION = LightConeDef(
    id="21046",
    name="Poised to Bloom",
    effects=[Effect("cd", Call(_shared_path_cd, "LC(1) if 2+ of the main character's Path"), target="team",
                    when=On("cdBuff"), source="Poised to Bloom")],
    toggles=[Toggle("cdBuff", default=1, teammate_default=1, text="CRIT DMG when 2 or more share a Path")],
    source="src/lib/conditionals/lightcone/4star/PoisedToBloom.ts",
)
