# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/MushyShroomysAdventures.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [Elation, Elation DMG taken by enemies, duration]
DEFINITION = LightConeDef(
    id="21064",
    name="Mushy Shroomy's Adventures",
    effects=[Effect("vuln", LC(1), target="team", tags=Tag.ELATION, when=On("elationVulnerability"), source="Mushy Shroomy's Adventures")],
    toggles=[Toggle("elationVulnerability", default=1, teammate_default=1, text="Enemy Elation DMG vulnerability")],
    source="src/lib/conditionals/lightcone/4star/MushyShroomysAdventures.ts",
)
