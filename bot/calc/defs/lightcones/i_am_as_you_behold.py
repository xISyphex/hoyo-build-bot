# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/IAmAsYouBehold.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Call, Effect, LC, LightConeDef, On, Tag, Toggle
from ._common import max_energy

# Params: [ATK%, ERR, Ult DMG per Energy consumed, duration, team CRIT DMG, max Ult DMG]
# The ERR (LC(1)) is a plain stat of the cone in the game data, so it is not listed again here.


def _ult_dmg(ctx) -> float:
    """Fribbels: min(LC(5), baseEnergy x LC(2)) (the whole Max Energy is consumed)."""
    return min(ctx.cone_param(5), max_energy(ctx) * ctx.cone_param(2))


DEFINITION = LightConeDef(
    id="23062",
    name="I Am As You Behold",
    effects=[
        Effect("dmg", Call(_ult_dmg, "min(LC(5), Max Energy x LC(2))"), tags=Tag.ULT,
               when=On("ultimateEnergyDmgBoost"), as_teammate="main_only", source="I Am As You Behold"),
        Effect("cd", LC(4), target="team", when=On("kingsEntertainment"), source="I Am As You Behold"),
    ],
    toggles=[Toggle("ultimateEnergyDmgBoost", default=1, text="Ult DMG per Energy consumed"),
             Toggle("kingsEntertainment", default=1, teammate_default=1, text="King's Entertainment: team CRIT DMG")],
    source="src/lib/conditionals/lightcone/5star/IAmAsYouBehold.ts",
)
