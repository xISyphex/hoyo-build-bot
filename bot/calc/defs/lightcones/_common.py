"""Helpers shared by the light cone definitions (not a definition: modules starting with _ are skipped)."""


def max_energy(ctx) -> float:
    """The wearer's Max Energy from the game data (Fribbels' context.baseEnergy)."""
    return float(ctx.gd.character(str(ctx.owner["id"])).get("max_sp") or 0)
