#!/usr/bin/env python3
"""Build quests.json for the WoW Forever quest map.

Downloads the Forever database files straight from Questie/QuestieDB on GitHub,
parses the Lua tables in memory and writes one compact JSON file next to
index.html. Standard library only:

    python3 build.py                 # fetch from GitHub
    python3 build.py --cache DIR     # also keep/reuse the raw files in DIR

Data: Questie/QuestieDB, GPL-3.0 (https://github.com/Questie/QuestieDB).
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone

REPO = "Questie/QuestieDB"
RAW = f"https://raw.githubusercontent.com/{REPO}/HEAD/"
# Fishing skill per zone comes from the Classic Fishing Companion addon's WoW Forever guide
# (GPL-3.0): Zone("Name", continent, skill to fish, skill for no escapes, ...).
FISHING_ADDON = "https://github.com/DigitalPenguin1/ClassicFishingCompanion"
FISHING_FILE = "https://raw.githubusercontent.com/DigitalPenguin1/ClassicFishingCompanion/HEAD/Forever/FishingGuide.lua"
FILES = {
    "quest": "data/Forever/foreverQuestDB.lua",
    "npc": "data/Forever/foreverNpcDB.lua",
    "object": "data/Forever/foreverObjectDB.lua",
    "conversion": "data/Forever/conversion.json",  # zone bounds (world coords)
    "zones": "src/corrections/enum/zones.lua",  # zone id -> symbol
    "parents": "support/Forever/Zones/subZoneToParentZone.lua",
    "fishing": FISHING_FILE,
}
CONTINENTS = {0: "Eastern Kingdoms", 1: "Kalimdor"}
ALLIANCE_RACES = 77  # human, dwarf, night elf, gnome
HORDE_RACES = 178  # orc, undead, tauren, troll
# Starting-area subzones Questie keeps as their own area; fold them into the zone.
EXTRA_PARENTS = {24: 12, 132: 1, 154: 85, 188: 141, 220: 215, 221: 215, 363: 14}
EXTRA_PARENTS[19] = 1977  # old Zul'Gurub area id -> the instance
EXTRA_NAMES = {1517: "Uldaman", 1717: "Razorfen Kraul", 1977: "Zul'Gurub", 2159: "Onyxia's Lair",
               3428: "Temple of Ahn'Qiraj", 3429: "Ruins of Ahn'Qiraj"}


def fetch(path, cache):
    url = path if path.startswith("https://") else RAW + path
    local = os.path.join(cache, os.path.basename(path)) if cache else None
    if local and os.path.exists(local):
        with open(local, encoding="utf-8") as f:
            return f.read()
    print(f"  fetching {path}", file=sys.stderr)
    with urllib.request.urlopen(url, timeout=120) as r:
        text = r.read().decode("utf-8")
    if local:
        os.makedirs(cache, exist_ok=True)
        with open(local, "w", encoding="utf-8") as f:
            f.write(text)
    return text


# --- minimal Lua table-literal parser ------------------------------------

TOKEN = re.compile(
    r"""\s*(?:
      (?P<num>-?(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+))
    | (?P<str>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')
    | (?P<word>nil|true|false)
    | (?P<punct>[{}\[\]=,;])
    | (?P<comment>--[^\n]*)
    )""",
    re.X,
)
ESCAPES = {"n": "\n", "t": "\t", "\\": "\\", '"': '"', "'": "'"}


def tokenize(src):
    pos, end = 0, len(src)
    while pos < end:
        m = TOKEN.match(src, pos)
        if not m:
            if src[pos:].strip() == "":
                return
            raise ValueError(f"unexpected Lua at {pos}: {src[pos:pos + 40]!r}")
        pos = m.end()
        kind = m.lastgroup
        if kind == "comment":
            continue
        val = m.group(kind)
        if kind == "num":
            val = int(val, 16) if val.lower().startswith(("0x", "-0x")) else (
                float(val) if any(c in val for c in ".eE") else int(val))
        elif kind == "str":
            val = re.sub(r"\\(.)", lambda e: ESCAPES.get(e.group(1), e.group(1)), val[1:-1])
        elif kind == "word":
            val = {"nil": None, "true": True, "false": False}[val]
        yield kind, val


def parse_lua_table(src):
    """Parse a Lua table literal into dict (keyed) or list (positional)."""
    tokens = list(tokenize(src))
    i = 0

    def value():
        nonlocal i
        kind, val = tokens[i]
        if kind == "punct" and val == "{":
            return table()
        i += 1
        return val

    def table():
        nonlocal i
        i += 1  # {
        items, pos = {}, 1
        while not (tokens[i][0] == "punct" and tokens[i][1] == "}"):
            if tokens[i] == ("punct", "["):
                i += 1
                key = value()
                i += 2  # ] =
                items[key] = value()
            else:
                items[pos] = value()
                pos += 1
            if tokens[i][0] == "punct" and tokens[i][1] in ",;":
                i += 1
        i += 1  # }
        # purely positional -> list (Lua 1-based; nil holes kept as None)
        if items and all(isinstance(k, int) for k in items) and pos > 1 and len(items) == pos - 1:
            return [items[k] for k in range(1, pos)]
        return items

    return value()


def lua_block(text, var):
    """Extract the `[[return {...}]]` string assigned to `var`."""
    m = re.search(re.escape(var) + r"\s*=\s*\[\[return\s*(\{.*?\})\s*\]\]", text, re.S)
    if not m:
        raise ValueError(f"{var} not found")
    return parse_lua_table(m.group(1))


def field(row, n):
    """1-based Lua field, None when missing."""
    if isinstance(row, list):
        return row[n - 1] if len(row) >= n else None
    return row.get(n)


# --- build ----------------------------------------------------------------

def zone_names(zones_lua):
    names = {}
    for sym, zid in re.findall(r"^\s*([A-Z0-9_]+)\s*=\s*(\d+)\s*,", zones_lua, re.M):
        zid = int(zid)
        if zid not in names:
            names[zid] = sym.replace("_", " ").title().replace("'S ", "'s ")
    return names


def faction(mask):
    if not mask:
        return "B"
    a, h = bool(mask & ALLIANCE_RACES), bool(mask & HORDE_RACES)
    return "B" if a == h else ("A" if a else "H")




def fishing_by_name(lua):
    """{zone name: [min skill, no-escape skill]} from the addon's Zone(...) rows."""
    rows = re.findall(r'Zone\(\s*"((?:[^"\\]|\\.)*)"\s*,\s*\w+\s*,\s*(\d+)\s*,\s*(\d+)', lua)
    return {name.replace("\\'", "'"): [int(lo), int(hi)] for name, lo, hi in rows}


MIN_MOBS = 30  # spawns needed before a zone gets a creature level range


def pct(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, int(p * len(values)))]


def zone_levels(npcs):
    """Zone level range from hostile, normal-rank creatures spawned there
    (5th-95th percentile of their mid level, weighted by spawn count, capped at 20 a creature)."""
    levels = {}
    for e in npcs.values():
        spawns = field(e, 7)
        if not isinstance(spawns, dict) or field(e, 13) or (field(e, 6) or 0) != 0:
            continue
        lo, hi = field(e, 4) or 0, field(e, 5) or 0
        if lo <= 0:
            continue
        for z, pts in spawns.items():
            levels.setdefault(z, []).extend([(lo + hi) / 2] * min(len(pts or []), 20))
    return {z: [round(pct(v, .05)), round(pct(v, .95))] for z, v in levels.items() if len(v) >= MIN_MOBS}


CELL = 40  # yards per terrain grid cell
REACH = 6  # cells a spawn "grows" land around it (closes gaps between spawns)
SHRINK = 4  # cells eroded back from the coast afterwards


def terrain(points, zone_ids):
    """Rasterise spawn points into a land/zone grid for one continent.

    points: [(sx, sy, zone)] in screen-world coords (sx = -worldY, sy = -worldX).
    Land = cells within REACH of a spawn, then eroded by SHRINK (a morphological
    closing that fills gaps between spawns without bloating the coast). Each land
    cell takes the zone of the nearest spawn cell (BFS Voronoi).
    Returns a dict with origin, size and the grid run-length encoded row-major as
    "index:count" pairs, index 0 = water, i = zone_ids[i-1].
    """
    from collections import Counter, deque
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    pad = (REACH + 2) * CELL
    x0, y0 = min(xs) - pad, min(ys) - pad
    w = int((max(xs) + pad - x0) // CELL) + 1
    h = int((max(ys) + pad - y0) // CELL) + 1
    index = {z: i + 1 for i, z in enumerate(zone_ids)}
    votes = {}
    for sx, sy, z in points:
        c = int((sy - y0) // CELL) * w + int((sx - x0) // CELL)
        votes.setdefault(c, Counter())[index[z]] += 1

    n = w * h
    label = [0] * n
    dist = [-1] * n
    q = deque()
    for c, v in votes.items():
        label[c] = v.most_common(1)[0][0]
        dist[c] = 0
        q.append(c)
    nbrs = (-1, 1, -w, w, -w - 1, -w + 1, w - 1, w + 1)
    while q:  # grow land + zone labels outwards (8-neighbour BFS)
        c = q.popleft()
        d = dist[c] + 1
        if d > REACH:
            continue
        cx = c % w
        for o in nbrs:
            nc = c + o
            if nc < 0 or nc >= n or abs(nc % w - cx) > 1 or dist[nc] != -1:
                continue
            dist[nc] = d
            label[nc] = label[c]
            q.append(nc)

    # erode: distance from water into land; drop the outer SHRINK rings
    wd = [-1] * n
    for c in range(n):
        if label[c] == 0:
            wd[c] = 0
            q.append(c)
    while q:
        c = q.popleft()
        d = wd[c] + 1
        if d > SHRINK:
            continue
        cx = c % w
        for o in nbrs:
            nc = c + o
            if 0 <= nc < n and abs(nc % w - cx) <= 1 and wd[nc] == -1:
                wd[nc] = d
                q.append(nc)
    for c in range(n):
        if 0 < wd[c] <= SHRINK and c not in votes:
            label[c] = 0

    runs, prev, count = [], label[0], 0
    for v in label:
        if v == prev:
            count += 1
        else:
            runs.append(f"{prev}:{count}" if count > 1 else str(prev))
            prev, count = v, 1
    runs.append(f"{prev}:{count}" if count > 1 else str(prev))
    return {"x0": round(x0), "y0": round(y0), "cell": CELL, "w": w, "h": h,
            "zones": zone_ids, "rle": ",".join(runs)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", help="directory to keep/reuse the raw Questie files")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "quests.json"))
    args = ap.parse_args()

    raw = {k: fetch(p, args.cache) for k, p in FILES.items()}
    print("parsing…", file=sys.stderr)
    quests = lua_block(raw["quest"], "QuestieDB.questData")
    npcs = lua_block(raw["npc"], "QuestieDB.npcData")
    objects = lua_block(raw["object"], "QuestieDB.objectData")
    parents = lua_block(raw["parents"], "ZoneDB.private.subZoneToParentZoneOverride")
    conversion = json.loads(raw["conversion"])
    parents.update(EXTRA_PARENTS)
    names = zone_names(raw["zones"])
    names.update(EXTRA_NAMES)

    # Zones with known world bounds (map 0 = Eastern Kingdoms, 1 = Kalimdor).
    zones = {}
    for t in conversion["geometry"]["transforms"]:
        if t["map_id"] in CONTINENTS and t.get("area_id"):
            b = t["target_bounds"]
            zones[t["area_id"]] = {"name": t["target_name"], "c": t["map_id"],
                                   "b": [round(b[k], 1) for k in ("left", "right", "top", "bottom")]}
    # New Forever maps (Riverglades, Zephras Isle, ...) ship without bounds:
    # their quests are kept and listed as zones without a map position.

    def parent_zone(z):
        seen = set()
        while z not in zones and z in parents and z not in seen:
            seen.add(z)
            z = parents[z]
        return z

    def to_world(zone, x, y):
        l, r, t, b = zones[zone]["b"]
        return round(l + (r - l) * x / 100, 1), round(t + (b - t) * y / 100, 1)  # (worldY, worldX)

    def spawn_of(entity, spawn_field):
        """First usable (zone, x, y) of an NPC/object: prefers zones with bounds."""
        spawns = field(entity, spawn_field) if entity else None
        if not isinstance(spawns, dict):
            return None
        best = None
        for z, pts in spawns.items():
            pts = [p for p in (pts or []) if isinstance(p, list) and len(p) == 2 and p[0] >= 0]
            if not pts:
                continue
            if z in zones:
                return z, pts[0][0], pts[0][1]
            best = best or (parent_zone(z), None, None)
        return best

    out, used_zones = [], set()
    for qid, q in sorted(quests.items()):
        name = field(q, 1)
        if not name:
            continue
        started = field(q, 2) or []
        creatures = field(started, 1) or []
        objs = field(started, 2) or []
        items = field(started, 3) or []
        loc = None
        for c in creatures:
            loc = spawn_of(npcs.get(c), 7)
            if loc and loc[1] is not None:
                break
        if not (loc and loc[1] is not None):
            for o in objs:
                l2 = spawn_of(objects.get(o), 4)
                if l2 and (l2[1] is not None or not loc):
                    loc = l2
                    if l2[1] is not None:
                        break
        zone_sort = field(q, 17) or 0
        if not loc and zone_sort > 0:
            loc = (parent_zone(zone_sort), None, None)
        zone = parent_zone(loc[0]) if loc else (parent_zone(zone_sort) if zone_sort > 0 else 0)
        wy = wx = None
        if loc and loc[1] is not None and zone in zones:
            wy, wx = to_world(zone, loc[1], loc[2])
        level = field(q, 5) or 0
        req = field(q, 4) or 0
        if level <= 0:
            level = req
        starter = "npc" if creatures else "object" if objs else "item" if items else ""
        repeatable = bool((field(q, 24) or 0) & 1)
        used_zones.add(zone)
        out.append([qid, name, level, req, faction(field(q, 6)), zone, wy, wx, starter, int(repeatable)])

    zone_out = {}
    for z in sorted(used_zones):
        if z in zones:
            zone_out[z] = zones[z]
        else:
            zone_out[z] = {"name": names.get(z, "Unknown" if z == 0 else f"Zone {z}"), "c": None, "b": None}

    # Terrain: every NPC and object spawn traces where land is, per zone.
    print("tracing terrain…", file=sys.stderr)
    spawn_pts = {c: [] for c in CONTINENTS}
    for table, spawn_field in ((npcs, 7), (objects, 4)):
        for entity in table.values():
            spawns = field(entity, spawn_field)
            if not isinstance(spawns, dict):
                continue
            for z, pts in spawns.items():
                if z not in zones:
                    continue
                for p in pts or []:
                    if isinstance(p, list) and len(p) == 2 and 0 <= p[0] <= 100 and 0 <= p[1] <= 100:
                        wy, wx = to_world(z, p[0], p[1])
                        spawn_pts[zones[z]["c"]].append((-wy, -wx, z))
    maps = {}
    for c, pts in spawn_pts.items():
        ids = sorted({p[2] for p in pts})
        maps[str(c)] = terrain(pts, ids)
        for z in ids:
            zone_out.setdefault(z, zones[z])

    levels = zone_levels(npcs)
    fishing = fishing_by_name(raw["fishing"])
    norm = lambda n: re.sub(r"[^a-z]", "", n.lower())
    fish_norm = {norm(k): v for k, v in fishing.items()}
    matched = set()
    for z, info in zone_out.items():
        if z in levels:
            info["lv"] = levels[z]
        f = fish_norm.get(norm(info["name"]))
        if f:
            info["fish"] = f
            matched.add(norm(info["name"]))
    unmatched = sorted(k for k in fishing if norm(k) not in matched)
    if unmatched:
        print(f"  fishing rows with no quest zone (skipped): {', '.join(unmatched)}", file=sys.stderr)

    data = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "source": f"https://github.com/{REPO}",
        "fishingSource": FISHING_ADDON,
        "fields": ["id", "name", "level", "reqLevel", "faction", "zone", "worldY", "worldX", "starter", "repeatable"],
        "continents": {str(k): v for k, v in CONTINENTS.items()},
        "zones": {str(k): v for k, v in zone_out.items()},
        "maps": maps,
        "quests": out,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    placed = sum(1 for r in out if r[6] is not None)
    print(f"wrote {args.out}: {len(out)} quests ({placed} on the map), "
          f"{len(zone_out)} zones, {os.path.getsize(args.out) // 1024} KiB", file=sys.stderr)


if __name__ == "__main__":
    main()
