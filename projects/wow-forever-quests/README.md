# WoW Forever — Quest Map

A single static page: a heatmap of where quests start on Kalimdor and the Eastern Kingdoms,
a level dial, a faction toggle and a quest table linking to Wowhead.

- `build.py` downloads the Forever database straight from
  [Questie/QuestieDB](https://github.com/Questie/QuestieDB) (quest, NPC and object Lua files,
  zone bounds), parses it in memory and writes `quests.json`. It also traces the map itself:
  every NPC and object spawn is rasterised into a 40-yard land/zone grid per continent,
  so coastlines and zone borders line up exactly with the quest positions. Python 3 standard library only.
- `index.html` loads `quests.json` and draws everything client-side. No dependencies.

```
python3 build.py              # refresh quests.json
python3 -m http.server 8765   # preview at http://localhost:8765
```

To publish, copy `index.html` and `quests.json` into the same folder of the site,
e.g. `static/wow-forever-quests/` → https://hamiltonlima.com/wow-forever-quests/.

Sources (all fetched by `build.py`, also listed at the bottom of the page):
- Quests, NPCs, objects, zones: Questie/QuestieDB WoW Forever database (GPL-3.0).
- Zone level ranges: hostile creature levels from the same NPC data (5th–95th percentile).
- Fishing skill per zone: the [Classic Fishing Companion](https://github.com/DigitalPenguin1/ClassicFishingCompanion)
  addon's `Forever/FishingGuide.lua` (GPL-3.0): skill to fish there and skill at which nothing escapes.

The level dial picks a centre level and shows quests from 3 below to 3 above it. Quest positions are the quest giver's first spawn; item-started
quests and dungeon/raid/battleground quests have no position and appear as chips under the map.
