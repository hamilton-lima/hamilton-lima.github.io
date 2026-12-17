# goals
- have a single local file that pulls data from questie, it would be better to copy the questie files itself and parse it in memory to serve the application
- have a visualizer that would be a minimap of both continents as a heatmap with the number of quests starting on that continent.
- on the top a horizontal dial for the level to filter and a button for all levels
- under the map a table with all the quests, with a link to wowhead, when clicking on a region on the map it should filter by that region only
- the result should be an html page that I will serve under hamilton.lima.com


## Research
Found several, and they differ a lot in what they're good for. Ranked for a visualizer:

1. gBlaku/wow-forever-kb — fastest start. JSON, CSV, and SQLite served as static files on GitHub Pages with CORS and no API key, at https://gblaku.github.io/wow-forever-kb/ — endpoints include api/quests.json/.csv, api/items.json, api/item_sources.json, and a wow_forever.db. Quests carry level, pick-up level, faction, zone, quest giver and rewards; the SQLite file is ~22 MB and it's rebuilt daily by a GitHub Action. CORS + no key means a browser-only visualizer can fetch it directly with no backend. Downside: no map coordinates, and the repo states no license of its own, though its sources are Questie's Forever DB (GPLv3) and the vmangos world DB (GPLv2). github

2. foreverfraddons/forever-db — the richest, and what you want if the visualizer is a map. It has real positions: spw for spawn world coordinates per map, spm for map spots on a 0–1000 uiMap scale, spz with all Forever map positions, quest-specific exploration and objective spots in qx, and player objective-progress points in qsp; umaa gives UI map bounds and taxi the flight masters. The quest table itself is thin (title, level, minLevel) with the detail spread across joined tables — qg/qe givers and enders, rew/qrw rewards, qx race/class masks, prerequisites, objectives and flags. Ships as a master forever.json release asset, also gzipped, rebuilt twice daily at 07:17 and 19:17 UTC. Merged data is GPL-3.0 — fine, but it's copyleft, so plan accordingly if you ship this. github

3. Questie/QuestieDB — the canonical upstream. Quests, NPCs, items and objects for Classic Era through Forever, with baked artifacts as compressed CBOR column blocks. Both repos above are downstream of it. More work to parse (it's addon-shaped — TOC metadata read at runtime), but it's the source of truth for Forever-only content and NPC spawn tables. github