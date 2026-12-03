# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/CarveTheMoonWeaveTheClouds.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Toggle

# Params: [team ATK%, team CRIT DMG, team ERR] (one of them at a time, picked at random)
DEFINITION = LightConeDef(
    id="21032",
    name="Carve the Moon, Weave the Clouds",
    effects=[
        Effect("atk%", LC(0), target="team", when=On("atkBuffActive"), source="Carve the Moon, Weave the Clouds"),
        Effect("cd", LC(1), target="team", when=On("cdBuffActive"), source="Carve the Moon, Weave the Clouds"),
        Effect("err", LC(2), target="team", when=On("errBuffActive"), source="Carve the Moon, Weave the Clouds"),
    ],
    toggles=[Toggle("atkBuffActive", default=0, teammate_default=0, text="Team ATK active"),
             Toggle("cdBuffActive", default=0, teammate_default=0, text="Team CRIT DMG active"),
             Toggle("errBuffActive", default=1, teammate_default=1, text="Team ERR active")],
    source="src/lib/conditionals/lightcone/4star/CarveTheMoonWeaveTheClouds.ts",
)
