import hashlib
import os
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR)))
OUTPUT_DIR = DATA_DIR / "generated"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOGO_FILE = BASE_DIR / "assets" / "logo_omtogel.png"

SHIO = ["TIKUS", "KERBAU", "HARIMAU", "KELINCI", "NAGA", "ULAR", "KUDA", "KAMBING", "MONYET", "AYAM", "ANJING", "BABI"]
HARI_ID = {"Monday":"SENIN", "Tuesday":"SELASA", "Wednesday":"RABU", "Thursday":"KAMIS", "Friday":"JUMAT", "Saturday":"SABTU", "Sunday":"MINGGU"}
BULAN_ID = ["", "JANUARI", "FEBRUARI", "MARET", "APRIL", "MEI", "JUNI", "JULI", "AGUSTUS", "SEPTEMBER", "OKTOBER", "NOVEMBER", "DESEMBER"]

# Template V7: tipografi lokal dan layout angka berbasis grid.
BG = (8, 10, 14)
PANEL = (18, 21, 27)
WHITE = (247, 247, 244)
GOLD = (235, 196, 116)
GOLD_BRIGHT = (255, 226, 157)
MUTED = (174, 179, 189)
POSTER_VERSION = "V7-PREMIUM-GRID"
FONT_DIR = BASE_DIR / "assets" / "fonts"


def seeded_rng(pasaran, result_dt):
    seed_src = f"OMTOGEL|{pasaran.upper()}|{result_dt.date().isoformat()}"
    seed = int(hashlib.sha256(seed_src.encode("utf-8")).hexdigest()[:16], 16)
    return random.Random(seed)


def unique_combos(rng, digits, length, count):
    combos = []
    seen = set()
    max_space = len(digits) ** length
    if count > max_space:
        raise ValueError("Jumlah kombinasi yang diminta melebihi ruang kombinasi.")
    while len(combos) < count:
        value = "".join(rng.choice(digits) for _ in range(length))
        if value not in seen:
            seen.add(value)
            combos.append(value)
    return combos


def validate_prediction_data(data):
    bbfs = data["bbfs"]
    ai = data["ai"]
    if len(bbfs) != 7 or len(set(bbfs)) != 7 or not bbfs.isdigit():
        raise ValueError("BBFS generator tidak valid.")
    if len(ai) != 4 or len(set(ai)) != 4 or not set(ai).issubset(set(bbfs)):
        raise ValueError("AI generator tidak valid.")

    checks = [("d4", 4, 4), ("d3", 3, 7), ("d2", 2, 10)]
    for key, length, count in checks:
        values = data[key].split(" - ")
        if len(values) != count or len(set(values)) != count:
            raise ValueError(f"{key.upper()} generator tidak valid/duplikat.")
        if any(len(v) != length or not v.isdigit() or not set(v).issubset(set(bbfs)) for v in values):
            raise ValueError(f"{key.upper()} memiliki angka di luar BBFS.")

    cm = data["cm"].split(".")
    if len(cm) != 3 or len(set(cm)) != 3 or any(len(v) != 2 or not v.isdigit() or not set(v).issubset(set(bbfs)) for v in cm):
        raise ValueError("CM generator tidak valid.")

    twins = [x.strip() for x in data["twin"].split("&")]
    if len(twins) != 2 or len(set(twins)) != 2 or any(len(v) != 2 or v[0] != v[1] or v[0] not in bbfs for v in twins):
        raise ValueError("TWIN generator tidak valid.")
    if data["hot"] not in bbfs:
        raise ValueError("ANGKA PANAS harus berasal dari BBFS.")
    return True


def generate_prediction_data(pasaran, result_dt):
    rng = seeded_rng(pasaran, result_dt)
    bbfs_digits = rng.sample(list("0123456789"), 7)
    ai_digits = rng.sample(bbfs_digits, 4)
    cb_digits = rng.sample(ai_digits, 2)
    cm_pairs = unique_combos(rng, bbfs_digits, 2, 3)
    twins = rng.sample([f"{d}{d}" for d in bbfs_digits], 2)

    data = {
        "pasaran": pasaran.upper(),
        "result_dt": result_dt,
        "bbfs": "".join(bbfs_digits),
        "ai": "".join(ai_digits),
        "cb": f"{cb_digits[0]} & {cb_digits[1]}",
        "cm": ".".join(cm_pairs),
        "d4": " - ".join(unique_combos(rng, bbfs_digits, 4, 4)),
        "d3": " - ".join(unique_combos(rng, bbfs_digits, 3, 7)),
        "d2": " - ".join(unique_combos(rng, bbfs_digits, 2, 10)),
        "shio": rng.choice(SHIO),
        "twin": " & ".join(twins),
        "hot": rng.choice(bbfs_digits),
    }
    validate_prediction_data(data)
    return data


_FONT_CACHE = {}


def font(size, style="bold"):
    """Bundled font files: consistent in local tests and Railway."""
    size = max(8, int(size))
    key = (size, style)
    if key not in _FONT_CACHE:
        names = {
            "bold": "Inter_700Bold.ttf",
            "regular": "Inter_400Regular.ttf",
            "number": "BarlowCondensed_700Bold.ttf",
        }
        _FONT_CACHE[key] = ImageFont.truetype(str(FONT_DIR / names[style]), size)
    return _FONT_CACHE[key]


def fit_font(draw, text, box, size, style="bold", padding=0):
    x1, y1, x2, y2 = box
    for n in range(size, 7, -1):
        f = font(n, style)
        l, t, r, b = draw.textbbox((0, 0), str(text), font=f)
        if r-l <= x2-x1-2*padding and b-t <= y2-y1-2*padding:
            return f
    raise ValueError(f"Text does not fit: {text!r}")


def centered(draw, box, text, size, fill=WHITE, style="bold", padding=4):
    f = fit_font(draw, text, box, size, style, padding)
    l, t, r, b = draw.textbbox((0, 0), str(text), font=f)
    x1, y1, x2, y2 = box
    draw.text(((x1+x2-r-l)/2, (y1+y2-b-t)/2), str(text), font=f, fill=fill)


def panel(draw, box, fill=PANEL, outline=(78, 67, 48), radius=19):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=2)


def value_card(draw, box, label, value, value_size=76, highlight=False):
    x1, y1, x2, y2 = box
    panel(draw, box, (35, 29, 19) if highlight else PANEL,
          (189, 147, 66) if highlight else (65, 60, 49))
    centered(draw, (x1+8, y1+12, x2-8, y1+49), label, 25, GOLD, padding=1)
    draw.line((x1+22, y1+56, x2-22, y1+56), fill=(77, 65, 44), width=1)
    centered(draw, (x1+11, y1+58, x2-11, y2-10), value, value_size,
             GOLD_BRIGHT if highlight else WHITE, "number")


def number_row(draw, top, label, values, rows=1):
    height = 130 if rows == 1 else 190
    bottom = top + height
    panel(draw, (36, top, 1044, bottom))
    # Warm metallic label block, drawn with rounded corners.
    label_box = (49, top+12, 188, bottom-12)
    draw.rounded_rectangle(label_box, radius=13, fill=(226, 182, 86))
    centered(draw, label_box, label, 42, (22, 17, 9), "number")
    values = values.split(" - ")
    cols = (len(values)+rows-1)//rows
    left, right, gap = 202, 1031, 8
    row_gap = 8
    tile_h = (height-24-row_gap*(rows-1))//rows
    for idx, val in enumerate(values):
        row, col = divmod(idx, cols)
        x1 = left + (right-left+gap)*col//cols
        x2 = left + (right-left+gap)*(col+1)//cols-gap
        y1 = top+12+row*(tile_h+row_gap)
        y2 = y1+tile_h
        panel(draw, (x1, y1, x2, y2), (11, 14, 19), (47, 51, 57), 12)
        centered(draw, (x1+3, y1+3, x2-3, y2-3), val,
                 70 if cols == 4 else 59, WHITE, "number", padding=3)


def create_poster(data):
    """Render dynamic 1080 x 1350 artwork; no network or system fonts required."""
    validate_prediction_data(data)
    if not LOGO_FILE.exists():
        raise FileNotFoundError(f"Logo OMTOGEL tidak ditemukan: {LOGO_FILE}")

    W, H = 1080, 1350
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # Muted charcoal base, with a warm metallic glow near the title.
    for y in range(H):
        g = max(0, 1-y/500)
        draw.line((0, y, W, y), fill=(int(8+13*g), int(10+8*g), int(14+3*g)))
    draw.rounded_rectangle((15, 15, W-16, H-16), radius=29,
                           outline=(96, 76, 42), width=2)
    # Gold corner treatment, kept outside the text zones.
    for x, dx in ((26, 1), (W-26, -1)):
        for y, dy in ((26, 1), (H-26, -1)):
            draw.line((x, y+dy*80, x, y, x+dx*80, y),
                      fill=GOLD, width=3)
            draw.line((x+dx*12, y+dy*65, x+dx*12, y+dy*12, x+dx*65, y+dy*12),
                      fill=(104, 80, 37), width=1)

    # Original user-provided transparent brand mark.
    with Image.open(LOGO_FILE) as src:
        logo = src.convert("RGBA")
        bbox = logo.getchannel("A").getbbox()
        if bbox:
            logo = logo.crop(bbox)
        logo.thumbnail((630, 104), Image.Resampling.LANCZOS)
        img.paste(logo, ((W-logo.width)//2, 29+(104-logo.height)//2), logo)

    # Market is the primary heading; subtitle and date sit on the same axis.
    draw.line((60, 162, 300, 162), fill=(103, 81, 43), width=2)
    draw.line((780, 162, 1020, 162), fill=(103, 81, 43), width=2)
    centered(draw, (305, 139, 775, 185), "PREDIKSI TOGEL", 31, GOLD)
    centered(draw, (45, 191, 1035, 288), data["pasaran"], 92, WHITE, "number", 3)
    dt = data["result_dt"]
    date_text = f"{HARI_ID[dt.strftime('%A')]}, {dt.day:02d} {BULAN_ID[dt.month]} {dt.year}"
    panel(draw, (217, 303, 863, 357), (33, 27, 18), (124, 98, 48), 27)
    centered(draw, (232, 307, 848, 353), date_text, 28, GOLD_BRIGHT)

    # Variable widths give 7-digit BBFS and CM breathing room.
    x = 36
    for label, key, w, size in (
        ("BBFS", "bbfs", 310, 64), ("AI", "ai", 198, 76),
        ("CB", "cb", 190, 72), ("CM", "cm", 280, 59),
    ):
        value_card(draw, (x, 383, x+w, 548), label, data[key], size)
        x += w+10

    number_row(draw, 563, "4D BB", data["d4"])
    number_row(draw, 706, "3D BB", data["d3"])
    number_row(draw, 849, "2D BB", data["d2"], rows=2)

    # Bottom row: shared hierarchy, no extra ornament competing with values.
    value_card(draw, (36, 1054, 390, 1205), "SHIO", data["shio"], 66)
    value_card(draw, (400, 1054, 720, 1205), "TWIN", data["twin"], 70)
    value_card(draw, (730, 1054, 1044, 1205), "ANGKA PANAS", data["hot"], 81, True)

    # Compact footer; accurately discloses that the generator uses random numbers.
    draw.line((54, 1222, 1026, 1222), fill=(115, 89, 44), width=2)
    centered(draw, (60, 1234, 1020, 1282), "CARI DI GOOGLE: OMTOGEL", 35, GOLD_BRIGHT)
    centered(draw, (65, 1290, 1015, 1322), "Kombinasi acak • bukan jaminan hasil", 22, MUTED, "regular")

    safe_market = "".join(c if c.isalnum() else "_" for c in data["pasaran"]).strip("_")
    out = OUTPUT_DIR / f"prediksi_{dt.date().isoformat()}_{safe_market}_{POSTER_VERSION}.png"
    # Unique same-directory temporary file avoids races and preserves atomic writes.
    import tempfile
    fd, name = tempfile.mkstemp(prefix=".poster-", suffix=".png", dir=OUTPUT_DIR)
    os.close(fd)
    try:
        img.save(name, "PNG", optimize=True)
        os.replace(name, out)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    return out
