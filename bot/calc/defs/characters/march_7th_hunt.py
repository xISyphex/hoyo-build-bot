# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/1200/March7thImaginary.ts, branch main as of 2026-11-27. Numbers re-pointed to game data params.
"""March 7th (The Hunt). Skill 122408 is her enhanced Basic ATK (basicAttackHits hits); with a DMG-path Shifu every
hit adds the Skill's Additional DMG, with a support Shifu the Toughness reduction doubles. As a teammate she gives
her Shifu (the main character) SPD, and CRIT DMG and Break Effect (A6)."""

from ...model import Ability, AshHit, CharacterDef, Effect, Eidolon, Hit, IfV, On, P, T, Tag, Tog, Toggle, Trace

ENH = On("enhancedBasic")
HITS = Tog("basicAttackHits")
MASTER = On("masterBuff")

DEFINITION = CharacterDef(
    id="1224",
    name="March 7th",
    source="src/lib/conditionals/character/1200/March7thImaginary.ts",
    abilities={
        "basic": Ability("basic", [
            Hit("crit", Tag.BASIC, atk=IfV(ENH, P("basic", 0, sid="{id}08") * HITS, P("basic", 0)),
                toughness=IfV(On("masterToughnessRedBuff"), 2, 1) * IfV(ENH, 5 * HITS, 10)),
            Hit("additional", Tag.ADDITIONAL, atk=P("skill", 1) * IfV(ENH, HITS, 1), when=On("masterAdditionalDmgBuff"),
                label="Shifu Additional DMG"),
        ]),
        "ult": Ability("ult", [Hit("crit", Tag.ULT, atk=P("ult", 0), toughness=30)]),
        "fua": Ability("fua", [Hit("crit", Tag.FUA, atk=0.60, toughness=10, when=Eidolon(2), label="E2 Follow-up ATK")],
                       ashblazing=[AshHit("single", 0.40), AshHit("single", 0.60)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
    },
    effects=[
        Effect("spd%", 0.10, when=Eidolon(1) & On("selfSpdBuff"), as_teammate="main_only", source="E1"),
        Effect("dmg", P("talent", 1), tags=Tag.BASIC | Tag.ADDITIONAL, when=On("talentDmgBuff"),
               as_teammate="main_only", source="Talent"),
        Effect("cd", 0.50, tags=Tag.BASIC, when=Eidolon(6) & On("e6CdBuff") & ENH, as_teammate="main_only",
               source="E6"),
        # as a teammate: her Shifu is the main character
        Effect("spd%", P("skill", 0), target="ally", when=MASTER, as_teammate="teammate_only", source="Skill"),
        Effect("cd", T(3, 0), target="ally", when=Trace(3) & MASTER & On("masterCdBeBuffs"),
               as_teammate="teammate_only", source="Trace A6"),
        Effect("be", T(3, 1), target="ally", when=Trace(3) & MASTER & On("masterCdBeBuffs"),
               as_teammate="teammate_only", source="Trace A6"),
    ],
    toggles=[
        Toggle("enhancedBasic", default=1, text="Enhanced Basic ATK"),
        Toggle("basicAttackHits", "slider", default=6, min=3, max=6, text="Enhanced Basic ATK hits"),
        Toggle("talentDmgBuff", default=1, text="Talent DMG buff"),
        Toggle("selfSpdBuff", default=1, text="E1: SPD"),
        Toggle("masterAdditionalDmgBuff", default=1, text="DMG-path Shifu: Additional DMG"),
        Toggle("masterToughnessRedBuff", default=1, text="Support-path Shifu: double Toughness reduction"),
        Toggle("e6CdBuff", default=1, text="E6: enhanced Basic ATK CRIT DMG"),
        Toggle("masterBuff", default=1, text="Shifu buffs (as a teammate)"),
        Toggle("masterCdBeBuffs", default=1, text="A6: Shifu CRIT DMG and Break Effect (as a teammate)"),
    ],
    rotation=["ult", "break", "basic", "fua", "basic", "fua", "basic", "fua"],
)
