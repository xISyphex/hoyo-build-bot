# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/UntilTheFlowersBloomAgain.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Call, Effect, LC, LightConeDef, On, Toggle
from ._common import max_energy

# Params: [CRIT DMG, enemy vulnerability, duration, ERR, Max Energy threshold, ERR per 10 extra Max Energy,
#          max extra Max Energy]
# The ERR (LC(3)) is not among the cone's plain stats in the game data, so it is listed here, always on.


def _energy_err(ctx) -> float:
    """Fribbels: min(LC(6), baseEnergy - LC(4)) / 10 x LC(5) when baseEnergy > LC(4) (no rounding down)."""
    extra = max_energy(ctx) - ctx.cone_param(4)
    return min(ctx.cone_param(6), extra) / 10 * ctx.cone_param(5) if extra > 0 else 0.0


DEFINITION = LightConeDef(
    id="23058",
    name="Until the Flowers Bloom Again",
    effects=[
        Effect("err", LC(3), as_teammate="main_only", source="Until the Flowers Bloom Again"),
        Effect("err", Call(_energy_err, "min(LC(6), Max Energy - LC(4)) / 10 x LC(5)"),
               when=On("maxEnergyErrConversion"), as_teammate="main_only", unconvertible=True, source="Until the Flowers Bloom Again"),
        Effect("vuln", LC(1), target="team", when=On("vulnerability"), source="Until the Flowers Bloom Again"),
    ],
    toggles=[Toggle("maxEnergyErrConversion", default=1, text="ERR from Max Energy above 120"),
             Toggle("vulnerability", default=1, teammate_default=1, text="Enemy vulnerability after the Elation Skill")],
    source="src/lib/conditionals/lightcone/5star/UntilTheFlowersBloomAgain.ts",
)
