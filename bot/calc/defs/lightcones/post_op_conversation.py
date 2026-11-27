# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/lightcone/4star/PostOpConversation.ts, branch main as of 2026-11-23. Numbers re-pointed to game data params.

from ...model import Effect, LC, LightConeDef, On, Tag, Toggle

# Params: [ERR, Outgoing Healing of the Ultimate]
DEFINITION = LightConeDef(
    id="21000",
    name="Post-Op Conversation",
    effects=[Effect("ohb", LC(1), tags=Tag.ULT, when=On("postUltHealingBoost"), source="Post-Op Conversation")],
    toggles=[Toggle("postUltHealingBoost", default=1, text="Outgoing Healing of the Ultimate")],
    source="src/lib/conditionals/lightcone/4star/PostOpConversation.ts",
)
