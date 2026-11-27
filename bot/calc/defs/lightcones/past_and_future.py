# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/PastAndFuture.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [DMG for the next ally, duration]
DEFINITION = LightConeDef(
    id="21025",
    name="Past and Future",
    effects=[Effect("dmg", LC(0), target="ally", when=On("postSkillDmgBuff"), as_teammate="teammate_only",
                    source="Past and Future")],
    toggles=[Toggle("postSkillDmgBuff", default=0, teammate_default=1, text="DMG after the wearer's Skill")],
    source="src/lib/conditionals/lightcone/4star/PastAndFuture.ts",
)
