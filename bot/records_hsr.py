"""Star Rail's battle records as the same navigation hologram as its build card: the bridge's star map behind cyan
holo screens with cut corners, each mode a screen with its totals on small readouts, each node a screen with its
boss wave's enemies whole on top (name, level, HP), every wave's enemies in small rows under them, the team's
characters on projected tiles under those and the node's own result at the foot, and the stars in gold."""

from __future__ import annotations

import functools
import io
import math
import random
import re
import unicodedata

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from . import card as base
from . import card_hsr as h
from . import record_icons as icons
from . import records_card as rc
from .card_zzz import _nine_slice
from .hsr_enemies import ELATION_ICON, voracity_extra
from .records import Enemy, Member, Record, Team, Wave, copies_label
from .records_zzz import _foil_text

W = rc.W  # as wide as the other games' records
SS = h.SS
HOLO, TEXT, DIM, FAINT, GOLD, DEEP = h.HOLO, h.TEXT, h.DIM, h.FAINT, h.GOLD, h.DEEP
PAD = 24
GAP = 14
INNER = 18  # a mode screen's padding round its teams
HEAD_H = 96  # the header screen at the top
HEAD = 100  # a mode screen's header: title, season line and the readouts
TILE_W, TILE_H = 100, 118  # a character's projected tile
LEVEL_H = 24  # the strip under its portrait that holds the level
TILE_GAP = 10
LABEL_H = 40  # a team's name over its tiles
CHIPS_H = 40  # its results under them
FOE_H = 286  # the enemies' row over the team: each one's whole figure, its name, level and HP over its foot
ART_FADE = 0.8  # the figure at most this opaque, like the boss art behind the teams used to be
CHANGE_H = 20  # and a line more under the HP for its change since the enemy last came, when one has one
VOR_H = 20  # and one for its Voracity HP, when one is corroded
UP, DOWN = (92, 222, 140), (255, 104, 104)  # more HP than last time, less
ROSE, ROSE_DIM = (255, 128, 150), (205, 108, 128)
STRIKE = (232, 84, 96)  # the line through Elation's mark: any DMG but Elation  # Voracity Corrosion, rose as on hsr.nanoka.cc
FOE_MAX_W = 300  # an enemy's screen at most this wide (one enemy doesn't fill a node)
SIDE_H = 220  # a stage's own numbers beside its screen, centred on it
FOE_GAP = 8
STAGE_H = 46  # the line over a stage of its own (the King)
SIDE_W = 150  # a stage's own numbers, as readouts beside its screen
WAVE_PAD = 10  # the wave rows' screen: its padding
WAVE_HEAD = 24  # a wave's "WAVE 1" line
WAVE_LINE = 44  # an enemy's row in it: portrait, name, HP, then its rank and Voracity
WAVE_GAP = 6  # between two waves
WAVE_MORE = 18  # a third line for a corroded enemy with an HP change (the change goes under its Voracity)
WAVES_MIN = 300  # the wave screen at least this tall, so the boss behind the rows still shows
BOSS_FADE = 0.42  # the boss behind the rows at most this opaque, fainter where the rows are
PORT = 36  # the portrait's size
RANK_COLOR = {"boss": GOLD, "elite": (196, 160, 255)}  # the portrait's rim and the tag: bosses gold, elites purple
MODE_LIGHT = {"moc": (255, 112, 146), "pf": (120, 182, 255), "apoc": (255, 196, 92), "aa": (110, 230, 210)}
COPY_COLOR = {5: GOLD, 4: (196, 160, 255)}  # an eidolon / superimposition by rarity: 5★ gold, 4★ purple
RARITY_GLOW = {5: ((150, 112, 44), (34, 26, 10)), 4: ((112, 76, 170), (24, 16, 44))}  # 5★ gold, 4★ purple
TEAM_FILL = (4, 38, 52, 205)
FLOORS_H = 76  # Memory of Chaos: the strip of every floor's cycles under the teams
MAX_SCORE = {"pf": (40000, 120000), "apoc": (3850, 11550)}  # foil from: a node's score, then the floor's (Syphex's picks)


def _perfect(mode: str, kind: str, value: str, total: bool = False) -> bool:
    """A perfect result, drawn in ZZZ's platinum foil: the mode's top score, or a clear in 0 cycles."""
    try:
        number = int(value.replace(",", "").split("/")[0])
    except ValueError:
        return False
    if kind == "cycles":
        return number == 0
    if kind == "score" and mode in MAX_SCORE:
        return number >= MAX_SCORE[mode][1 if total else 0]
    return False
MODE_FILL = (2, 24, 34, 190)


def _team_h(chips: bool, foes: int = 0, waves: int = 0) -> int:
    """foes: the enemies' row's height (0 when there's none, see _foes_h); waves: the wave rows' (see _waves_h)."""
    return LABEL_H + 6 + (foes + 12 if foes else 0) + (waves + 12 if waves else 0) + TILE_H + 14 + (CHIPS_H if chips else 0)


@functools.lru_cache(maxsize=64)
def _box_slice(fill, edge: int, cut: int) -> Image.Image:
    """A small holo screen (cut corners, rim, corner brackets) to be stretched to any size."""
    c = cut + 26
    n = 2 * c + 1
    k = SS
    layer = Image.new("RGBA", (n * k, n * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    shape = h._cut((0, 0, n * k - 1, n * k - 1), cut * k)
    d.polygon(shape, fill=fill)
    d.line(shape + shape[:1], fill=HOLO + (edge,), width=k)
    b = min(22, c - 2) * k
    d.line(((0, b), (0, 0), (b, 0)), fill=HOLO + (255,), width=2 * k)
    d.line(((n * k - 1 - b, n * k - 1), (n * k - 1, n * k - 1), (n * k - 1, n * k - 1 - b)), fill=HOLO + (255,), width=2 * k)
    return layer.resize((n, n), Image.LANCZOS)


def _box(card: Image.Image, box, fill=h.PANEL, edge: int = 120, cut: int = h.CUT) -> None:
    """A holo screen like the build card's, drawn as a small one stretched along its straight edges (big screens
    drawn whole at supersampled size were slow)."""
    x0, y0, x1, y1 = (round(v) for v in box)
    c = cut + 26
    if min(x1 - x0, y1 - y0) <= 2 * c + 2:
        h._panel(card, (x0, y0, x1, y1), fill, edge)
        return
    card.alpha_composite(_nine_slice(_box_slice(fill, edge, cut), c, x1 - x0, y1 - y0), (x0, y0))


def _starmap(w: int, hh: int, seed: str) -> Image.Image:
    """The bridge's star map: dark teal glass lit from the top left, a dot grid, scattered stars, faint orbits."""
    small = Image.new("RGB", (w // 8, hh // 8))
    px = small.load()
    for y in range(small.height):
        for x in range(small.width):
            d = math.hypot((x * 8 - 260) / 900, (y * 8 - 80) / 700)
            px[x, y] = base._mix((14, 62, 84), DEEP, min(d, 1))
    card = small.resize((w, hh), Image.BICUBIC).convert("RGBA")
    layer = Image.new("RGBA", (w, hh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for gx in range(0, w, 22):
        for gy in range(0, hh, 22):
            d.point((gx, gy), fill=HOLO + (30,))
    rng = random.Random(seed)
    for _ in range(w * hh // 9000):
        x, y = rng.random() * w, rng.random() * hh
        r = rng.choice((0.6, 0.8, 1, 1.4))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(220, 252, 255, rng.randint(40, 170)))
    for r in (380, 640, 940):  # orbits around the top left
        d.ellipse((220 - r, 60 - r * 0.5, 220 + r, 60 + r * 0.5), outline=HOLO + (22,), width=1)
    card.alpha_composite(layer)
    return card


def _star_row(card: Image.Image, x: float, cy: float, got: int, of: int, size: int = 20) -> float:
    """Stars, the earned ones gold and the rest outlined. Returns the row's width."""
    step = size + 4
    layer = Image.new("RGBA", ((of * step) * SS, size * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(of):
        sx = (i * step + size / 2) * SS
        if i < got:
            base._star(d, sx, size / 2 * SS, size / 2 * SS, GOLD + (255,))
        else:
            base._star(d, sx, size / 2 * SS, size / 2 * SS, (40, 70, 84, 255))
    layer = layer.resize((of * step, size), Image.LANCZOS)
    card.alpha_composite(layer, (round(x), round(cy - size / 2)))
    return of * step - 4


def _stars(value: str) -> tuple[int, int] | None:
    try:
        got, of = value.replace(" ", "").split("/")
        return int(got), int(of)
    except ValueError:
        return None


def _readout_w(draw, label: str, value: str) -> int:
    key = label.lower()
    shown = value.split("/")[0].strip()
    w = draw.textlength(shown, font=h._raj("Bold", 28))
    if key in ("stars", "starward"):
        w += 30
    if "/" in value:
        w += draw.textlength("/" + value.split("/")[1].strip(), font=h._raj("SemiBold", 16)) + 2
    lw = sum(draw.textlength(ch, font=h._raj("Bold", 11)) + 2.4 for ch in label.upper())
    return round(max(w, lw) + 36)


def _readout(card: Image.Image, box, label: str, value: str, mode: str = "") -> None:
    """A small screen with a spaced label over the value, both centred: stars and Starward stars with their icons,
    in gold."""
    _box(card, box, h.PANEL, 120, 10)
    x0, y0, x1, y1 = box
    draw = ImageDraw.Draw(card)
    key = label.lower()
    mid = (x0 + x1) / 2
    lf = h._raj("Bold", 11)
    text = label.upper()
    lw = sum(draw.textlength(ch, font=lf) + 2.4 for ch in text) - 2.4
    h._spaced(draw, (mid - lw / 2, y0 + 16), text, lf, DIM, 2.4)
    cy = (y0 + 22 + y1) / 2
    shown, _, rest = value.partition("/")
    shown, rest = shown.strip(), ("/" + rest.strip()) if rest else ""
    big, small = h._raj("Bold", 28), h._raj("SemiBold", 16)
    icon = None
    if key in ("stars", "starward"):
        icon = icons.star("hsr", 24) if key == "stars" else icons.starward(24)
    total = (icon.width + 6 if icon else 0) + draw.textlength(shown, font=big) + (draw.textlength(rest, font=small) + 2 if rest else 0)
    x = mid - total / 2
    if icon:
        card.alpha_composite(icon, (round(x), round(cy - icon.height / 2)))
        x += icon.width + 6
    color = GOLD if key == "stars" else HOLO if key in ("score", "starward") else TEXT
    if _perfect(mode, key, value, total=True):
        _foil_text(card, (x, cy), shown, big, "lm")
    else:
        draw.text((x, cy), shown, font=big, fill=color, anchor="lm")
    if rest:
        draw.text((x + draw.textlength(shown, font=big) + 2, cy + 4), rest, font=small, fill=FAINT, anchor="lm")


def _tile(card: Image.Image, member: Member, icon: Image.Image | None, x: int, y: int) -> None:
    """A character projected on a tile with a cut corner: lit gold or purple by rarity, the level in a strip under it and the eidolon / superimposition on a plate at its top left."""
    w, hh = TILE_W, TILE_H
    top, bottom = RARITY_GLOW.get(member.rarity, ((40, 70, 84), (6, 20, 28)))
    grad = Image.linear_gradient("L").resize((w, hh))
    glass = Image.composite(Image.new("RGBA", (w, hh), bottom + (255,)), Image.new("RGBA", (w, hh), top + (255,)), grad)
    if icon is not None:
        glass.alpha_composite(rc._cover(icon, w, hh - LEVEL_H, top=True), (0, 0))
    glass.alpha_composite(Image.new("RGBA", (w, LEVEL_H), DEEP + (255,)), (0, hh - LEVEL_H))  # the level's own strip
    ImageDraw.Draw(glass).line(((0, hh - LEVEL_H), (w, hh - LEVEL_H)), fill=HOLO + (150,), width=1)
    mask = Image.new("L", (w * SS, hh * SS), 0)
    shape = h._cut((0, 0, w * SS - 1, hh * SS - 1), 12 * SS)
    ImageDraw.Draw(mask).polygon(shape, fill=255)
    mask = mask.resize((w, hh), Image.LANCZOS)
    glass.putalpha(mask)
    card.alpha_composite(glass, (x, y))
    rim = Image.new("RGBA", (w * SS, hh * SS), (0, 0, 0, 0))
    ImageDraw.Draw(rim).line(shape + shape[:1], fill=HOLO + (150,), width=SS)
    card.alpha_composite(rim.resize((w, hh), Image.LANCZOS), (x, y))
    draw = ImageDraw.Draw(card)
    if member.level:  # "LV 80" centred in the strip under the portrait
        small, big = h._raj("Bold", 11), h._raj("Bold", 16)
        lw = sum(draw.textlength(ch, font=small) + 1.4 for ch in "LV")
        tw = lw + 4 + draw.textlength(str(member.level), font=big)
        lx, ly = x + (w - tw) / 2, y + hh - LEVEL_H / 2
        h._spaced(draw, (lx, ly), "LV", small, DIM, 1.4)
        draw.text((lx + lw + 4, ly), str(member.level), font=big, fill=TEXT, anchor="lm")
    label = copies_label("hsr", member)
    if label:
        eid, _, sup = label.partition("S")
        f = h._raj("Bold", 14)
        sup = f"S{sup}" if sup else ""
        pw = draw.textlength(eid, font=f) + (draw.textlength(sup, font=f) + 4 if sup else 0) + 12
        plate = (x + 4, y + 4, x + 4 + pw, y + 24)
        layer = Image.new("RGBA", card.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).rectangle(plate, fill=(2, 16, 26, 215), outline=HOLO + (120,))
        base._layer_onto(card, layer)
        draw = ImageDraw.Draw(card)
        # each letter lit by its own rarity, however many copies: gold for 5-stars, purple for 4-stars
        draw.text((plate[0] + 6, plate[1] + 10), eid, font=f, fill=COPY_COLOR.get(member.rarity, TEXT), anchor="lm")
        if sup:
            draw.text((plate[0] + 10 + draw.textlength(eid, font=f), plate[1] + 10), sup, font=f,
                      fill=COPY_COLOR.get(member.weapon_rarity or 0, HOLO), anchor="lm")


def _chips(card: Image.Image, chips: list[tuple[str, str]], cx: float, cy: float, mode: str = "") -> None:
    """A team's results in a row centred on cx, each on a small dark tag: stars in gold, cycles, score in cyan."""
    draw = ImageDraw.Draw(card)
    f = h._raj("Bold", 17)
    parts = []
    for kind, value in chips:
        stars = _stars(value) if kind == "stars" else None
        text = ""
        if stars:
            w = stars[1] * 22 - 4
        elif kind == "cycles":
            text = f"{value} CYCLE{'S' if value != '1' else ''}"
            w = draw.textlength(text, font=f)
        else:
            text = value.upper() if kind == "text" else value
            w = draw.textlength(text, font=f) + (18 if kind == "score" else 0)
        parts.append((kind, stars, text, w))
    x = cx - (sum(w + 22 for *_, w in parts) + 8 * (len(parts) - 1)) / 2
    for kind, stars, text, w in parts:
        box = (round(x), round(cy - 14), round(x + w + 22), round(cy + 14))
        layer = Image.new("RGBA", card.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).polygon(h._cut(box, 7), fill=(2, 16, 26, 200), outline=HOLO + (90,))
        base._layer_onto(card, layer)
        draw = ImageDraw.Draw(card)
        if stars:
            _star_row(card, x + 11, cy, *stars, 18)
        else:
            tx = x + 11
            if kind == "score":
                d = 6  # a small diamond, like the map's waypoints
                draw.polygon([(tx + d, cy - d), (tx + 2 * d, cy), (tx + d, cy + d), (tx, cy)], fill=HOLO)
                tx += 18
            color = {"score": HOLO, "cycles": TEXT}.get(kind, DIM)
            if _perfect(mode, kind, value):
                _foil_text(card, (tx, cy + 1), text, f, "lm")
            else:
                draw.text((tx, cy + 1), text, font=f, fill=color, anchor="lm")
        x += w + 22 + 8


def _figure(pic: Image.Image, w: int, hh: int) -> Image.Image:
    """The enemy's whole figure, scaled to fit w x hh with its shape kept: only its empty margins are left out."""
    pic = pic.convert("RGBA")
    if bbox := pic.getchannel("A").getbbox():
        pic = pic.crop(bbox)
    scale = min(w / pic.width, hh / pic.height)
    return pic.resize((max(1, round(pic.width * scale)), max(1, round(pic.height * scale))), Image.LANCZOS)


@functools.lru_cache(maxsize=1024)
def _has_glyph(font, ch: str) -> bool:
    """Whether the font draws this letter (not its empty box)."""
    def look(c):
        m = font.getmask(c)
        return m.size, bytes(m)
    return look(ch) != look("\U000F0000")


def _typeable(text: str, font) -> str:
    """The text with each letter the font lacks swapped for its plain one: 'Saṃvartasthāyi' -> 'Samvartasthāyi'."""
    out = []
    for ch in text:
        if ch.isascii() or _has_glyph(font, ch):
            out.append(ch)
        else:
            out.append("".join(c for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c)) or ch)
    return "".join(out)


def _hp(foe: Enemy) -> str:
    """The HP as hsr.nanoka.cc writes it: "6,241,196", "6,241,196 ×2" for two bars, "1,000 / 2,000" for bars of
    different size."""
    if len(foe.phases) > 1 and len(set(foe.phases)) > 1:
        return " / ".join(f"{round(foe.hp * r):,}" for r in foe.phases)
    return f"{foe.hp:,}" + (f" ×{foe.bars}" if foe.bars > 1 else "")


def _extra_h(foe: Enemy) -> int:
    """The lines an enemy has under its HP: its Voracity HP and its HP change, each only if it has one."""
    return VOR_H * len(_voracity(foe)) + (CHANGE_H if foe.change is not None and foe.hp else 0)


def _foes_h(record: Record) -> int:
    """The enemies' row's height on this record's nodes: 0 without enemies, taller for the enemy with the most
    lines under its HP (every screen as tall, each stacking only its own lines)."""
    foes = [e for t in record.teams for e in t.enemies]
    return FOE_H + max(map(_extra_h, foes)) if foes else 0


def _pct(share: float) -> str:
    """A share as the community table writes it: 0.5625 -> "56.25%", 1.08 -> "108%"."""
    return f"{share * 100:.2f}".rstrip("0").rstrip(".") + "%"


def _voracity(foe: Enemy) -> list[str]:
    """Its Voracity lines (see hsr_enemies.voracity_extra): the extra HP against Elation DMG, then against any other
    DMG, as "+2,177,697 (30%)"; none when it isn't corroded. Both are shown even when they're the same (Lv 1 and 2),
    each beside its own mark."""
    return [f"+{hp:,} ({_pct(share)})" for hp, share in voracity_extra(foe.hp, foe.bars, foe.phases, foe.voracity,
                                                                         foe.corrosion)]


def _mark(elation: Image.Image | None, crossed: bool, size: int = 18) -> Image.Image:
    """The Elation path's mark, or (crossed) the same mark struck through by one red diagonal line for any other
    DMG; a plain ring when the picture couldn't be had."""
    out = Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))
    if elation is not None:
        fig = _figure(elation, size * SS, size * SS)
        out.alpha_composite(fig, ((out.width - fig.width) // 2, (out.height - fig.height) // 2))
    else:
        ImageDraw.Draw(out).ellipse((SS, SS, out.width - SS, out.height - SS), outline=TEXT, width=2 * SS)
    if crossed:
        d = ImageDraw.Draw(out)
        d.line((out.width * 0.88, out.height * 0.1, out.width * 0.12, out.height * 0.9), fill=STRIKE, width=round(2.2 * SS))
    return out.resize((size, size), Image.LANCZOS)


def _vs_label(draw, foe: Enemy, font, room: float) -> str:
    """When the enemy last came, as fits in room: "vs Enwreathed by the World · V4.4", the season's name cut short
    ("vs Enwreathed by t… · V4.4") before the version goes ("vs V4.4"), else nothing. The version only when known."""
    version = f"V{foe.prev_version}" if foe.prev_version else ""
    name = _typeable(foe.prev_season, font) if foe.prev_season else ""
    tries = []
    if name:
        tail = f" · {version}" if version else ""
        tries.append(f"vs {name}{tail}")
        name_room = room - draw.textlength(f"vs {tail}", font=font)
        if name_room >= draw.textlength("Abcd…", font=font):
            tries.append(f"vs {base._fit_text(draw, name, font, int(name_room))}{tail}")
    if version:
        tries.append(f"vs {version}")
    return next((t for t in tries if draw.textlength(t, font=font) <= room), "")


def _change(change: float, font) -> tuple[str, tuple]:
    """An HP change as the card writes it, and its colour: "(+12.5%)" green, "(−8.0%)" red, "(±0%)" grey."""
    if round(change, 1) == 0:
        return "(±0%)", DIM
    minus = "−" if _has_glyph(font, "−") else "-"
    return (f"(+{change:,.1f}%)", UP) if change > 0 else (f"({minus}{-change:,.1f}%)", DOWN)


def _art(card: Image.Image, pic: Image.Image, box) -> None:
    """The enemy's whole figure as large as the screen holds it, faded like the boss art behind the teams used to
    be (at most 80% there), fading further towards its foot where the text goes, kept inside the screen's cut
    corners."""
    x0, y0, x1, y1 = (round(v) for v in box)
    w, hh = x1 - x0, y1 - y0
    fig = _figure(pic, w - 12, hh - 10)
    layer = Image.new("RGBA", (w, hh), (0, 0, 0, 0))
    layer.alpha_composite(fig, (round((w - fig.width) / 2), max(0, hh - 4 - fig.height)))
    fade = Image.linear_gradient("L").resize((w, hh)).point(lambda v: round(255 * ART_FADE * (1 - max(0, v - 130) / 190)))
    shape = Image.new("L", (w * SS, hh * SS), 0)
    ImageDraw.Draw(shape).polygon(h._cut((0, 0, w * SS - 1, hh * SS - 1), 10 * SS), fill=255)
    alpha = ImageChops.multiply(layer.getchannel("A"), ImageChops.multiply(fade, shape.resize((w, hh), Image.LANCZOS)))
    layer.putalpha(alpha)
    card.alpha_composite(layer, (x0, y0))


def _shade(card: Image.Image, box, top: float) -> None:
    """A soft dark rise behind the enemy's text, from clear at top to deep at the screen's foot."""
    x0, y0, x1, y1 = (round(v) for v in box)
    w, hh = x1 - x0, y1 - round(top)
    if hh <= 0:
        return
    ramp = Image.linear_gradient("L").resize((w, hh)).point(lambda v: round(min(1, v / 110) * 225))
    shape = Image.new("L", (w * SS, (y1 - y0) * SS), 0)
    ImageDraw.Draw(shape).polygon(h._cut((0, 0, w * SS - 1, (y1 - y0) * SS - 1), 10 * SS), fill=255)
    shape = shape.resize((w, y1 - y0), Image.LANCZOS).crop((0, (y1 - y0) - hh, w, y1 - y0))
    layer = Image.new("RGBA", (w, hh), (1, 9, 16, 255))
    layer.putalpha(ImageChops.multiply(ramp, shape))
    card.alpha_composite(layer, (x0, y1 - hh))


def _foe(card: Image.Image, foe: Enemy, pic: Image.Image | None, box, elation: Image.Image | None = None) -> None:
    """One enemy on its own small screen: its whole figure, faded, as large as the screen holds it, and over its
    foot its name, level and HP, then only the lines it has: its Voracity HP with the corrosion level, and how much
    more or less HP it has than when it last came in this mode (with that season's name when it fits)."""
    x0, y0, x1, y1 = (round(v) for v in box)
    w = x1 - x0
    _box(card, (x0, y0, x1, y1), (2, 16, 26, 200), 90, 10)
    if pic is not None:
        _art(card, pic, (x0 + 1, y0 + 1, x1 - 1, y1 - 1))
    draw = ImageDraw.Draw(card)
    # the lines from the foot up: the change, the Voracity, the numbers, then the name over them
    vor_lines = _voracity(foe)
    has_change = foe.change is not None and bool(foe.hp)
    y = y1 - 16
    change_y = y if has_change else None
    y -= CHANGE_H if has_change else 0
    vor_ys = [y - VOR_H * (len(vor_lines) - 1 - i) for i in range(len(vor_lines))]  # Elation's, then any other's
    y -= VOR_H * len(vor_lines)
    stats_y = y + 1
    room = w - 16
    name = foe.name.upper() or "UNKNOWN"
    for size in (15, 14, 13):
        font = h._raj("Bold", size)
        lines = base._wrap(draw, _typeable(name, font), font, room, 2)
        if len(lines) == 1 or all(draw.textlength(l, font=font) <= room and not l.endswith("…") for l in lines):
            break
    step = font.size + 3
    name_y = stats_y - 24 - (len(lines) - 1) * step  # the first name line's middle
    _shade(card, (x0 + 1, y0 + 1, x1 - 1, y1 - 1), name_y - 46)
    if pic is None:  # no picture: an empty waypoint where it would stand
        cx, cy, d = (x0 + x1) / 2, (y0 + name_y) / 2 - 8, 18
        draw.polygon([(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)], outline=FAINT, width=2)
        f = h._raj("Bold", 11)
        tw = sum(draw.textlength(ch, font=f) + 2.4 for ch in "NO IMAGE") - 2.4
        h._spaced(draw, (cx - tw / 2, cy + d + 16), "NO IMAGE", f, FAINT, 2.4)
    mid = (x0 + x1) / 2
    for i, line in enumerate(lines):
        draw.text((mid, name_y + i * step), line, font=font, fill=TEXT, anchor="mm")
    if has_change:
        f, sf = h._raj("Bold", 14), h._raj("SemiBold", 12)
        text, colour = _change(foe.change, f)
        tw = draw.textlength(text, font=f)
        vs = _vs_label(draw, foe, sf, w - 14 - tw - 6)
        full = tw + (6 + draw.textlength(vs, font=sf) if vs else 0)
        cx = mid - full / 2
        draw.text((cx, change_y), text, font=f, fill=colour, anchor="lm")
        if vs:
            draw.text((cx + tw + 6, change_y), vs, font=sf, fill=DIM, anchor="lm")
    for i, (value, vy) in enumerate(zip(vor_lines, vor_ys)):  # [Elation's mark] +x (y%), [struck mark] +x (y%)
        icon = _mark(elation, crossed=i == 1)
        for size in (14, 13, 12):
            vf = h._raj("Bold", size)
            full = icon.width + 6 + draw.textlength(value, font=vf)
            if full <= w - 12:
                break
        x = mid - full / 2
        card.alpha_composite(icon, (round(x), round(vy - icon.height / 2)))
        draw = ImageDraw.Draw(card)
        draw.text((x + icon.width + 6, vy), value, font=vf, fill=ROSE, anchor="lm")
    if foe.corrosion:  # "VORACITY LV 4" at the top of its screen (also when only its adds are corroded)
        f = h._raj("Bold", 12)
        label = _vor_label(foe)
        tw = sum(draw.textlength(ch, font=f) + 1.8 for ch in label) - 1.8
        px, py = mid - tw / 2, y0 + 16
        draw.rounded_rectangle((px - 8, py - 10, px + tw + 8, py + 10), radius=4, fill=(14, 6, 12), outline=ROSE_DIM, width=1)
        h._spaced(draw, (px, py), label, f, ROSE, 1.8)
    small = h._raj("Bold", 11)
    parts = []
    if foe.level:
        parts.append(("LV", str(foe.level), TEXT))
    if foe.hp:
        parts.append(("HP", _hp(foe), HOLO))
    if not parts:
        return
    label_w = lambda t: sum(draw.textlength(ch, font=small) + 1.4 for ch in t)  # noqa: E731
    for size in (16, 14, 13, 12):  # long bar-by-bar HP gets smaller digits before it runs off its screen
        big = h._raj("Bold", size)
        widths = [label_w(a) + 4 + draw.textlength(b, font=big) for a, b, _ in parts]
        if sum(widths) + 14 * (len(parts) - 1) <= w - 12:
            break
    x = mid - (sum(widths) + 14 * (len(parts) - 1)) / 2
    for (label, value, colour), pw in zip(parts, widths):
        h._spaced(draw, (x, stats_y), label, small, DIM, 1.4)
        draw.text((x + label_w(label) + 4, stats_y), value, font=big, fill=colour, anchor="lm")
        x += pw + 14


def _foes(card: Image.Image, foes: list[Enemy], images: dict, x0: float, x1: float, y: float,
          fh: int = FOE_H) -> None:
    """A node's enemies side by side, centred, fh tall (see _foes_h); an empty screen saying so when the game data
    doesn't know them."""
    if not foes:
        box = (round(x0), round(y), round(x1), round(y + fh))
        _box(card, box, (2, 16, 26, 140), 50, 10)
        draw = ImageDraw.Draw(card)
        f = h._raj("Bold", 12)
        text = "ENEMIES NOT KNOWN YET"
        tw = sum(draw.textlength(ch, font=f) + 2.6 for ch in text) - 2.6
        h._spaced(draw, ((x0 + x1 - tw) / 2, y + fh / 2), text, f, FAINT, 2.6)
        return
    n = len(foes)
    w = min(FOE_MAX_W, (x1 - x0 - FOE_GAP * (n - 1)) / n)
    x = (x0 + x1 - (w * n + FOE_GAP * (n - 1))) / 2
    for foe in foes:
        _foe(card, foe, images.get(foe.art or ""), (x, y, x + w, y + fh), images.get(ELATION_ICON))
        x += w + FOE_GAP


def _team(card: Image.Image, team: Team, images: dict, box, chips: bool, mode: str = "", foes: int = 0,
          waves: int = 0) -> None:
    """A node on its own screen: a waypoint and its name, every wave's enemies in rows over the boss (else the boss
    wave's enemies on their own panels), the team's characters on tiles under those and its results at the foot."""
    x0, y0, x1, y1 = box
    _box(card, box, TEAM_FILL, 100, 12)
    draw = ImageDraw.Draw(card)
    cy = y0 + LABEL_H / 2 + 4
    d = 5
    draw.polygon([(x0 + 18, cy - d), (x0 + 18 + d, cy), (x0 + 18, cy + d), (x0 + 18 - d, cy)], fill=HOLO)
    room = x1 - x0 - 48
    corroded = max((e for e in team.enemies if e.corrosion), key=lambda e: e.corrosion, default=None) if waves else None
    if corroded:  # the node's Voracity level beside its name (only its adds may carry it: Pure Fiction)
        _corrosion_tag(card, _vor_label(corroded), x1 - 14, cy)
        room -= 150
        draw = ImageDraw.Draw(card)
    label, font = team.label.upper(), h._raj("Bold", 19)  # "NODE 1", "STARWARD", "KNIGHT II": the enemies say who
    h._spaced(draw, (x0 + 32, cy), base._fit_text(draw, label, font, room - 1.6 * len(label)), font, TEXT, 1.6)
    top = y0 + LABEL_H + 6
    if foes:
        _foes(card, team.enemies, images, x0 + 14, x1 - 14, top, foes)
        top += foes + 12
    if waves:  # the waves in place of the boss panels; a node without them keeps its panel, as tall
        if any(w.enemies for w in team.waves):
            _waves(card, team, images, x0 + 14, x1 - 14, top, waves)
        else:
            _foes(card, team.enemies, images, x0 + 14, x1 - 14, top, waves)
        top += waves + 12
    if not team.attempted:  # where the team and its results would be
        _untried(card, (x0 + 14, top, x1 - 14, max(top + TILE_H, y1 - 12)))
        return
    members = team.members[:4]
    row = len(members) * TILE_W + max(0, len(members) - 1) * TILE_GAP
    x = round((x0 + x1 - row) / 2)
    for m in members:
        _tile(card, m, images.get(m.icon_url or ""), x, top)
        x += TILE_W + TILE_GAP
    if team.chips:
        _chips(card, team.chips, (x0 + x1) / 2, y1 - CHIPS_H / 2 - 6, mode)


def _untried(card: Image.Image, box) -> None:
    """A node not played yet: an unlit holo screen with a dashed rim, an empty waypoint and "NOT ATTEMPTED YET"
    over "NO TEAM ON RECORD", all centred."""
    x0, y0, x1, y1 = (round(v) for v in box)
    _box(card, (x0, y0, x1, y1), (2, 14, 22, 170), 40, 12)
    layer = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    w, hh = x1 - x0, y1 - y0
    inset, dash, gap = 9, 10, 7  # a dashed rim inside the screen's, like a route not yet travelled
    pts = h._cut((inset, inset, w - 1 - inset, hh - 1 - inset), 9)
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        length = math.hypot(bx - ax, by - ay)
        t = 0.0
        while t < length:
            e = min(t + dash, length)
            d.line((ax + (bx - ax) * t / length, ay + (by - ay) * t / length,
                    ax + (bx - ax) * e / length, ay + (by - ay) * e / length), fill=HOLO + (95,), width=1)
            t += dash + gap
    card.alpha_composite(layer, (x0, y0))
    draw = ImageDraw.Draw(card)
    big, small = h._raj("Bold", 24), h._raj("SemiBold", 13)
    text, sub = "NOT ATTEMPTED YET", "NO TEAM ON RECORD"
    tw = sum(draw.textlength(ch, font=big) + 3 for ch in text) - 3
    sw = sum(draw.textlength(ch, font=small) + 2.4 for ch in sub) - 2.4
    r = 10  # the empty waypoint before the words
    room = w - 40
    if tw + 2 * r + 14 > room:  # a narrow screen: the words alone
        r = 0
    total = tw + (2 * r + 14 if r else 0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 - 8
    tx = cx - total / 2
    if r:
        wx = tx + r
        draw.polygon([(wx, cy - r), (wx + r, cy), (wx, cy + r), (wx - r, cy)], outline=HOLO, width=2)
        draw.line((wx - r + 3, cy + r - 3, wx + r - 3, cy - r + 3), fill=DIM, width=2)
        tx += 2 * r + 14
    h._spaced(draw, (tx, cy), text, big, TEXT, 3)
    h._spaced(draw, (cx - sw / 2, cy + 26), sub, small, DIM, 2.4)


def _side(card: Image.Image, record: Record, label: str, value: str, box, images: dict) -> None:
    """A stage's own number beside its screen: the label over a big value, or the rank's chess piece."""
    _box(card, box, h.PANEL, 120, 12)
    x0, y0, x1, y1 = box
    draw = ImageDraw.Draw(card)
    mid = (x0 + x1) / 2
    if label.lower() in ("rank", "medal"):  # the piece speaks for itself, unlabelled (Syphex's pick)
        piece = rc._rank_piece(record, value, 96, images)
        card.alpha_composite(piece, (round(mid - piece.width / 2), round((y0 + y1) / 2 - piece.height / 2)))
        return
    f = h._raj("Bold", 12)
    text = label.upper()
    tw = sum(draw.textlength(ch, font=f) + 2.6 for ch in text) - 2.6
    h._spaced(draw, (mid - tw / 2, y0 + 22), text, f, DIM, 2.6)
    big = h._raj("Bold", 60)
    if _perfect(record.mode, label.lower(), value):
        _foil_text(card, (mid, (y0 + 30 + y1) / 2), value, big, "mm")
        return
    h._top_text(card, (mid - draw.textlength(value, font=big) / 2, (y0 + 30 + y1) / 2 - 34), value, big, TEXT, 0)


def _stage_line(card: Image.Image, text: str, y: float, x0: float, x1: float) -> None:
    """The line over a stage of its own: its name spaced between two light traces, the King's between crowns."""
    draw = ImageDraw.Draw(card)
    f = h._raj("Bold", 22)
    tw = sum(draw.textlength(ch, font=f) + 5 for ch in text) - 5
    side = 40 if text == "KING" else 0
    mid = (x0 + x1) / 2
    half = tw / 2 + side
    for a, b in ((x0, mid - half - 16), (mid + half + 16, x1)):
        draw.line((a, y, b, y), fill=HOLO + (120,), width=1)
    h._top_text(card, (mid - tw / 2, y - f.size / 2 - 2), text, f, HOLO, 5)
    if side:
        crown = icons.crown(28)
        card.alpha_composite(crown, (round(mid - half), round(y - 16)))
        card.alpha_composite(crown, (round(mid + tw / 2 + 12), round(y - 16)))


def _floors(card: Image.Image, floors: list[tuple[str, int, int, bool]], x0: float, x1: float, y: float) -> None:
    """Every floor played as a small readout in a row: its number, its stars and the cycles it took (QUICK for a
    floor skipped by quick clear)."""
    n = len(floors)
    gap = 8
    w = min(120, (x1 - x0 - gap * (n - 1)) / n)
    x = (x0 + x1 - (w * n + gap * (n - 1))) / 2
    lf, big, small = h._raj("Bold", 12), h._raj("Bold", 22), h._raj("Bold", 11)
    for label, stars, cycles, quick in floors:
        box = (round(x), round(y), round(x + w), round(y + FLOORS_H - 14))
        _box(card, box, h.PANEL, 110 if not quick else 60, 8)
        draw = ImageDraw.Draw(card)
        mid = x + w / 2
        lw = sum(draw.textlength(ch, font=lf) + 2 for ch in label) - 2
        h._spaced(draw, (mid - lw / 2, box[1] + 13), label, lf, DIM, 2)
        if quick:
            draw.text((mid, box[1] + 38), "QUICK", font=h._raj("Bold", 15), fill=FAINT, anchor="mm")
        else:
            num = str(cycles)
            nw, uw = draw.textlength(num, font=big), sum(draw.textlength(ch, font=small) + 1.2 for ch in "CYC") - 1.2
            cx = mid - (nw + 4 + uw) / 2
            if cycles == 0:  # a 0-cycle clear in foil, like the totals
                _foil_text(card, (cx, box[1] + 37), num, big, "lm")
            else:
                draw.text((cx, box[1] + 37), num, font=big, fill=HOLO, anchor="lm")
            draw = ImageDraw.Draw(card)
            h._spaced(draw, (cx + nw + 4, box[1] + 40), "CYC", small, DIM, 1.2)
        _star_row(card, mid - (3 * 14 - 4) / 2, box[3] - 9, stars, 3, 10)
        x += w + gap


def _row_h(foe: Enemy) -> int:
    """An enemy's row: two lines, three when it has both Voracity HP and an HP change."""
    return WAVE_LINE + (WAVE_MORE if foe.change is not None and foe.hp and _voracity(foe) else 0)


def _rows_h(team: Team) -> int:
    """The height of a node's wave rows, its padding left out."""
    waves = [w for w in team.waves if w.enemies]
    return sum(WAVE_HEAD + sum(map(_row_h, w.enemies)) for w in waves) + WAVE_GAP * max(0, len(waves) - 1)


def _waves_h(record: Record) -> int:
    """The wave screen's height on this record's nodes (it takes the boss panels' place): as tall as the node with
    the most rows needs, and at least WAVES_MIN; 0 when no node has its waves."""
    if not any(w.enemies for t in record.teams for w in t.waves):
        return 0
    return max(WAVES_MIN, 2 * WAVE_PAD + max(map(_rows_h, record.teams)))


def _short(name: str) -> str:
    """A long name's own part: 'Ichor Memosprite: Winged Serpent' -> 'Winged Serpent', 'Lord of Ash, Asat Pramad'
    -> 'Asat Pramad'."""
    return re.split(r"[:,]", name)[-1].strip() or name


def _portrait(card: Image.Image, foe: Enemy, pic: Image.Image | None, x: float, y: float) -> None:
    """An enemy's small portrait on a tile with a cut corner, its rim gold for a boss, purple for an elite; a
    corroded one ringed in rose with a "V" pip at its foot."""
    k, n = SS, PORT
    tile = Image.new("RGBA", (n, n), (6, 22, 32, 255))
    if pic is not None:
        tile.alpha_composite(rc._cover(pic, n, n, top=True), (0, 0))
    mask = Image.new("L", (n * k, n * k), 0)
    shape = h._cut((0, 0, n * k - 1, n * k - 1), 7 * k)
    ImageDraw.Draw(mask).polygon(shape, fill=255)
    tile.putalpha(ImageChops.multiply(tile.getchannel("A"), mask.resize((n, n), Image.LANCZOS)))
    card.alpha_composite(tile, (round(x), round(y)))
    rim = Image.new("RGBA", (n * k, n * k), (0, 0, 0, 0))
    ImageDraw.Draw(rim).line(shape + shape[:1], fill=RANK_COLOR.get(foe.rank, HOLO) + (230 if foe.rank else 110,),
                             width=(2 if foe.rank else 1) * k)
    card.alpha_composite(rim.resize((n, n), Image.LANCZOS), (round(x), round(y)))
    if foe.corrosion:
        draw = ImageDraw.Draw(card)
        draw.polygon(h._cut((x - 3, y - 3, x + n + 2, y + n + 2), 9), outline=ROSE_DIM)
        px, py = x + n - 7, y + n - 4
        draw.rounded_rectangle((px - 7, py - 7, px + 7, py + 7), radius=3, fill=(14, 6, 12), outline=ROSE)
        draw.text((px, py), "V", font=h._raj("Bold", 12), fill=ROSE, anchor="mm")


def _wave_row(card: Image.Image, foe: Enemy, images: dict, elation, x0: float, x1: float, y: float, level: int) -> None:
    """One kind of enemy in a wave: its portrait, its name with how many stand at the start, its HP on the right, and
    under them its rank (boss / elite), its level when it isn't the node's, and its Voracity HP."""
    _portrait(card, foe, images.get(foe.icon or ""), x0, y + (WAVE_LINE - PORT) / 2)
    draw = ImageDraw.Draw(card)
    tx = x0 + PORT + 10
    small, big = h._raj("Bold", 10), h._raj("Bold", 15)
    label_w = lambda t, f=small, s=1.4: sum(draw.textlength(ch, font=f) + s for ch in t) - s  # noqa: E731
    tags = []  # the second line's left side: (text, colour)
    if foe.rank:
        tags.append((foe.rank.upper(), RANK_COLOR[foe.rank]))
    if foe.summon:
        tags.append(("SUMMON", DIM))
    if foe.level and level and foe.level != level:
        tags.append((f"LV {foe.level}", DIM))
    vor = voracity_extra(foe.hp, foe.bars, foe.phases, foe.voracity, foe.corrosion)
    two = bool(tags or vor or foe.change is not None)
    y1 = y + (14 if two else WAVE_LINE / 2)
    y2 = y + 32
    nf = h._raj("Bold", 15)
    count = f"×{foe.count}" if foe.count > 1 else ""
    cw = draw.textlength(count, font=nf) + 5 if count else 0
    name = _typeable(foe.name or "Unknown", nf)
    names = [name, _short(name)]
    value, hp_w = _hp(foe) if foe.hp else "", 0
    for size in (15, 14, 13, 12, 11):  # the HP's digits get smaller before the name is cut short
        big = h._raj("Bold", size)
        hp_w = label_w("HP") + 4 + draw.textlength(value, font=big) if value else 0
        room = x1 - tx - hp_w - 12 - cw
        if any(draw.textlength(n, font=nf) <= room for n in names):
            break
    name = next((n for n in names if draw.textlength(n, font=nf) <= room), base._fit_text(draw, names[-1], nf, room))
    if value:
        hx = x1 - hp_w
        h._spaced(draw, (hx, y1 + 1), "HP", small, DIM, 1.4)
        draw.text((hx + label_w("HP") + 4, y1), value, font=big, fill=HOLO, anchor="lm")
    draw.text((tx, y1), name, font=nf, fill=TEXT, anchor="lm")
    if count:
        draw.text((tx + draw.textlength(name, font=nf) + 5, y1), count, font=nf, fill=HOLO, anchor="lm")
    x = tx
    for text, colour in tags:
        h._spaced(draw, (x, y2), text, small, colour, 1.4)
        x += label_w(text) + 10
    if foe.change is not None and foe.hp:  # since it last came: beside the tags, or under its Voracity HP
        cf, sf = h._raj("Bold", 13), h._raj("SemiBold", 12)
        text, colour = _change(foe.change, cf)
        cy, cx, limit = (y + 32 + WAVE_MORE, tx, x1) if vor else (y2, x, x1)
        cw2 = draw.textlength(text, font=cf)
        vs = _vs_label(draw, foe, sf, limit - cx - cw2 - 6)
        draw.text((cx, cy), text, font=cf, fill=colour, anchor="lm")
        if vs:
            draw.text((cx + cw2 + 6, cy), vs, font=sf, fill=DIM, anchor="lm")
    if vor:  # [Elation's mark] +x  [struck mark] +y, from the right
        vf = h._raj("Bold", 13)
        rx = x1
        for i, (extra, _) in reversed(list(enumerate(vor))):
            text = f"+{extra:,}"
            rx -= draw.textlength(text, font=vf)
            draw.text((rx, y2), text, font=vf, fill=ROSE, anchor="lm")
            icon = _mark(elation, crossed=i == 1, size=14)
            rx -= icon.width + 4
            card.alpha_composite(icon, (round(rx), round(y2 - icon.height / 2)))
            draw = ImageDraw.Draw(card)
            rx -= 12


def _backdrop(card: Image.Image, pic: Image.Image, box, rows_top: float) -> None:
    """The boss behind a node's wave rows: its whole figure as large as the screen holds it, faded to BOSS_FADE and
    further down where the rows are, kept inside the screen's cut corners."""
    x0, y0, x1, y1 = (round(v) for v in box)
    w, hh = x1 - x0, y1 - y0
    fig = _figure(pic, w - 12, hh - 8)
    layer = Image.new("RGBA", (w, hh), (0, 0, 0, 0))
    layer.alpha_composite(fig, (round((w - fig.width) / 2), max(0, round((hh - fig.height) / 2))))
    edge = max(0.0, min(1.0, (rows_top - y0) / hh))
    ramp = Image.linear_gradient("L").resize((1, hh)).point(
        lambda v: round(255 * BOSS_FADE * (1 - 0.55 * max(0.0, min(1.0, (v / 255 - edge + 0.12) / 0.2)))))
    shape = Image.new("L", (w * SS, hh * SS), 0)
    ImageDraw.Draw(shape).polygon(h._cut((0, 0, w * SS - 1, hh * SS - 1), 10 * SS), fill=255)
    alpha = ImageChops.multiply(layer.getchannel("A"), ImageChops.multiply(ramp.resize((w, hh)), shape.resize((w, hh), Image.LANCZOS)))
    layer.putalpha(alpha)
    card.alpha_composite(layer, (x0, y0))


def _waves(card: Image.Image, team: Team, images: dict, x0: float, x1: float, y: float, wh: int) -> None:
    """A node's every wave on one screen, its boss faded behind them (the boss of its last wave, else its first elite,
    else its first enemy, with a picture; see _boss_first): "WAVE 1" over a row per kind of enemy (see _wave_row), with "MORE KEEP COMING" on a Pure Fiction wave
    whose adds keep coming. The rows sit at the screen's foot, the boss showing above them."""
    waves = [w for w in team.waves if w.enemies]
    _box(card, (x0, y, x1, y + wh), (2, 16, 26, 200), 90, 10)
    top = y + wh - WAVE_PAD - _rows_h(team)
    if pic := next((images[e.art] for e in _boss_first(team.enemies) if e.art and e.art in images), None):
        _backdrop(card, pic, (x0 + 1, y + 1, x1 - 1, y + wh - 1), top)
    elation = images.get(ELATION_ICON)
    level = next((e.level for e in team.enemies if e.level), 0)
    ix0, ix1 = x0 + 12, x1 - 12
    yy = top
    f, nf = h._raj("Bold", 12), h._raj("Bold", 10)
    for i, wave in enumerate(waves, 1):
        draw = ImageDraw.Draw(card)
        cy = yy + WAVE_HEAD / 2
        text = f"WAVE {i}"
        tw = sum(draw.textlength(ch, font=f) + 2.6 for ch in text) - 2.6
        h._spaced(draw, (ix0, cy), text, f, HOLO, 2.6)
        end = ix1
        if wave.endless:
            note = "MORE KEEP COMING"
            nw = sum(draw.textlength(ch, font=nf) + 1.8 for ch in note) - 1.8
            h._spaced(draw, (ix1 - nw, cy), note, nf, DIM, 1.8)
            end = ix1 - nw - 10
        draw.line((ix0 + tw + 10, cy, end, cy), fill=HOLO + (60,), width=1)
        yy += WAVE_HEAD
        for foe in wave.enemies:
            _wave_row(card, foe, images, elation, ix0, ix1, yy, level)
            yy += _row_h(foe)
        yy += WAVE_GAP


def _boss_first(foes: list[Enemy]) -> list[Enemy]:
    """The enemies with the boss first, then the elites, then the rest, each kind in its own order."""
    return sorted(foes, key=lambda e: {"boss": 0, "elite": 1}.get(e.rank, 2))


def _vor_label(foe: Enemy) -> str:
    """ "VORACITY LV 4" for the stage's Voracity Corrosion, "VORACITY" for one that is the enemy's own (no level)."""
    return "VORACITY" if foe.innate else f"VORACITY LV {foe.corrosion}"


def _corrosion_tag(card: Image.Image, label: str, right: float, cy: float) -> None:
    """ "VORACITY LV 4" on a dark tag, its right edge at right."""
    draw = ImageDraw.Draw(card)
    f = h._raj("Bold", 12)
    tw = sum(draw.textlength(ch, font=f) + 1.8 for ch in label) - 1.8
    px = right - 8 - tw
    draw.rounded_rectangle((px - 8, cy - 11, px + tw + 8, cy + 11), radius=4, fill=(14, 6, 12), outline=ROSE_DIM, width=1)
    h._spaced(draw, (px, cy), label, f, ROSE, 1.8)


def _section_h(record: Record) -> int:
    if record.empty or not record.teams:
        return HEAD + 50
    chips = any(t.chips for t in record.teams)
    waves = _waves_h(record)
    foes = 0 if waves else _foes_h(record)
    rows = rc._rows(record)
    return HEAD + (FLOORS_H if record.floors else 0) + sum(_team_h(chips, foes, waves) + GAP + (STAGE_H if head else 0) for head, _ in rows) - GAP + INNER


def draw_records(uid: str, records: list[Record], images: dict[str, Image.Image], nickname: str | None = None) -> bytes:
    base.FONTS = base.FONTS or base.Fonts()
    top = PAD + HEAD_H + GAP
    height = top + sum(_section_h(r) + GAP for r in records) - GAP + PAD
    card = _starmap(W, height, uid)

    # the header: one screen across the top
    _box(card, (PAD, PAD, W - PAD, PAD + HEAD_H))
    h._top_text(card, (PAD + 24, PAD + 14), "BATTLE RECORDS", h._raj("Bold", 40), (255, 255, 255), 6)
    draw = ImageDraw.Draw(card)
    sub = "HONKAI: STAR RAIL" + (f"  ·  {nickname.upper()}" if nickname else "")
    h._spaced(draw, (PAD + 26, PAD + 72), sub, h._raj("SemiBold", 17), DIM, 1.8)
    server = base.server_name("hsr", uid)
    draw.text((W - PAD - 22, PAD + 72), f"{server + ' · ' if server else ''}UID {uid}".upper(), font=h._raj("SemiBold", 15),
              fill=FAINT, anchor="rm")

    y = top
    for record in records:
        sh = _section_h(record)
        light = MODE_LIGHT.get(record.mode, HOLO)
        _box(card, (PAD, y, W - PAD, y + sh), MODE_FILL, 130)
        draw = ImageDraw.Draw(card)
        draw.rectangle((PAD + INNER, y + 22, PAD + INNER + 3, y + 76), fill=light)  # the mode's status light
        glow = Image.new("RGBA", (40, 90), (0, 0, 0, 0))
        ImageDraw.Draw(glow).rectangle((18, 18, 21, 72), fill=light + (200,))
        card.alpha_composite(glow.filter(ImageFilter.GaussianBlur(5)), (PAD + INNER - 18, y + 4))
        tx = PAD + INNER + 18
        h._top_text(card, (tx, y + 18), record.title.upper(), h._raj("Bold", 32), (255, 255, 255), 4)
        draw = ImageDraw.Draw(card)
        if record.season:
            h._spaced(draw, (tx + 2, y + 70), base._fit_text(draw, record.season.upper(), h._raj("SemiBold", 16), 560),
                      h._raj("SemiBold", 16), DIM, 1.4)
        right = W - PAD - INNER
        for label, value in reversed(record.headline):
            w = _readout_w(draw, label, value)
            _readout(card, (right - w, y + 18, right, y + 82), label, value, record.mode)
            right -= w + 10
        if record.empty or not record.teams:
            draw = ImageDraw.Draw(card)
            draw.text((PAD + INNER + 4, y + HEAD + 16), record.empty or "Nothing to show.", font=h._raj("SemiBold", 18),
                      fill=DIM, anchor="lm")
            y += sh + GAP
            continue
        chips = any(t.chips for t in record.teams)
        waves = _waves_h(record)
        foes = 0 if waves else _foes_h(record)
        th = _team_h(chips, foes, waves)
        by = y + HEAD
        col_w = (W - 2 * PAD - 2 * INNER - 2 * GAP) // 3
        for head, row in rc._rows(record):
            if head:
                _stage_line(card, head.upper(), by + STAGE_H / 2 - 4, PAD + INNER, W - PAD - INNER)
                by += STAGE_H
            row_w = len(row) * col_w + (len(row) - 1) * GAP
            bx = (W - row_w) // 2
            for team in row:
                if team.plight:
                    rc._shimmer(card, (bx, by, bx + col_w, by + th))
                _team(card, team, images, (bx, by, bx + col_w, by + th), chips, record.mode, foes, waves)
                inset = max(16, (th - SIDE_H) // 2)  # as tall as a readout needs, centred on the screen
                edge = bx - 2 * GAP
                for label, value in reversed(team.left):
                    _side(card, record, label, value, (edge - SIDE_W, by + inset, edge, by + th - inset), images)
                    edge -= SIDE_W + 12
                edge = bx + col_w + 2 * GAP
                for label, value in team.right:
                    _side(card, record, label, value, (edge, by + inset, edge + SIDE_W, by + th - inset), images)
                    edge += SIDE_W + 12
                bx += col_w + GAP
            by += th + GAP
        if record.floors:  # every floor's stars and cycles, under the teams
            _floors(card, record.floors, PAD + INNER, W - PAD - INNER, by)
        y += sh + GAP

    out = io.BytesIO()
    card.convert("RGB").save(out, "PNG", compress_level=3)
    return out.getvalue()
