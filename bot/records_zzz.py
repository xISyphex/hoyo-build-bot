"""ZZZ's battle records drawn as the same retro dashboard as its build card: a console with screws, each mode a
panel cut into it, the totals on small readout screens, each battle a cartridge with its boss on a dark screen at the
top (its whole picture, faded, with its name, level and HP on a band over its foot; Shiyu Defense's lists every kind
of enemy in the battle there instead, a row each over the faded boss), its agents on little CRT monitors under that and
its results under those."""

from __future__ import annotations

import functools
import io
import unicodedata
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from . import card as base
from . import card_zzz as z
from . import record_icons
from . import records_card as rc
from .records import Enemy, Member, Record, Team

W = rc.W  # as wide as the other games' records
BADGES = Path(__file__).parent / "record_badges"  # each mode's emblem, from the game (zzz-<mode>.png)
BADGE_H = 66
PAD = 24
GAP = 14
INNER = 16  # a mode panel's padding round its teams
MON_W, MON_H = 104, 108  # an agent's monitor, near square so a round icon's square loses little
MON_GAP = 10
BANGBOO = 68
HEAD = 88  # a mode panel's header
LABEL_H = 34  # a team's name over its monitors
CHIPS_H = 40  # a team's results under them
TEAM_H = LABEL_H + 8 + MON_H + 10 + CHIPS_H
FOE_H = 330  # the boss's screen over the agents: its whole picture, and its name, level and HP over its foot
CHANGE_H = 20  # and a line more under the HP for its change since the boss last came, when it has one
ART_FADE = 0.8  # the picture at most this opaque, fading further towards the text at its foot
UP, DOWN, SAME = (110, 226, 120), (255, 96, 96), (150, 146, 168)  # more HP than last time, less, the same
ROWS_PAD = 12  # Shiyu Defense's enemy rows: their padding on the boss's screen
ROWS_HEAD = 26  # the "ENEMIES · 3 WAVES" line over them
ROW_H = 46  # an enemy's row: portrait, name and HP, then its rank (and the boss's HP change)
ROWS_ART = 120  # the boss's picture shows at least this much above the rows
PORT = 38  # the portrait's size
BOSS_FADE = 0.55  # the boss behind the rows at most this opaque, fainter where the rows are
RANK_COLOR = {"boss": (255, 120, 96), "elite": (200, 150, 255)}  # the tag and the portrait's rim
STAGE_H = 40  # the line over a stage of its own (Adversity Mode)
SIDE_W = 150  # a stage's own numbers, as readouts beside its cartridge
SIDE_H = 200  # and at most this tall, centred on it
MODE_LAMP = {"sd": (94, 200, 255), "da": (255, 86, 86)}  # each mode's pilot lamp
RARITY_GLASS = {5: ((150, 108, 30), (40, 28, 8)), 4: ((104, 58, 150), (28, 14, 44))}  # S gold, A purple: top, bottom
LETTERS = {5: "S", 4: "A"}


def _console(w: int, h: int) -> Image.Image:
    """The console body: dark plastic with a faint grain, and a screw in each corner."""
    card = Image.new("RGBA", (w, h), z.BODY + (255,))
    grad = Image.linear_gradient("L").resize((w, h))
    card = Image.composite(Image.new("RGBA", (w, h), z.BODY_DARK + (255,)), card, grad)
    noise = Image.effect_noise((w // 2, h // 2), 18).resize((w, h)).point(lambda v: max(0, v - 128) // 6)
    card.alpha_composite(Image.merge("RGBA", (noise, noise, noise, noise)))
    for x, y in ((11, 11), (w - 11, 11), (11, h - 11), (w - 11, h - 11)):
        z._screw(card, x, y)
    return card


def _pilot(card: Image.Image, cx: float, cy: float, color) -> None:
    """A small round pilot lamp, lit."""
    draw = ImageDraw.Draw(card)
    draw.ellipse((cx - 9, cy - 9, cx + 9, cy + 9), fill=(4, 4, 7), outline=(50, 48, 64))
    glow = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((14, 14, 26, 26), fill=color + (255,))
    card.alpha_composite(glow.filter(ImageFilter.GaussianBlur(4)), (round(cx - 20), round(cy - 20)))
    draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=base._mix(color, (255, 255, 255), 0.3))


def _star_pic(hard: bool, lit: bool, size: int) -> Image.Image | None:
    """Deadly Assault's star from HoYoLAB (red in Adversity Mode), greyed out for a star not earned."""
    key = (hard, lit, size)
    if key not in _STAR_PICS:
        try:
            pic = Image.open(BADGES / ("zzz-da-star-hard.png" if hard else "zzz-da-star.png")).convert("RGBA")
        except OSError:
            _STAR_PICS[key] = None
            return None
        pic = pic.resize((size, size), Image.LANCZOS)
        if not lit:
            grey = ImageOps.grayscale(pic).point(lambda v: round(40 + v * 0.42))
            pic = Image.merge("RGBA", (grey, grey, grey, pic.getchannel("A")))
        _STAR_PICS[key] = pic
    return _STAR_PICS[key]


_STAR_PICS: dict = {}


def _sockets(card: Image.Image, cx: float, cy: float, lit: int, total: int = 3, r: int = 9, style: str = "") -> float:
    """Stars as a row of round lamps, the earned ones lit amber; Deadly Assault's as its own star badges ("da", or
    "da-hard" for Adversity Mode). Returns the row's width."""
    draw = ImageDraw.Draw(card)
    step = 2 * r + 6
    x = cx - (total * step - 6) / 2 + r
    for i in range(total):
        pic = _star_pic(style == "da-hard", i < lit, 2 * r + 4) if style else None
        if pic is not None:
            card.alpha_composite(pic, (round(x - pic.width / 2), round(cy - pic.height / 2)))
        else:
            draw.ellipse((x - r, cy - r, x + r, cy + r), fill=(4, 4, 7), outline=(50, 48, 64))
            if i < lit:
                draw.ellipse((x - r + 3, cy - r + 3, x + r - 3, cy + r - 3), fill=z.AMBER)
        x += step
    return total * step - 6


def _stars(value: str) -> tuple[int, int] | None:
    """'2/3' -> (2, 3)."""
    try:
        got, of = value.replace(" ", "").split("/")
        return int(got), int(of)
    except ValueError:
        return None


UNLABELLED = {"score", "time", "rating"}  # plain numbers, no printed label (Syphex's pick)
VALUE_COLOR = {"score": z.AMBER, "top": z.TEAL, "time": z.TEAL, "stars": z.AMBER}


def _readout_w(draw: ImageDraw.ImageDraw, label: str, value: str) -> int:
    if label.lower() == "rating":
        return 64
    shown = len(label) * 9 if label.lower() not in UNLABELLED else 0
    return round(max(draw.textlength(value, font=z.FONTS.read), shown) + 36)


@functools.lru_cache(maxsize=None)
def _badge(mode: str) -> Image.Image | None:
    """The mode's emblem from the game, BADGE_H tall, or None when there's none."""
    try:
        pic = Image.open(BADGES / f"zzz-{mode}.png").convert("RGBA")
    except OSError:
        return None
    return pic.resize((round(pic.width * BADGE_H / pic.height), BADGE_H), Image.LANCZOS)


def _readout(card: Image.Image, box, label: str, value: str, big: bool = False, foil: bool = False,
             stars_style: str = "") -> None:
    """A small screen with a printed label over the value (the rating on a dome lamp, stars as lamps). big: the
    taller readouts beside a stage's cartridge. foil: the value (or the rating lamp) in platinum foil."""
    sx0, sy0, sx1, sy1 = z._bezel(card, box, 10, 5)
    draw = ImageDraw.Draw(card)
    cx = (sx0 + sx1) / 2
    key = label.lower()
    if key in UNLABELLED or big:  # the readouts beside a stage show just their value
        mid = (sy0 + sy1) / 2
    else:
        z._silk(draw, (cx, sy0 + 14), label.upper(), centre=True)
        mid = (sy0 + 18 + sy1) / 2
    if key == "rating":
        _rating(card, value, cx, mid, 24 if big else 20, foil)
        return
    stars = _stars(value) if key == "stars" else None
    if stars:
        _sockets(card, cx, mid, *stars, r=(18 if big else 11) if stars_style else (13 if big else 9), style=stars_style)
        return
    font = z._rubik(30, 700) if big else z.FONTS.read
    if key in ("top", "adversity top"):  # coloured like the ranking badge: platinum foil for the top 1%, else gold
        foil = _percent(value) <= 1
    if foil:
        _foil_text(card, (cx, mid + 1), value, font, "mm")
        return
    color = SCORE_GOLD if key in ("top", "adversity top") else VALUE_COLOR.get(key, base.TEXT)
    draw.text((cx, mid + 1), value, font=font, fill=color, anchor="mm")


def _rating(card: Image.Image, letter: str, cx: float, cy: float, r: float, holo: bool = False) -> None:
    """A rating on a dome lamp (S+ printed on the glass), in platinum foil for a top-1% player."""
    z.dome_lamp(card, letter, cx, cy, r, holo)


BUTTON_FACE = {5: (z.AMBER, (14, 10, 22)), 4: ((168, 112, 236), (250, 246, 255)),  # S gold, A purple, B blue:
               3: ((84, 150, 236), (250, 246, 255))}  # face, text
BUTTON_GREY = ((70, 66, 86), (200, 196, 220))  # the rank not known
BUTTON_FONT = 12


def _button(card: Image.Image, box, parts: list[tuple[str, int | None]]) -> None:
    """A small TV push button split into halves, each coloured by its own rank whatever the number on it: the
    Mindscape ("M2") by the agent's, the W-Engine's ("W1") by the W-Engine's (gold S, purple A, blue B; grey when
    it isn't known), a dark seam between them."""
    k = z.SS
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    font = z._rubik(BUTTON_FONT * k, 800, True)
    layer = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    grad = Image.linear_gradient("L").resize((w * k, h * k))
    widths = [ImageDraw.Draw(layer).textlength(t, font=font) + 7 * k for t, _ in parts]
    scale = w * k / sum(widths)
    edges, x = [], 0.0
    for wd in widths:
        edges.append((round(x), round(x + wd * scale)))
        x += wd * scale
    for (a, b), (_, rarity) in zip(edges, parts):
        face, _ = BUTTON_FACE.get(rarity or 0, BUTTON_GREY)
        top, bottom = base._mix(face, (255, 255, 255), 0.3), base._mix(face, (0, 0, 0), 0.35)
        fill = Image.composite(Image.new("RGBA", grad.size, bottom + (255,)), Image.new("RGBA", grad.size, top + (255,)), grad)
        layer.paste(fill.crop((a, 0, b, h * k)), (a, 0))
    mask = Image.new("L", grad.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * k - 1, h * k - 1), 4 * k, fill=255)
    layer.putalpha(mask)
    d = ImageDraw.Draw(layer)
    for a, _ in edges[1:]:  # the seam
        d.line((a, 0, a, h * k), fill=(10, 8, 16, 255), width=k)
    d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), 4 * k, outline=(10, 8, 16, 255), width=k)
    for (a, b), (text, rarity) in zip(edges, parts):
        _, ink = BUTTON_FACE.get(rarity or 0, BUTTON_GREY)
        d.text(((a + b) / 2, h * k / 2 + k / 2), text, font=font, fill=ink + (255,), anchor="mm")
    card.alpha_composite(layer.resize((w, h), Image.LANCZOS), (x0, y0))


def _button_parts(member: Member) -> list[tuple[str, int | None]]:
    """The button's halves: ("M2", the agent's rank), then ("W1", the W-Engine's) when its copies are known."""
    parts = [(f"M{member.copies}", member.rarity)] if member.copies is not None else []
    if member.weapon_copies is not None:
        parts.append((f"W{member.weapon_copies}", member.weapon_rarity))
    return parts


def _monitor(card: Image.Image, member: Member, icon: Image.Image | None, x: int, y: int, w: int, h: int,
             button: bool = True) -> None:
    """An agent on a little CRT: the picture on glass tinted by rarity (gold S, purple A), scanlines, the level
    printed under it and the Mindscape and W-Engine on a push button split in two, each half by its own rank."""
    sx0, sy0, sx1, sy1 = z._bezel(card, (x, y, x + w, y + h), 9, 4, (10, 10, 18))
    gw, gh = sx1 - sx0, sy1 - sy0
    top, bottom = RARITY_GLASS.get(member.rarity, ((70, 66, 86), (20, 18, 28)))
    grad = Image.linear_gradient("L").resize((gw, gh))
    glass = Image.composite(Image.new("RGBA", (gw, gh), bottom + (255,)), Image.new("RGBA", (gw, gh), top + (255,)), grad)
    if icon is not None:
        glass.alpha_composite(rc._cover(icon, gw, gh, top=False))  # HoYoLAB's square agent picture, uncropped
    shade = Image.linear_gradient("L").resize((gw, 30)).point(lambda v: min(235, round(v * 1.6)))  # dark under the level
    strip = Image.new("RGBA", (gw, 30), (6, 6, 10, 255))
    strip.putalpha(shade)
    glass.alpha_composite(strip, (0, gh - 30))
    mask = Image.new("L", (gw, gh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, gw - 1, gh - 1), 5, fill=255)
    card.paste(glass, (sx0, sy0), mask)
    z._scanlines(card, (sx0, sy0, sx1, sy1), 34)
    draw = ImageDraw.Draw(card)
    if member.level:
        draw.text((sx0 + 6, sy1 - 9), "LV", font=z.FONTS.silk, fill=(196, 192, 214), anchor="ls")
        draw.text((sx0 + 23, sy1 - 8), str(member.level), font=z._rubik(14, 700), fill=base.TEXT, anchor="ls")
    parts = _button_parts(member) if button else []
    if parts:
        bw = round(sum(draw.textlength(t, font=z._rubik(BUTTON_FONT, 800, True)) + 7 for t, _ in parts)) + 2
        _button(card, (sx0 + 4, sy0 + 4, sx0 + 4 + bw, sy0 + 22), parts)


def _percent(value: str) -> float:
    """'0.85%' -> 0.85 (100 when it isn't a percentage)."""
    try:
        return float(value.strip().rstrip("%"))
    except ValueError:
        return 100.0


SCORE_GOLD, SCORE_PURPLE, SCORE_BLUE = (255, 204, 96), (200, 150, 255), (112, 176, 255)  # S, A, B
# Per mode: a team's score from which it shows in platinum foil, then gold, then purple (below: blue)
SCORE_TIERS = {"sd": (50000, 25000, 0), "da": (65000, 20000, 14000)}


def score_tier(mode: str, value: str) -> str:
    """'platinum', 'gold', 'purple' or 'blue' for a team's score in this mode (Syphex's thresholds)."""
    try:
        score = int(value.replace(",", ""))
    except ValueError:
        score = 0
    platinum, gold, purple = SCORE_TIERS.get(mode, SCORE_TIERS["sd"])
    return "platinum" if score >= platinum else "gold" if score >= gold else "purple" if score >= purple else "blue"


def _score_text(card: Image.Image, xy, value: str, font, mode: str) -> None:
    """A team's score in its tier's colour; platinum is the holographic foil of the top-ranking badge."""
    tier = score_tier(mode, value)
    if tier == "platinum":
        _foil_text(card, xy, value, font, "lm")
    else:
        fill = {"gold": SCORE_GOLD, "purple": SCORE_PURPLE, "blue": SCORE_BLUE}[tier]
        ImageDraw.Draw(card).text(xy, value, font=font, fill=fill, anchor="lm")


def _foil_text(card: Image.Image, xy, value: str, font, anchor: str) -> None:
    """Text in the holographic foil of the top-ranking badge."""
    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).text(xy, value, font=font, fill=255, anchor=anchor)
    box = mask.getbbox()
    if not box:
        return
    foil = record_icons._bands((box[2] - box[0], box[3] - box[1]), record_icons.HOLO, 35)
    card.paste(foil, box[:2], mask.crop(box))


def _chips(card: Image.Image, chips: list[tuple[str, str]], cx: float, cy: float, mode: str, stars_style: str = "") -> None:
    """A team's results in a row: the rating lamp, the stars as lamps, the score and time as printed readings."""
    draw = ImageDraw.Draw(card)
    f = z.FONTS
    parts = []  # (width, drawer)
    for kind, value in chips:
        if kind == "rating":
            continue  # the score's colour tells the rating
        if kind == "stars" and _stars(value):
            got, of = _stars(value)
            r = 11 if stars_style else 7  # the star badges bigger than the lamps
            w = of * (2 * r + 6) - 6
            parts.append((w, lambda x, got=got, of=of, w=w, r=r: _sockets(card, x + w / 2, cy, got, of, r, stars_style)))
        else:
            label = "" if kind in UNLABELLED else kind.upper()
            lw = sum(draw.textlength(ch, font=f.silk) for ch in label) + 2.4 * (len(label) - 1) + 8 if label else 0
            w = lw + draw.textlength(value, font=f.mid)
            color = VALUE_COLOR.get(kind, base.TEXT)

            def put(x, kind=kind, label=label, value=value, lw=lw, color=color):
                if label:
                    z._silk(draw, (x, cy + 4), label)
                if kind == "score":
                    _score_text(card, (x + lw, cy + 1), value, f.mid, mode)
                else:
                    draw.text((x + lw, cy + 1), value, font=f.mid, fill=color, anchor="lm")
            parts.append((w, put))
    pad, gap = 12, 10  # each result on its own dark see-through pill, so it reads on any boss picture
    total = sum(w + 2 * pad for w, _ in parts) + gap * (len(parts) - 1)
    x = cx - total / 2
    pill = Image.new("RGBA", card.size, (0, 0, 0, 0))
    pd = ImageDraw.Draw(pill)
    for w, _ in parts:
        pd.rounded_rectangle((x, cy - 15, x + w + 2 * pad, cy + 15), radius=15, fill=(8, 8, 14, 175), outline=(255, 255, 255, 28))
        x += w + 2 * pad + gap
    card.alpha_composite(pill)
    x = cx - total / 2
    for w, put in parts:
        put(x + pad)
        x += w + 2 * pad + gap


def _team_h(foes: int = 0) -> int:
    """A team's cartridge, foes tall for the boss's screen (0 for none, see _foes_h)."""
    return TEAM_H + (foes + 10 if foes else 0)


def _has_change(foe: Enemy) -> bool:
    return foe.change is not None and bool(foe.hp)


def _listed(team: Team) -> list[Enemy]:
    """Every kind of enemy in the battle's rows (Shiyu Defense), boss first."""
    return [e for w in team.waves for e in w.enemies]


def _rows_h(team: Team) -> int:
    rows = _listed(team)
    return ROWS_HEAD + ROW_H * len(rows) if rows else 0


def _foes_h(record: Record) -> int:
    """The boss's screen's height on this record's battles: 0 without bosses, a line taller when any boss has an HP
    change to show, taller still when a battle's every enemy has a row on it (every screen as tall, each showing only
    its own lines)."""
    foes = [e for t in record.teams for e in t.enemies]
    if not foes:
        return 0
    rows = max(map(_rows_h, record.teams), default=0)
    return max(FOE_H + (CHANGE_H if any(map(_has_change, foes)) else 0), 2 * ROWS_PAD + rows + ROWS_ART if rows else 0)


@functools.lru_cache(maxsize=1024)
def _has_glyph(font, ch: str) -> bool:
    def look(c):
        m = font.getmask(c)
        return m.size, bytes(m)
    return look(ch) != look("\U000F0000")


def _typeable(text: str, font) -> str:
    """The text with each letter the font lacks swapped for its plain one."""
    return "".join(ch if ch.isascii() or _has_glyph(font, ch) else
                   ("".join(c for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c)) or ch) for ch in text)


def _change(change: float, font) -> tuple[str, tuple]:
    """An HP change as the card writes it, and its colour: "+12.5%" green, "−8.0%" red, "±0%" grey."""
    if round(change, 1) == 0:
        return "±0%", SAME
    minus = "−" if _has_glyph(font, "−") else "-"
    return (f"+{change:,.1f}%", UP) if change > 0 else (f"{minus}{-change:,.1f}%", DOWN)


def _figure(pic: Image.Image, w: int, hh: int) -> Image.Image:
    """The boss's whole picture, scaled to fit w x hh with its shape kept: only its empty margins are left out."""
    pic = pic.convert("RGBA")
    if bbox := pic.getchannel("A").getbbox():
        pic = pic.crop(bbox)
    scale = min(w / pic.width, hh / pic.height)
    return pic.resize((max(1, round(pic.width * scale)), max(1, round(pic.height * scale))), Image.LANCZOS)


def _foe_art(pic: Image.Image, w: int, hh: int) -> Image.Image:
    """The boss's whole picture on a w x hh layer: as large as it fits, at most ART_FADE opaque, fading out towards
    its foot (where the text goes) and at its sides (the game's card pictures are cut off straight there)."""
    fig = _figure(pic, w, hh)
    layer = Image.new("RGBA", (w, hh), (0, 0, 0, 0))
    left = round((w - fig.width) / 2)
    layer.alpha_composite(fig, (left, hh - fig.height))
    fade = Image.linear_gradient("L").resize((w, hh)).point(lambda v: round(255 * ART_FADE * (1 - max(0, v - 120) / 200)))
    sides = Image.new("L", (w, hh), 0)
    edge = min(36, fig.width // 5)
    sides.paste(255, (left + edge, 0, left + fig.width - edge, hh))
    if edge > 1:  # clear at the picture's edge, full a little way in
        ramp = Image.new("L", (edge, 1))
        ramp.putdata([round(255 * i / (edge - 1)) for i in range(edge)])
        ramp = ramp.resize((edge, hh))
        sides.paste(ramp, (left, 0))
        sides.paste(ramp.transpose(Image.FLIP_LEFT_RIGHT), (left + fig.width - edge, 0))
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), ImageChops.multiply(fade, sides)))
    return layer


def _hp(foe: Enemy) -> str:
    return f"{foe.hp:,}" + (f" ×{foe.bars}" if foe.bars > 1 else "")


def _foe(card: Image.Image, foe: Enemy | None, pic: Image.Image | None, box) -> None:
    """The battle's boss on a dark screen: its whole picture, faded, and on a dark band over its foot its name, its
    level and HP, then (only when it has one) how much more or less HP it has than when it last came in this mode."""
    sx0, sy0, sx1, sy1 = z._bezel(card, box, 10, 5)
    w, hh = sx1 - sx0, sy1 - sy0
    mask = Image.new("L", (w, hh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, hh - 1), 6, fill=255)
    screen = Image.new("RGBA", (w, hh), (0, 0, 0, 0))
    if pic is not None:
        screen.alpha_composite(_foe_art(pic, w - 8, hh - 6), (4, 2))
    draw = ImageDraw.Draw(card)
    f = z.FONTS
    if foe is None:  # the game data doesn't know it, and HoYoLAB sent no picture
        z._silk(draw, ((sx0 + sx1) / 2, (sy0 + sy1) / 2 + 4), "BOSS NOT KNOWN YET", centre=True)
        return
    has_change = _has_change(foe)
    lines = (1 if foe.name else 0) + (1 if foe.level or foe.hp else 0) + (1 if has_change else 0)
    band = 16 + 28 * lines if lines else 0
    if band:  # the dark band the text sits on, rising softly out of the picture
        rise = 70
        ramp = Image.linear_gradient("L").resize((w, band + rise)).point(lambda v: round(min(1, v / 90) * 232))
        shade = Image.new("RGBA", (w, band + rise), (6, 6, 10, 255))
        shade.putalpha(ramp)
        screen.alpha_composite(shade, (0, hh - band - rise))
    screen.putalpha(ImageChops.multiply(screen.getchannel("A"), mask))
    card.alpha_composite(screen, (sx0, sy0))
    draw = ImageDraw.Draw(card)
    mid = (sx0 + sx1) / 2
    y = sy1 - band + 22
    if foe.name:
        font = z._rubik(19, 800)
        for size in (19, 17, 15):
            font = z._rubik(size, 800)
            if draw.textlength(foe.name.upper(), font=font) <= w - 20:
                break
        name = base._fit_text(draw, _typeable(foe.name.upper(), font), font, w - 20)
        draw.text((mid, y), name, font=font, fill=base.TEXT, anchor="mm")
        y += 28
    if foe.level or foe.hp:
        parts = []  # (label, value, colour)
        if foe.level:
            parts.append(("LV", str(foe.level), base.TEXT))
        if foe.hp:
            parts.append(("HP", _hp(foe), z.AMBER))
        label_w = lambda t: sum(draw.textlength(ch, font=f.silk) for ch in t) + 2.4 * (len(t) - 1)  # noqa: E731
        for size in (20, 18, 16):
            big = z._rubik(size, 700)
            widths = [label_w(a) + 6 + draw.textlength(b, font=big) for a, b, _ in parts]
            if sum(widths) + 18 * (len(parts) - 1) <= w - 16:
                break
        x = mid - (sum(widths) + 18 * (len(parts) - 1)) / 2
        for (label, value, colour), pw in zip(parts, widths):
            z._silk(draw, (x, y + 4), label)
            draw.text((x + label_w(label) + 6, y + 1), value, font=big, fill=colour, anchor="lm")
            x += pw + 18
        y += 28
    if has_change:  # "+12.5%  VS 30 OCT · V3.3"
        cf = z._rubik(16, 700)
        text, colour = _change(foe.change, cf)
        tw = draw.textlength(text, font=cf)
        vs = f"VS {foe.prev_season.upper()}" if foe.prev_season else ""
        vw = sum(draw.textlength(ch, font=f.silk) for ch in vs) + 2.4 * (len(vs) - 1) if vs else 0
        if vs and tw + 10 + vw > w - 16:
            vs, vw = "", 0
        x = mid - (tw + (10 + vw if vs else 0)) / 2
        draw.text((x, y), text, font=cf, fill=colour, anchor="lm")
        if vs:
            z._silk(draw, (x + tw + 10, y + 4), vs)


def _label_w(draw: ImageDraw.ImageDraw, text: str) -> float:
    """A silkscreen label's width (see z._silk)."""
    return sum(draw.textlength(ch, font=z.FONTS.silk) for ch in text) + 2.4 * (len(text) - 1) if text else 0


def _short(name: str) -> str:
    """A long name's own part: 'Miasmic Trooper - Shieldguard' -> 'Shieldguard'."""
    return name.rsplit(" - ", 1)[-1].strip() or name


def _backdrop(pic: Image.Image, w: int, hh: int, rows_top: int) -> Image.Image:
    """The boss behind the enemy rows: its whole picture as large as the screen holds it, at most BOSS_FADE opaque,
    fading further where the rows start and at its sides (the game's card pictures are cut off straight there)."""
    layer = _foe_art(pic, w, hh)
    edge = max(0, min(255, round(255 * rows_top / hh)))
    ramp = Image.linear_gradient("L").resize((w, hh)).point(
        lambda v: round(255 * BOSS_FADE / ART_FADE * (1 - 0.5 * max(0.0, min(1.0, (v - edge + 30) / 60)))))
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), ramp))
    return layer


def _portrait(card: Image.Image, foe: Enemy, pic: Image.Image | None, x: float, y: float) -> None:
    """An enemy's small portrait on a dark screen (the top of its card picture), its rim coloured by rank."""
    n, k = PORT, z.SS
    tile = Image.new("RGBA", (n, n), (10, 10, 18, 255))
    if pic is not None:
        tile.alpha_composite(rc._cover(_figure(pic, pic.width, pic.height), n, n, top=True))
    mask = Image.new("L", (n * k, n * k), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, n * k - 1, n * k - 1), 6 * k, fill=255)
    tile.putalpha(ImageChops.multiply(tile.getchannel("A"), mask.resize((n, n), Image.LANCZOS)))
    card.alpha_composite(tile, (round(x), round(y)))
    rim = Image.new("RGBA", (n * k, n * k), (0, 0, 0, 0))
    colour = RANK_COLOR.get(foe.rank, (70, 66, 86))
    ImageDraw.Draw(rim).rounded_rectangle((0, 0, n * k - 1, n * k - 1), 6 * k, outline=colour + (255,),
                                          width=(2 if foe.rank else 1) * k)
    card.alpha_composite(rim.resize((n, n), Image.LANCZOS), (round(x), round(y)))


def _enemy_row(card: Image.Image, foe: Enemy, pic: Image.Image | None, x0: float, x1: float, y: float) -> None:
    """One kind of enemy: its portrait, its name and HP on the first line, its rank under the name (and, for the
    boss, its HP change since it last came)."""
    _portrait(card, foe, pic, x0, y + (ROW_H - PORT) / 2)
    draw = ImageDraw.Draw(card)
    tx = x0 + PORT + 10
    change = _has_change(foe)
    two = bool(foe.rank or change)
    y1 = y + (15 if two else ROW_H / 2)
    y2 = y + 34
    nf = z._rubik(16, 700)
    value, hp_w, big = (_hp(foe) if foe.hp else ""), 0, nf
    name = _typeable(foe.name or "Unknown", nf)
    names = [name, _short(name)]
    room = 0
    for size in (16, 15, 14, 13):  # the HP's digits get smaller before the name is cut short
        big = z._rubik(size, 700)
        hp_w = _label_w(draw, "HP") + 5 + draw.textlength(value, font=big) if value else 0
        room = x1 - tx - hp_w - 12
        if any(draw.textlength(n, font=nf) <= room for n in names):
            break
    name = next((n for n in names if draw.textlength(n, font=nf) <= room), base._fit_text(draw, names[-1], nf, room))
    draw.text((tx, y1), name, font=nf, fill=base.TEXT, anchor="lm")
    if value:
        hx = x1 - hp_w
        z._silk(draw, (hx, y1 + 4), "HP")
        draw.text((hx + _label_w(draw, "HP") + 5, y1 + 1), value, font=big, fill=z.AMBER, anchor="lm")
    x = tx
    if foe.rank:
        z._silk(draw, (x, y2 + 4), foe.rank.upper(), RANK_COLOR[foe.rank])
        x += _label_w(draw, foe.rank.upper()) + 12
    if change:  # "+12.5%  VS 30 OCT · V3.3"
        cf = z._rubik(14, 700)
        text, colour = _change(foe.change, cf)
        tw = draw.textlength(text, font=cf)
        draw.text((x, y2 + 1), text, font=cf, fill=colour, anchor="lm")
        vs = f"VS {foe.prev_season.upper()}" if foe.prev_season else ""
        if vs and x + tw + 10 + _label_w(draw, vs) <= x1:
            z._silk(draw, (x + tw + 10, y2 + 4), vs)


def _enemy_rows(card: Image.Image, team: Team, images: dict, box) -> None:
    """A Shiyu Defense battle's every kind of enemy on the boss's screen: the boss's picture faded behind, and at the
    screen's foot "ENEMIES · 3 WAVES" over a row each (see _enemy_row), the boss's first."""
    sx0, sy0, sx1, sy1 = z._bezel(card, box, 10, 5)
    w, hh = sx1 - sx0, sy1 - sy0
    rows = _listed(team)
    top = hh - ROWS_PAD - _rows_h(team)  # where the rows start, on the screen
    screen = Image.new("RGBA", (w, hh), (0, 0, 0, 0))
    boss = next((e for e in team.enemies if e.art and e.art in images), None)
    if boss is not None:
        screen.alpha_composite(_backdrop(images[boss.art], w - 8, hh - 6, top), (4, 2))
    rise = 60  # a dark shade under the rows, rising softly out of the picture
    ramp = Image.linear_gradient("L").resize((w, hh - top + rise)).point(lambda v: round(min(1, v / 70) * 150))
    shade = Image.new("RGBA", ramp.size, (6, 6, 10, 255))
    shade.putalpha(ramp)
    screen.alpha_composite(shade, (0, top - rise))
    mask = Image.new("L", (w, hh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, hh - 1), 6, fill=255)
    screen.putalpha(ImageChops.multiply(screen.getchannel("A"), mask))
    card.alpha_composite(screen, (sx0, sy0))
    draw = ImageDraw.Draw(card)
    x0, x1 = sx0 + 14, sx1 - 14
    y = sy0 + top
    count = max((wv.waves for wv in team.waves), default=0)
    head = "ENEMIES" + (f" · {count} WAVE{'S' if count != 1 else ''}" if count else "")
    cy = y + ROWS_HEAD / 2
    z._silk(draw, (x0, cy + 4), head, z.TEAL)
    draw.line((x0 + _label_w(draw, head) + 12, cy, x1, cy), fill=(56, 54, 72), width=1)
    y += ROWS_HEAD
    for foe in rows:
        _enemy_row(card, foe, images.get(foe.icon or foe.art or ""), x0, x1, y)
        y += ROW_H


def _team(card: Image.Image, team: Team, images: dict, box, mode: str, stars_style: str = "", foes: int = 0) -> None:
    """A team as a cartridge: its name, its boss on a screen (foes tall, 0 for none), its agents (and Bangboo) on
    monitors under that, its results under them."""
    x0, y0, x1, y1 = box
    sx0, sy0, sx1, sy1 = z._bezel(card, box, 12, 5)
    art = images.get(team.art or "")
    if art is not None:
        rc._art(card, art, (sx0, sy0, sx1, sy1))
    draw = ImageDraw.Draw(card)
    room = sx1 - sx0 - 24
    draw.text((sx0 + 12, sy0 + LABEL_H / 2 + 1), base._fit_text(draw, team.label, z._rubik(17, 700), room),
              font=z._rubik(17, 700), fill=base.TEXT, anchor="lm")
    draw.line((sx0 + 8, sy0 + LABEL_H, sx1 - 8, sy0 + LABEL_H), fill=(44, 42, 58), width=1)
    top = sy0 + LABEL_H + 8
    if foes:
        foe = team.enemies[0] if team.enemies else None
        if _listed(team):  # Shiyu Defense: every enemy in a row, the boss behind them
            _enemy_rows(card, team, images, (sx0 + 6, top, sx1 - 6, top + foes))
        else:
            _foe(card, foe, images.get(foe.art or "") if foe else None, (sx0 + 6, top, sx1 - 6, top + foes))
        top += foes + 10
    members = team.members[:4]
    row = len(members) * MON_W + max(0, len(members) - 1) * MON_GAP + (MON_GAP + BANGBOO if team.bangboo else 0)
    x = round((sx0 + sx1 - row) / 2)
    for m in members:
        _monitor(card, m, images.get(m.icon_url or ""), x, top, MON_W, MON_H)
        x += MON_W + MON_GAP
    if team.bangboo:  # smaller, on the same bottom line
        b = team.bangboo
        _monitor(card, b, images.get(b.icon_url or ""), x, top + MON_H - BANGBOO, BANGBOO, BANGBOO, button=False)
    if team.chips:
        _chips(card, team.chips, (sx0 + sx1) / 2, sy1 - CHIPS_H / 2 - 2, mode, stars_style)


def _stage_line(card: Image.Image, text: str, y: float, x0: float, x1: float, color) -> None:
    draw = ImageDraw.Draw(card)
    w = sum(draw.textlength(ch, font=z.FONTS.silk) for ch in text) + 2.4 * (len(text) - 1)
    mid = (x0 + x1) / 2
    z._silk(draw, (mid, y + 4), text, color, centre=True)
    draw.line((x0, y, mid - w / 2 - 14, y), fill=base._mix(color, z.BODY, 0.55), width=1)
    draw.line((mid + w / 2 + 14, y, x1, y), fill=base._mix(color, z.BODY, 0.55), width=1)


def _rows(record: Record) -> list[tuple[str, list[Team]]]:
    return rc._rows(record)


def _section_h(record: Record) -> int:
    if record.empty or not record.teams:
        return HEAD + 50
    rows = _rows(record)
    th = _team_h(_foes_h(record))
    return HEAD + sum(th + GAP + (STAGE_H if head else 0) for head, _ in rows) - GAP + INNER


def draw_records(uid: str, records: list[Record], images: dict[str, Image.Image], nickname: str | None = None) -> bytes:
    base.FONTS = base.FONTS or base.Fonts()
    z.FONTS = z.FONTS or z.Fonts()
    f = z.FONTS
    top = PAD + 84 + GAP
    height = top + sum(_section_h(r) + GAP for r in records) - GAP + PAD
    card = _console(W, height)

    # the header: a nameplate across the top
    sx0, sy0, sx1, sy1 = z._bezel(card, (PAD, PAD, W - PAD, PAD + 84), 12, 5)
    draw = ImageDraw.Draw(card)
    draw.text((sx0 + 18, sy0 + 34), "BATTLE RECORDS", font=z._rubik(32, 800), fill=base.TEXT, anchor="ls")
    z._silk(draw, (sx0 + 20, sy0 + 58), "ZENLESS ZONE ZERO" + (f"  ·  {nickname.upper()}" if nickname else ""))
    server = base.server_name("zzz", uid)
    draw.text((sx1 - 16, sy0 + 58), f"{server + ' · ' if server else ''}UID {uid}", font=f.tiny, fill=z.SILK, anchor="rs")

    y = top
    for record in records:
        h = _section_h(record)
        color = MODE_LAMP.get(record.mode, z.AMBER)
        z._bezel(card, (PAD, y, W - PAD, y + h), 14, 0, z.BODY_DARK)
        draw = ImageDraw.Draw(card)
        tx = PAD + 44  # where the title starts: after the mode's emblem from the game, else a pilot lamp
        if (badge := _badge(record.mode)) is not None:
            card.alpha_composite(badge, (PAD + INNER, y + 44 - BADGE_H // 2))
            tx = PAD + INNER + badge.width + 12
        else:
            _pilot(card, PAD + 26, y + 34, color)
        draw.text((tx, y + 44), record.title.upper(), font=z._rubik(28, 800), fill=base.TEXT, anchor="ls")
        if record.season:
            z._silk(draw, (tx + 2, y + 68), base._fit_text(draw, record.season.upper(), f.silk, 520))
        right = W - PAD - INNER
        top1 = any(label.lower() == "top" and _percent(value) <= 1 for label, value in record.headline)
        for label, value in reversed(record.headline):
            w = _readout_w(draw, label, value)
            _readout(card, (right - w, y + 14, right, y + 74), label, value, foil=top1 and label.lower() in ("score", "rating"))
            right -= w + 10
        if record.empty or not record.teams:
            draw = ImageDraw.Draw(card)
            draw.text((PAD + INNER + 8, y + HEAD + 18), record.empty or "Nothing to show.", font=f.small, fill=z.SILK, anchor="lm")
            y += h + GAP
            continue
        by = y + HEAD
        foes = _foes_h(record)
        th = _team_h(foes)
        inset = max(30, (th - SIDE_H) // 2)  # the readouts beside a stage, centred on its cartridge
        col_w = (W - 2 * PAD - 2 * INNER - 2 * GAP) // 3
        for head, row in _rows(record):
            style = ("da-hard" if "adversity" in (head or "").lower() else "da") if record.mode == "da" else ""
            if head:
                _stage_line(card, head.upper(), by + STAGE_H / 2 - 4, PAD + INNER, W - PAD - INNER, color)
                by += STAGE_H
            row_w = len(row) * col_w + (len(row) - 1) * GAP
            bx = (W - row_w) // 2
            for team in row:
                if team.plight:
                    rc._shimmer(card, (bx, by, bx + col_w, by + th))
                _team(card, team, images, (bx, by, bx + col_w, by + th), record.mode, style, foes)
                edge = bx - 2 * GAP
                for label, value in reversed(team.left):
                    _readout(card, (edge - SIDE_W, by + inset, edge, by + th - inset), label, value, True, stars_style=style)
                    edge -= SIDE_W + 12
                edge = bx + col_w + 2 * GAP
                for label, value in team.right:
                    _readout(card, (edge, by + inset, edge + SIDE_W, by + th - inset), label, value, True, stars_style=style)
                    edge += SIDE_W + 12
                bx += col_w + GAP
            by += th + GAP
        y += h + GAP

    out = io.BytesIO()
    card.convert("RGB").save(out, "PNG", compress_level=3)
    return out.getvalue()
