# Ported from fribbels/hsr-optimizer (MIT, Copyright (c) 2024 Fribbels; see THIRD_PARTY_NOTICES.md)
# src/lib/conditionals/character/8000/TrailblazerHarmony.ts, branch main as of 2026-11-28. Numbers re-pointed to game data params.
"""Trailblazer (Harmony), 8005 and 8006. Fribbels has no damage combo and scores them by Break Effect, so as the main
character they are scored by Break Effect. As a teammate, Backup Dancer gives Break Effect and Super Break (100%,
+ A2's bonus by enemy count: 60% / 50% / 40% / 30% / 20% for 1 / 2 / 3 / 4 / 5+ enemies) and E4 gives 15% of the
Trailblazer's Break Effect (teammateBeValue)."""

from dataclasses import replace

from ...model import (Ability, CharacterDef, Effect, Eidolon, EnemiesAtLeast, Hit, IfV, On, P, T, Tag, Tog, Toggle,
                      Trace)

DANCER = On("backupDancer")
HITS = Tog("skillHitsOnTarget")
A2 = IfV(EnemiesAtLeast(5), T(1, 0), IfV(EnemiesAtLeast(4), T(1, 1), IfV(EnemiesAtLeast(3), T(1, 2),
                                                                        IfV(EnemiesAtLeast(2), T(1, 3), T(1, 4)))))

_BASE = CharacterDef(
    id="8005",
    name="Trailblazer (Harmony)",
    source="src/lib/conditionals/character/8000/TrailblazerHarmony.ts",
    abilities={
        "basic": Ability("basic", [Hit("crit", Tag.BASIC, atk=P("basic", 0), toughness=10)]),
        # Skill: the first hit and skillHitsOnTarget bounces on the target (4, E6: 6); Fribbels' Toughness
        "skill": Ability("skill", [Hit("crit", Tag.SKILL, atk=P("skill", 0) * (1 + HITS), toughness=10 * HITS)]),
        "break": Ability("break", [Hit("break", Tag.BREAK)]),
        "buff": Ability("buff", [Hit("buff", Tag.NONE, src="be", ratio=1.0, label="Break Effect")], turn=False),
    },
    effects=[
        Effect("err", 0.25, when=Eidolon(2) & On("e2EnergyRegenBuff"), as_teammate="main_only", source="E2"),
        Effect("be", P("ult", 2), target="team", when=DANCER, source="Ultimate"),
        Effect("super_break", P("ult", 1) + IfV(Trace(1), A2), target="team", when=DANCER & On("superBreakDmg"),
               source="Ultimate"),
        Effect("be", 0.15 * Tog("teammateBeValue"), target="team", when=Eidolon(4), as_teammate="teammate_only",
               unconvertible=True, source="E4"),
    ],
    toggles=[
        Toggle("skillHitsOnTarget", "slider", default=4, max=6, text="Skill bounces on the target (E6: 6)"),
        Toggle("backupDancer", default=1, text="Backup Dancer"),
        Toggle("superBreakDmg", default=1, text="Super Break (enemy Weakness Broken)"),
        Toggle("e2EnergyRegenBuff", default=0, text="E2: Energy Regeneration Rate"),
        Toggle("teammateBeValue", "slider", default=2.0, max=4.0, text="Trailblazer's Break Effect (as a teammate)"),
    ],
    rotation=["buff"],
    broken_when=On("superBreakDmg"),
    notes=["As the main character they are scored by Break Effect (Fribbels' support score).",
           "E4 is gated on the eidolon here; Fribbels applies it at every eidolon.",
           "As a teammate their Super Break counts only when the enemy is Weakness Broken in the request (or by the "
           "main character's own switch)."],
)

DEFINITIONS = [_BASE, replace(_BASE, id="8006")]
