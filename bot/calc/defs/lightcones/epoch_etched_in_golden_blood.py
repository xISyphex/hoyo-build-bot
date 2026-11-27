# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/5star/EpochEtchedInGoldenBlood.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [ATK%, -, Skill Points, Skill DMG for the Skill's target, duration]
DEFINITION = LightConeDef(
    id="23048",
    name="Epoch Etched in Golden Blood",
    effects=[Effect("dmg", LC(3), target="team", tags=Tag.SKILL, when=On("skillDmgBoost"), as_teammate="teammate_only",
                    source="Epoch Etched in Golden Blood")],
    toggles=[Toggle("skillDmgBoost", default=0, teammate_default=1, text="Skill DMG from the wearer's Skill")],
    source="src/lib/conditionals/lightcone/5star/EpochEtchedInGoldenBlood.ts",
)
