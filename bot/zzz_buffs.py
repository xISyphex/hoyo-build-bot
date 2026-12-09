"""ZZZ combat buffs: what an agent's stats become in combat, on top of the character screen ("initial") stats.

The build card's AGENT STATUS panel shows "initial > buffed" (Syphex). Initial is what the agent screen shows: base
stats, discs, the W-Engine's main and sub stat and the core skill's stat bonuses. Buffed adds the combat effects:

- the 4-piece effect of the disc set worn (2-piece effects are plain stats, already in the initial stats),
- the W-Engine passive at its refinement,
- the agent's Core Passive and Additional Ability at the core skill level, and their unlocked Mindscapes.

They are read from the effect texts in Hakushin's copy of the game data (static.nanoka.cc), the way the Star Rail
optimizer reads light cone passives (bot/cone_effects.py): every condition met, at full stacks. A sentence that is
about one skill's DMG, an enemy, another agent, or a formula ("for every 1% ...") is left out rather than guessed;
FIXES corrects what the reader gets wrong. In combat a percent buff multiplies the initial stat (ZZZ's own rule:
combat ATK = initial ATK x (1 + ATK%) + flat ATK).

Keys: "ATK%", "ATK", "HP%", "HP", "DEF%", "DEF", "Impact%", "Impact", "CR", "CDMG", "AP", "AM", "AM%", "PEN%", "PEN",
"ER%", "ER", "Sheer F.", "Sheer DMG", "Lac. DMG", "Sharp DMG", "DMG" (all DMG), "<Element> DMG" (e.g. "Fire DMG"),
"RES PEN" (all-attribute RES Penetration) and "<Element> RES PEN" (e.g. "Fire RES PEN").
"""

from __future__ import annotations

import dataclasses
import functools
import math
import re
from collections import defaultdict
from typing import Callable

from .models import Stat

ELEMENTS = ("Physical", "Fire", "Ice", "Electric", "Ether", "Wind")
SPECIALTIES = ("Attack", "Stun", "Anomaly", "Support", "Defense", "Rupture", "Armorer")

# Short panel labels, as players write them (Syphex). Keyed by the stat names the parsers give (Enka's and HoYoLAB's).
LABELS = {
    "HP": "HP", "Max HP": "HP", "ATK": "ATK", "DEF": "DEF", "Impact": "Impact", "CRIT Rate": "CR", "CRIT DMG": "CDMG",
    "Anomaly Proficiency": "AP", "AP": "AP", "Anomaly Mastery": "AM", "AM": "AM", "PEN Ratio": "PEN%", "PEN": "PEN",
    "Energy Regen": "ER", "Energy Regen Rate": "ER", "Energy Generation Rate": "Energy Gen.", "Sheer Force": "Sheer F.",
    "Sheer DMG": "Sheer DMG", "Laceration DMG": "Lac. DMG", "Sharp DMG": "Sharp DMG", "Automatic Sharpness Accumulation": "Auto Sharp.",
    "Automatic Adrenaline Accumulation": "Auto Adren.", "Max Sharpness": "Max Sharp.", "Max Adrenaline": "Max Adren.",
    "Sharpness Generation Rate": "Sharp. Gen.", "Adrenaline Generation Rate": "Adren. Gen.",
    "Physical DMG": "Phys. DMG", "Electric DMG": "Elec. DMG",
    "All-Attribute RES PEN": "All RES PEN", "Physical RES PEN": "Phys. RES PEN", "Electric RES PEN": "Elec. RES PEN",
}


def label(name: str) -> str:
    """The shortest common name of a panel stat: "Fire DMG Bonus" -> "Fire DMG", "CRIT Rate" -> "CR"."""
    name = re.sub(r"\s+", " ", name.replace(" ", " ")).strip()
    name = re.sub(r" (?:Bonus|Boost)$", "", name)
    if name in LABELS:
        return LABELS[name]
    if re.fullmatch(r"(?:Automatic|Auto) Sharpness.*", name):
        return "Auto Sharp."
    if re.fullmatch(r"(?:Automatic|Auto) Adrenaline.*", name):
        return "Auto Adren."
    return name


# --- Reading the effect texts --------------------------------------------------------------------------------------

STAT = re.compile(
    r"(?:(?P<pen_el>Physical|Fire|Ice|Electric|Ether|Wind|All-Attribute) (?:DMG )?RES (?:PEN|Penetration)\b|\bRES (?:PEN|Penetration)\b"
    r"|(?P<sheer_el>Physical|Fire|Ice|Electric|Ether|Wind) Sheer DMG|Sheer DMG|Sheer Force|Laceration DMG"
    r"|(?P<sharp_el>Physical|Fire|Ice|Electric|Ether|Wind) Sharp DMG|Sharp DMG"
    r"|(?P<el>Physical|Fire|Ice|Electric|Ether|Wind) DMG(?! RES| taken| Multiplier| received)"
    r"|CRIT Rate|CRIT DMG|Anomaly Proficiency|Anomaly Mastery|PEN Ratio|\bPEN\b|Energy Regen\b(?! Rate)"
    r"|\bImpact\b|(?:Max )?\bHP\b(?! [Rr]ecovery| [Rr]estor)|\bATK\b|\bDEF\b|\bDMG\b(?! RES| taken| Multiplier| received| ratio))"
)
# "by 20%", "+8%", "by an additional 10%", "by 300/900" (the most), "by 0.6/s"
VALUE = re.compile(r"(?:\bby|\+) ?(?:an? (?:additional|extra|further) )?(\d[\d,]*(?:\.\d+)?)((?:/\d[\d,]*(?:\.\d+)?)*)(%|/s)?")
GAIN = re.compile(r"\bgains? (?:an? )?(?:additional |extra )?(\d+(?:\.\d+)?)% (?:increased |additional |more )?"
                  r"(ATK|Max HP|HP|DEF|CRIT Rate|CRIT DMG|DMG|Impact)\b")
GAIN_MORE = re.compile(r"^ and (\d+(?:\.\d+)?)% (?:increased |additional |more )?(ATK|Max HP|HP|DEF|CRIT Rate|CRIT DMG|DMG|Impact)\b")
DEAL = re.compile(r"\bdeals? (?:an? )?(?:additional )?(\d+(?:\.\d+)?)% (?:increased|more|additional) DMG\b(?! to| against)")
# RES Penetration as the effect texts write it: "their DMG ignores 15% of the target's Fire DMG RES", "ignore 18% of
# enemy All-Attribute DMG RES", "15% of the target's All-Attribute DMG RES is ignored". Reducing the enemy's RES is a
# debuff on the enemy, not the agent's stat, and is left out.
RES_EL = r"(Physical|Fire|Ice|Electric|Ether|Wind|All-Attribute) DMG RES\b"
OWNER = r"(?:(?:the |a |an )?(?:[\w&' -]+?'s?|enem(?:y|ies)'?s?|targets?'?) )?"
IGNORE = re.compile(rf"\bignor(?:e|es|ing)\s+(?:an? (?:additional|extra|further) )?(\d+(?:\.\d+)?)% (?:of )?{OWNER}{RES_EL}")
IGNORED = re.compile(rf"(\d+(?:\.\d+)?)% of {OWNER}{RES_EL} (?:is|are) ignored")
VERB = re.compile(r"\b(?:increases?|increased|increasing|raises?|boosts?|grants?|gains?|and)\b|[,;]")
REDUCE = re.compile(r"\b(?:reduc|decreas|lower)\w*", re.I)
# What makes a mention not the agent's own stat: one skill's or one effect's DMG, an enemy, another agent
SKILL = (r"Basic Attack|Dash Attack|Dodge Counter|Special Attack|Chain Attack|Ultimate|Assist|Follow-Up|Aftershock"
         r"|Anomaly(?! Proficiency| Mastery)|Disorder|Abloom|Vortex|Windswept|Burn|Shock|Freeze|Shatter|Corruption"
         r"|Assault|\bSharp\b|Daze|Buildup|Multiplier|Totalize|Refringe|skill|attack's|\bmove\b|Combustion|Harmony"
         r"|Tremolo|Gash|Lightning|Contamination|Miasma|Break\b|Stun DMG|Piledriver|Drill|Shotshells|Charge")
NOT_OWN = re.compile(rf"{SKILL}|counter\b|\bother\b|another|Vanguard|\btarget|\benem|\b(?:that|this|its)\s*$", re.I)
TAIL_BAD = re.compile(rf"{SKILL}|\bagainst\b|\bto (?:the|that|a|an|enem)|\bother\b|\bfrom\b|afflicted|\bRES\b|taken|received"
                      r"|\bfor the\b|provided|\bbonus\b|\bwhen\b|\btriggers?\b"
                      r"|\bof (?!all squad|the whole squad|all Agents|all characters)", re.I)
# A sentence that is a formula, a threshold on another stat or a one-off hit: not a plain buff
FORMULA = re.compile(r"\b[Ff]or every\b|\bevery (?:\d|point|additional)|\b[Ee]ach (?:\d|point|additional|remaining)"
                     r"|[Ff]or each (?:point|\d|remaining|additional)|based on|guaranteed|\binitial\b"
                     r"|\d% of (?:her|his|their|its|[A-Z][\w&' -]*'s) (?:initial |base )?(?:ATK|HP|Max HP|DEF|Impact|CRIT|Anomaly|Energy|Sheer|PEN)"
                     r"|up to a max(?:imum)? (?:increase )?of \d|\bup to \d[\d.]*%")
STACKS = re.compile(r"(?:stacking|stacks?|stack) up to (\d+)(?: times| stacks)?|up to (?:a maximum of )?(\d+) stacks"
                    r"|maximum of (\d+) stacks|(\d+) stacks max", re.I)
PER_STACK = re.compile(r"\b(?:[Ee]ach|per|[Ff]or each|1|one) stack\b")
SPECIALTY_REQ = re.compile(rf"\bis an? ({'|'.join(SPECIALTIES)}) (?:character|Agent)")
ELEMENT_REQ = re.compile(rf"(?:\bis an? |\b[Ww]hen an? |\b[Ii]f an? )({'|'.join(ELEMENTS)}) (?:attribute )?(?:character|Agent|equipper)")
AGENT_REQ = re.compile(r"\bequipper is ([A-Z][\w&' -]+?)[,.]")


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "").replace(" ", " ")
    return re.sub(r"[ \t]+", " ", text)


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!])\s+|\n+", _clean(text)) if s.strip()]


def _key(match: re.Match, unit: str | None) -> tuple[str, str | None] | None:
    """The buff key for a stat mention and the element it is limited to."""
    text = match.group(0)
    pct = unit == "%"
    if match.group("pen_el"):  # "Fire RES PEN increases by 10%"
        return ("RES PEN" if match.group("pen_el") == "All-Attribute" else f"{match.group('pen_el')} RES PEN"), None
    if text.startswith("RES"):
        return "RES PEN", None
    if match.group("sheer_el"):
        return "Sheer DMG", match.group("sheer_el")
    if match.group("sharp_el"):  # "Fire Sharp DMG": Armorers' Sharp DMG, for a Fire agent only
        return "Sharp DMG", match.group("sharp_el")
    if match.group("el"):
        return f"{match.group('el')} DMG", None
    simple = {"Sheer DMG": "Sheer DMG", "Laceration DMG": "Lac. DMG", "Sharp DMG": "Sharp DMG", "CRIT Rate": "CR", "CRIT DMG": "CDMG",
              "PEN Ratio": "PEN%", "DMG": "DMG"}
    if text in simple:
        return simple[text], None
    if text == "Sheer Force":
        return "Sheer F.", None
    if text == "Anomaly Proficiency":
        return "AP", None
    if text == "PEN":
        return ("PEN%" if pct else "PEN"), None
    stat = {"Max HP": "HP", "Anomaly Mastery": "AM", "Energy Regen": "ER"}.get(text, text)
    return (f"{stat}%" if pct else stat), None


def _number(text: str) -> float:
    return float(text.replace(",", ""))


@dataclasses.dataclass(frozen=True)
class Buff:
    key: str
    value: float
    specialty: str | None = None  # only for agents of this specialty
    element: str | None = None  # only for agents of this element
    agent: str | None = None  # only for this agent (by name)


def _stack_count(sentences: list[str], i: int) -> int:
    """How many stacks the values in sentence i count for: its own limit, or a neighbour's when it says "each stack"."""
    own = STACKS.search(sentences[i])
    if own:
        return int(next(g for g in own.groups() if g))
    if PER_STACK.search(sentences[i]):
        for j in (i + 1, i - 1):
            if 0 <= j < len(sentences):
                near = STACKS.search(sentences[j])
                if near:
                    return int(next(g for g in near.groups() if g))
        limits = {int(next(g for g in m.groups() if g)) for s in sentences for m in STACKS.finditer(s)}
        if len(limits) == 1:  # the one stack limit the text names, further away
            return limits.pop()
        return 0  # per stack, but how many stacks isn't said: left out
    return 1


def _own(sentence: str, at: int, prefix: str, tail: str) -> bool:
    """Whether the stat mentioned at `at` (with these words before and after it) is the agent's own."""
    if NOT_OWN.search(prefix):
        return False
    bare = prefix.strip() in ("", "the", "also", "and also")
    # "the CRIT DMG dealt is increased" / "the DMG dealt by High-Explosive Warhead": one hit's, unless it's everyone's
    if prefix.strip() == "the" and not re.search(r"squad|\ball\b|Agents|equipper", tail):
        return False
    # a clause that carries on another's subject: "X Buildup from Assist Follow-Up increases by 15%, and DMG dealt
    # increases by 20%" is still about the Assist Follow-Up
    head = sentence[:at]
    clauses = re.split(r"[,;]", head)
    if bare and len(clauses) > 1 and re.match(r"\s*(?:and|while)\b", clauses[-1]):
        previous = clauses[-2]
        subject = previous[:VALUE.search(previous).start()] if VALUE.search(previous) else previous
        if NOT_OWN.search(subject):
            return False
    return True


def _res_pen(sentence: str) -> list[tuple[str, float, str | None]]:
    """RES Penetration in one sentence: "ignores 15% of the target's Fire DMG RES" when it is the agent's (or the
    squad's) DMG that ignores it, not one skill's: "the equipper's Chain Attack and Ultimate ignore ..." is left out."""
    out = []
    for pattern in (IGNORE, IGNORED):
        for match in pattern.finditer(sentence):
            clauses = re.split(r"[,;]", sentence[:match.start()])
            # the clause's subject: "their DMG", "Harumasa will", "all squad members' DMG", "... causes X's DMG to"
            subject = re.split(r"\b(?:allows?|causes?|causing|enables?)\b", clauses[-1])[-1]
            subject = re.sub(r"^\s*(?:and|while|then)\b", "", subject).strip()
            previous = clauses[-2] if len(clauses) > 1 else ""
            if re.search(r"\b(?:to )?deals? (?:additional )?DMG\b", previous):
                continue  # "When Dreamer's Nursery Rhyme deals additional DMG, ignore ...": that hit's DMG
            if pattern is IGNORED:  # "..., and 15% of the target's RES is ignored": the clause before says whose
                subject = previous
            subject = re.sub(r"\b(?:dealt )?by (?:skills|attacks)\b", "", subject)
            if (re.search(rf"{SKILL}|\bother\b|another|Vanguard|\bdeals?\b", subject, re.I) or re.fullmatch(r"(?:it|this|that)\b.*", subject)
                    or re.search(r"\b(?!(?:All|The|Their|Her|His)\b)[A-Z]\w* DMG\b", subject)):  # "Corrode Bone DMG", "Burn DMG"
                continue
            element = match.group(2)
            out.append(("RES PEN" if element == "All-Attribute" else f"{element} RES PEN", _number(match.group(1)), None))
    return out


@functools.lru_cache(maxsize=4096)
def parse(text: str) -> tuple[Buff, ...]:
    """The stat buffs in one effect text, every condition met and at full stacks."""
    out: list[Buff] = []
    sentences = _sentences(text)
    for i, sentence in enumerate(sentences):
        if FORMULA.search(sentence):
            continue
        times = _stack_count(sentences, i)
        spec = SPECIALTY_REQ.search(sentence)
        elem = ELEMENT_REQ.search(sentence)
        agent = AGENT_REQ.search(sentence)
        req = dict(specialty=spec.group(1) if spec else None, element=elem.group(1) if elem else None,
                   agent=agent.group(1).strip() if agent and not re.match(r"(?:a|an|the|not|within|in)\b", agent.group(1)) else None)
        found: list[tuple[str, float, str | None]] = []
        start, previous_ok = 0, True
        for value in VALUE.finditer(sentence):
            segment = sentence[start:value.start()]
            seg_start = start
            start = value.end()
            mentions = list(STAT.finditer(segment))
            # "..., increasing the Vanguard's ATK by 1,000 and CRIT DMG by 30%": the second carries on the first's subject
            carried = bool(re.match(r"\s*,?\s*and\b", segment)) and seg_start > 0
            if not mentions or (carried and not previous_ok and not re.search(r"'s?\s|\b(?:her|his|their)\b", segment)):
                previous_ok = False
                continue
            last = mentions[-1]
            tail = segment[last.end():]
            if TAIL_BAD.search(tail) or REDUCE.search(re.split(r"[,;]", segment)[-1]):
                previous_ok = False
                continue
            picked = [last]
            # "Fire DMG and Electric DMG increase by", "Anomaly Mastery and Anomaly Proficiency by"
            if len(mentions) > 1 and re.fullmatch(r" and (?:\w+'s )?", segment[mentions[-2].end():last.start()]):
                picked.insert(0, mentions[-2])
            numbers = [value.group(1)] + [n for n in value.group(2).split("/") if n]
            amount = _number(numbers[-1])
            unit = value.group(3)
            for mention in picked:
                verbs = list(VERB.finditer(segment, 0, mention.start()))
                prefix = segment[verbs[-1].end() if verbs else 0:mention.start()]
                previous_ok = _own(sentence, seg_start + mention.start(), prefix, tail)
                if not previous_ok:
                    continue
                key = _key(mention, unit)
                if key:
                    found.append((key[0], amount, key[1]))
        found += _res_pen(sentence)
        for pattern in (GAIN, DEAL):
            for match in pattern.finditer(sentence):
                head = sentence[:match.start()]
                prefix = re.split(r"[,;]", head)[-1]
                if not _own(sentence, match.start(), prefix, ""):
                    continue
                stat = match.group(2) if pattern is GAIN else "DMG"
                found.append((_key(STAT.search(stat), "%")[0], _number(match.group(1)), None))
                rest = sentence[match.end():]
                while pattern is GAIN and (more := GAIN_MORE.match(rest)):
                    found.append((_key(STAT.search(more.group(2)), "%")[0], _number(more.group(1)), None))
                    rest = rest[more.end():]
        for key, amount, element in found:
            if times:
                out.append(Buff(key, round(amount * times, 4), req["specialty"], element or req["element"], req["agent"]))
    return tuple(out)


# --- Hand fixes ----------------------------------------------------------------------------------------------------

Context = dict  # the build's buff context (zenless.buff_context) plus "initial" ({key: number}) and "text"
# Buffs the reader gets wrong, by source ("set:<suit id>", "weapon:<id>", "agent:<id>"): called with what it read (a
# dict of key -> value for this source) and the context (with "text": the source's effect text); returns the corrected
# dict.
FIXES: dict[str, Callable[[dict, Context], dict]] = {
    # Woodpecker Electro: one 9% ATK stack per skill type (Basic Attack, Dodge Counter, EX Special Attack)
    "set:31000": lambda b, c: {**b, "ATK%": b.get("ATK%", 0) * 3},
    # Chaotic Metal: 20% CRIT DMG, plus 5.5% per Corruption stack (6 stacks)
    "set:32300": lambda b, c: {**b, "CDMG": b.get("CDMG", 0) + 5.5 * 6},
    # Branch & Blade Song: the CRIT DMG needs 115 Anomaly Mastery
    "set:32700": lambda b, c: {**b, "CDMG": b.get("CDMG", 0) if c["initial"].get("AM", 0) >= 115 else 0},
    # Thorned Rose: CRIT Rate +8% from 1,000 initial DEF, +16% from 1,800
    "set:34200": lambda b, c: {**b, "CR": 16 if c["initial"].get("DEF", 0) >= 1800 else 8 if c["initial"].get("DEF", 0) >= 1000 else 0},
    # Marcato Desire: "this effect is increased by an additional 6%" doubles the ATK buff
    "weapon:13015": lambda b, c: {**b, "ATK%": b.get("ATK%", 0) * 2},
    # Rainforest Gourmet: ATK per 10 Energy consumed, 10 stacks
    "weapon:13003": lambda b, c: {**b, "ATK%": _first(c["text"], r"ATK by ([\d.]+)%") * 10},
    # Steam Oven: Impact per 10 Energy accumulated, 8 stacks
    "weapon:13005": lambda b, c: {**b, "Impact%": _first(c["text"], r"Impact is increased by ([\d.]+)%") * 8},
    # Banyue M2: "the CRIT DMG bonus from the Core Passive is increased by an additional 15%, and the Fire DMG bonus..."
    "agent:1471": lambda b, c: {**b, "CDMG": b.get("CDMG", 0) + _first(c["text"], r"CRIT DMG bonus from the Core Passive is increased by an additional ([\d.]+)%"),
                                "Fire DMG": b.get("Fire DMG", 0) + _first(c["text"], r"Fire DMG bonus is increased by an additional ([\d.]+)%")},
    # Zhu Yuan: the DMG her core passive raises is her Enhanced Shotshells' only
    "agent:1241": lambda b, c: {k: v for k, v in b.items() if k != "DMG"},
}


def _first(text: str, pattern: str) -> float:
    match = re.search(pattern, _clean(text))
    return float(match.group(1)) if match else 0.0


# --- Applying them to a build --------------------------------------------------------------------------------------

def sources(texts: dict, ctx: dict) -> list[tuple[str, str]]:
    """(source, effect text) for everything the build has: its disc set's 4-piece effect, its W-Engine's passive at
    its refinement, its agent's core passive at its core level and its unlocked Mindscapes."""
    out = []
    for suit, count in (ctx.get("sets") or {}).items():
        entry = (texts.get("sets") or {}).get(str(suit))
        if entry and count >= 4 and entry.get("4"):
            out.append((f"set:{suit}", entry["4"]))
    weapon = (texts.get("weapons") or {}).get(str(ctx.get("weapon")))
    if weapon:
        levels = sorted(weapon, key=int)
        refine = str(min(max(int(ctx.get("refinement") or 1), 1), int(levels[-1]))) if levels else None
        if refine in weapon:
            out.append((f"weapon:{ctx['weapon']}", weapon[refine]))
    agent = (texts.get("agents") or {}).get(str(ctx.get("agent")))
    if agent:
        passive = agent.get("passive") or {}
        level = str(int(ctx.get("core") or 0) + 1)  # core skill 0 (none) .. 6 (F) is passive level 1 .. 7
        for desc in passive.get(level, []):
            out.append((f"agent:{ctx['agent']}", desc))
        for m, desc in sorted((agent.get("mindscapes") or {}).items(), key=lambda kv: int(kv[0])):
            if int(m) <= int(ctx.get("mindscape") or 0):
                out.append((f"agent:{ctx['agent']}", desc))
    return out


def totals(texts: dict, ctx: dict, initial: dict[str, float]) -> dict[str, float]:
    """Every buff the build has, summed per key, for its specialty and element."""
    by_source: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    text_of: dict[str, str] = defaultdict(str)
    for source, text in sources(texts, ctx):
        text_of[source] += "\n" + text
        for buff in parse(text):
            if buff.specialty and buff.specialty != ctx.get("specialty"):
                continue
            if buff.agent and buff.agent != ctx.get("name"):
                continue
            if buff.element and buff.element != ctx.get("element"):
                continue
            if buff.key.endswith(" DMG") and buff.key.split(" ")[0] in ELEMENTS and buff.key != f"{ctx.get('element')} DMG":
                continue  # another element's DMG
            if buff.key.endswith(" RES PEN") and buff.key != f"{ctx.get('element')} RES PEN":
                continue  # another element's RES PEN
            by_source[source][buff.key] += buff.value
    out: dict[str, float] = defaultdict(float)
    for source in text_of:
        found = dict(by_source.get(source, {}))
        if source in FIXES:
            found = FIXES[source](found, {**ctx, "initial": initial, "text": text_of[source]})
        for key, value in found.items():
            out[key] += value
    return dict(out)


def _value(text: str) -> float | None:
    try:
        return float(re.sub(r"[^\d.\-]", "", text))
    except ValueError:
        return None


def _format(value: float, like: str) -> str:
    """value written the way the initial value was: "62.4%", "1.20", "2,345" (or "2345")."""
    if like.endswith("%"):
        return f"{value:.1f}%"
    if "." in like:
        decimals = len(like.split(".")[1].rstrip("/s"))
        return f"{value:.{decimals}f}"
    number = math.floor(value + 1e-9)
    return str(number) if like.isdigit() and len(like) >= 4 else f"{number:,}"  # HoYoLAB writes "8789"


PCT_OF_INITIAL = {"HP": "HP%", "ATK": "ATK%", "DEF": "DEF%", "Impact": "Impact%", "AM": "AM%", "ER": "ER%"}
ADDED = {"CR": "CR", "CDMG": "CDMG", "PEN%": "PEN%", "AP": "AP", "PEN": "PEN", "Sheer DMG": "Sheer DMG",
         "Lac. DMG": "Lac. DMG", "Sharp DMG": "Sharp DMG", "All RES PEN": "RES PEN"}


def apply(build, texts: dict):
    """The build with each panel stat's buffed value (Stat.buffed) filled in where combat buffs change it."""
    ctx = build.calc or {}
    if build.game != "zzz" or "agent" not in ctx or not texts:
        return build
    stats = [dataclasses.replace(s) for s in build.stats]
    initial: dict[str, float] = {}
    for s in stats:
        value = _value(s.value)
        if value is not None:
            initial[label(s.name)] = value
    buffs = totals(texts, ctx, initial)
    element_dmg = f"{ctx.get('element')} DMG"
    elem_label = label(element_dmg)
    # rows the panel adds when a buff gives them something: the agent's element DMG, Sheer DMG, Laceration DMG,
    # Sharp DMG
    extra = [(element_dmg, buffs.get(element_dmg, 0) + buffs.get("DMG", 0))]
    if ctx.get("specialty") == "Rupture":
        extra.append(("Sheer DMG", buffs.get("Sheer DMG", 0)))
    if ctx.get("specialty") == "Armorer":
        extra.append(("Laceration DMG", buffs.get("Lac. DMG", 0)))
        extra.append(("Sharp DMG Bonus", buffs.get("Sharp DMG", 0)))
    for name, amount in extra:
        if amount and label(name) not in initial:
            stats.append(Stat(name, "0.0%"))
            initial[label(name)] = 0.0
    buffed: dict[str, float] = {}
    for key, value in initial.items():
        if key in PCT_OF_INITIAL:
            buffed[key] = value * (1 + buffs.get(PCT_OF_INITIAL[key], 0) / 100) + buffs.get(key, 0)
        elif key in ADDED:
            buffed[key] = value + buffs.get(ADDED[key], 0)
        elif key == elem_label:
            buffed[key] = value + buffs.get(element_dmg, 0) + buffs.get("DMG", 0)
        elif key == label(f"{ctx.get('element')} RES PEN"):
            buffed[key] = value + buffs.get(f"{ctx.get('element')} RES PEN", 0)
    if "Sheer F." in initial:  # Rupture: Sheer Force is 30% of ATK and 10% of Max HP
        buffed["Sheer F."] = (initial["Sheer F."] + 0.3 * (buffed.get("ATK", 0) - initial.get("ATK", 0))
                              + 0.1 * (buffed.get("HP", 0) - initial.get("HP", 0)) + buffs.get("Sheer F.", 0))
    for s in stats:
        key = label(s.name)
        if key in buffed:
            text = _format(buffed[key], s.value)
            s.buffed = text if text != _format(initial[key], s.value) else None
    return dataclasses.replace(build, stats=stats)
