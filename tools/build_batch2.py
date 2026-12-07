"""Append Batch 2 (30 days: Dec 8, 2026 - Jan 6, 2027) to content_queue.json.
- Preserves all existing published/queued posts untouched.
- 3 static posts/day + 3 Reels/day = 180 new posts.
- Uses only unused explicit German Shepherd photos & new explicit German Shepherd videos.
"""
import datetime as dt
import io
import itertools
import json
import os
import random
import re
import sys
import urllib.request
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "content"))
from batch2_30 import STATIC_B2, HUMOR_B2, FACTS_B2, TIPS_B2  # noqa: E402

ET = ZoneInfo("America/New_York")
START_DATE = dt.date(2026, 12, 8)
DAYS = 30
FONT = os.path.join(ROOT, "assets", "Anton-Regular.ttf")
UA = {"User-Agent": "Mozilla/5.0 (german-shepherd-publisher)"}
FOLLOW = "Follow @germanshepherdco for daily German Shepherd content 🐾"
SLOT_OF = ["morning", "afternoon", "evening"]

WEEKDAY = {"morning": (7, 30), "reel1": (10, 30), "afternoon": (13, 0), "reel2": (16, 30), "evening": (19, 30), "reel3": (21, 30)}
WEEKEND = {"morning": (9, 0), "reel1": (11, 30), "afternoon": (13, 30), "reel2": (17, 0), "evening": (19, 30), "reel3": (21, 30)}

queue_path = os.path.join(ROOT, "content_queue.json")
existing = json.load(open(queue_path, encoding="utf-8"))

# Remove any earlier Batch 2 draft if re-running
existing = [i for i in existing if not str(i.get("image_path", "")).startswith("content_assets/b2_") and dt.date.fromisoformat(i["date_str"]) < START_DATE]

used_photos = set()
used_videos = set()
for it in existing:
    px = it.get("pexels") or {}
    if px.get("kind") == "photo":
        used_photos.add(px["id"])
    src = it.get("source") or {}
    if src.get("kind") == "photo":
        used_photos.add(src["id"])
    elif src.get("kind") == "video":
        used_videos.add(src["id"])

photos = [p for p in json.load(open(os.path.join(ROOT, "content", "photo_pool.json"), encoding="utf-8"))
          if "german shepherd" in p["alt"].lower() and p["id"] not in used_photos]
random.Random(20261208).shuffle(photos)

gsd_videos = [v for v in json.load(open(os.path.join(ROOT, "content", "video_pool_batch2.json"), encoding="utf-8"))
              if v.get("is_gsd") and v["id"] not in used_videos]

tags = json.load(open(os.path.join(ROOT, "content", "hashtag_bank.json"), encoding="utf-8"))["clusters"]
counter = itertools.count(1)

PREFS = [
    (r"SNOW|COLD|WINTER|WHITE|SOLSTICE|FROST|ICE", r"snow|white|winter|frost|cold"),
    (r"PUPPY|TEETH|LANDSHARK|8 WEEKS", r"puppy"),
    (r"SLEEP|NAP|BED|COUCH|SOFA", r"sleep|lying|resting|laying|couch|bed"),
    (r"WALK|LEASH|TRAIL|HIKE|ADVENTURE|NIGHT", r"walk|sunrise|sunset|golden|path|trail|forest"),
    (r"TREE|CHRISTMAS|HOLIDAY|GIFT|SANTA|FIRE", r"christmas|tree|holiday|indoor|living|home"),
    (r"CAR|RIDE|ROAD|BACKSEAT", r"car|window|vehicle"),
    (r"CHILD|KID|LITTLE ONES", r"child|boy|girl|baby|kid"),
    (r"SENIOR|GREY|FROSTED", r"senior|old"),
]


def pick_photo(label):
    pref = next((rx for pat, rx in PREFS if re.search(pat, label.upper())), None)
    puppy_ok = bool(pref and "puppy" in pref)
    pools = []
    if pref:
        pools.append([p for p in photos if re.search(pref, p["alt"].lower())])
    pools.append([p for p in photos if puppy_ok or "puppy" not in p["alt"].lower()])
    pools.append(photos)
    for pool in pools:
        for p in pool:
            if p["id"] not in used_photos:
                used_photos.add(p["id"])
                return p
    raise RuntimeError("Ran out of unused German Shepherd photos!")


def download(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90).read()


def wrap_lines(draw, text, font, max_w):
    lines, cur = [], ""
    for w in text.split():
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=font) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _cover(im, W, H):
    s = max(W / im.width, H / im.height)
    r = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x, y = (r.width - W) // 2, int((r.height - H) * 0.35)
    return r.crop((x, y, x + W, y + H))


def render_static(photo, overlay, out_path):
    W, H = 1080, 1350
    im = Image.open(io.BytesIO(download(photo["src"]))).convert("RGB")
    if im.width / im.height >= 1.15:
        bg = _cover(im, W, H).filter(ImageFilter.GaussianBlur(28))
        bg = Image.blend(bg, Image.new("RGB", (W, H), "black"), 0.2)
        fg = im.resize((W, int(im.height * W / im.width)), Image.LANCZOS)
        bg.paste(fg, (0, (H - fg.height) // 2 + 60))
        canvas = bg
    else:
        canvas = _cover(im, W, H)
    shade = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(shade)
    for y in range(520):
        gd.line([(0, y), (W, y)], fill=int(190 * (1 - y / 520)))
    for y in range(H - 170, H):
        gd.line([(0, y), (W, y)], fill=int(170 * (y - (H - 170)) / 170))
    canvas = Image.composite(Image.new("RGB", (W, H), "black"), canvas, shade)
    d = ImageDraw.Draw(canvas)
    size = 96
    while True:
        f = ImageFont.truetype(FONT, size)
        lines = wrap_lines(d, overlay.upper(), f, W - 150)
        if len(lines) <= 4 or size <= 56:
            break
        size -= 6
    y = 80
    for ln in lines:
        w = d.textlength(ln, font=f)
        d.text(((W - w) / 2, y), ln, font=f, fill="white", stroke_width=6, stroke_fill="black")
        y += int(size * 1.12)
    bf = ImageFont.truetype(FONT, 34)
    brand = "GERMAN SHEPHERD CO"
    d.text(((W - d.textlength(brand, font=bf)) / 2, H - 70), brand, font=bf, fill=(255, 216, 77), stroke_width=3, stroke_fill="black")
    canvas.save(out_path, quality=84, optimize=True)


def hashtags(cluster_names, n, offset):
    seen, out = set(), []
    for name in cluster_names:
        for t in tags[name]:
            if t not in seen:
                seen.add(t)
                out.append(t)
    return " ".join(out[(offset + i) % len(out)] for i in range(n))


def static_cluster(title, slot):
    t = title.upper()
    if slot == "morning":
        return ["viral_memes"]
    if slot == "afternoon":
        if re.search(r"K9|LOYAL|PROTECT|GUARD|HERO|TEAM|COURAGE", t):
            return ["working_dog_heritage", "emotional_tributes"]
        return ["emotional_tributes"]
    if re.search(r"PHOTO|ROLL CALL|PACK|EARS|TOY|WINTER|CHRISTMAS|NEW YEAR", t):
        return ["viral_memes", "radar_ears_and_puppy"]
    return ["working_dog_heritage", "viral_memes"]


def item_base(d, slot):
    hh, mm = (WEEKEND if d.weekday() >= 5 else WEEKDAY)[slot]
    ts = int(dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=ET).timestamp())
    u = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
    label = dt.datetime(d.year, d.month, d.day, hh, mm).strftime("%I:%M %p").lstrip("0") + " ET"
    return {
        "day": (d - dt.date(2026, 10, 22)).days + 1,
        "date_str": d.isoformat(),
        "slot": slot,
        "time_est": label,
        "utc_hour": u.hour,
        "utc_minute": u.minute,
        "platforms": ["facebook", "instagram"],
        "timestamp_unix": ts,
        "status": "ready",
    }


def make_static(d, si, tup, off):
    overlay, body, title, pillar = tup
    slot = SLOT_OF[si]
    photo = pick_photo(overlay + " " + title)
    fname = f"b2_{next(counter):03d}_{d.strftime('%m%d')}_{slot}.jpg"
    out_file = os.path.join(ROOT, "content_assets", fname)
    render_static(photo, overlay, out_file)
    it = item_base(d, slot)
    it.update({
        "type": "image",
        "content_type": pillar,
        "title": title,
        "image_path": "content_assets/" + fname,
        "caption": body + "\n\n" + hashtags(static_cluster(title, slot), 5, off + si),
        "pexels": {"kind": "photo", "id": photo["id"], "photographer": photo["photographer"]},
    })
    return it


def make_reel(d, ri, kind, tup, vi):
    hook, payoff, body = tup
    slot = ("reel1", "reel2", "reel3")[ri]
    if kind == "humor" and vi[0] < len(gsd_videos):
        v = gsd_videos[vi[0]]
        vi[0] += 1
        src = {"kind": "video", "id": v["id"], "photographer": v["photographer"]}
    else:
        p = pick_photo(hook + " " + payoff)
        src = {"kind": "photo", "id": p["id"], "photographer": p["photographer"]}
    cluster = ["viral_memes"] if kind == "humor" else ["working_dog_heritage", "viral_memes"]
    it = item_base(d, slot)
    it.update({
        "type": "reel",
        "content_type": "reel_" + kind,
        "title": hook.title(),
        "hook": hook,
        "payoff": payoff,
        "source": src,
        "duration": 12,
        "caption": body + "\n\n" + FOLLOW + "\n\n" + hashtags(cluster, 5, d.toordinal() + ri),
    })
    return it


new_items = []
vi = [0]
for n in range(DAYS):
    d = START_DATE + dt.timedelta(days=n)
    for si in range(3):
        it = make_static(d, si, STATIC_B2[n * 3 + si], n)
        new_items.append(it)
    kinds = [("humor", HUMOR_B2[n]), ("fact", FACTS_B2[n]), ("tip", TIPS_B2[n])]
    random.Random(d.toordinal()).shuffle(kinds)
    for ri, (kind, tup) in enumerate(kinds):
        new_items.append(make_reel(d, ri, kind, tup, vi))
    if (n + 1) % 5 == 0:
        print(f"Rendered day {n + 1}/{DAYS} ({d.isoformat()})", flush=True)

merged = sorted(existing + new_items, key=lambda i: i["timestamp_unix"])
with open(queue_path, "w", encoding="utf-8") as f:
    json.dump(merged, f, indent=2, ensure_ascii=False)

print(f"Done! Added {len(new_items)} items (static={sum(1 for i in new_items if i['type']=='image')}, reels={sum(1 for i in new_items if i['type']=='reel')}, videos={vi[0]}). Total queue={len(merged)}.")
