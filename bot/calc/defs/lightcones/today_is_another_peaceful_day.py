# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/TodayIsAnotherPeacefulDay.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Call, Effect, LC, LightConeDef, On, Toggle
from ._common import max_energy

# Params: [DMG per point of Max Energy, max Energy counted]


def _energy_dmg(ctx) -> float:
    """Fribbels: min(LC(1), baseEnergy) x LC(0)."""
    return min(ctx.cone_param(1), max_energy(ctx)) * ctx.cone_param(0)


DEFINITION = LightConeDef(
    id="21034",
    name="Today Is Another Peaceful Day",
    effects=[Effect("dmg", Call(_energy_dmg, "min(LC(1), Max Energy) x LC(0)"), when=On("maxEnergyDmgBoost"),
                    source="Today Is Another Peaceful Day")],
    toggles=[Toggle("maxEnergyDmgBoost", default=1, text="DMG from Max Energy")],
    source="src/lib/conditionals/lightcone/4star/TodayIsAnotherPeacefulDay.ts",
)
