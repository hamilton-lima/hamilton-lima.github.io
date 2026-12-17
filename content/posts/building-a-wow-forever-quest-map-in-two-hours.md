---
title: "Building a WoW Forever Quest Map in Two Hours"
date: 2026-12-17
draft: false
tags: ["ai", "claude", "games", "world-of-warcraft", "monologue"]
description: "I couldn't find what quest to do next in World of Warcraft: Forever, so I built a quest map with Claude in about two hours. A short monologue about the process."
---

[![The WoW Forever quest map, northern Kalimdor and the Eastern Kingdoms: a red circle on each zone sized by its number of quests, with zone levels and fishing skill under each name](/images/2026/wow-forever-quest-map.jpg)](/wow-forever-quests/)

I play World of Warcraft since 2006, and I'm really excited with this new release for [forever](https://worldofwarcraft.blizzard.com/en-us/news/24302093). I'm enjoying it, having fun, playing it, really like what they did with [Riverglade](https://www.wowhead.com/forever/zone=16591/riverglades) but I was struggling just to find, okay, what quest to do next.

And then I thought to myself, well, why don't I just build something just to help me, because [Worldhead](https://www.wowhead.com/forever) was not helping, some other things were not helping, I couldn't find the add-on that would help. I said, you know what, let me build it.

And then I built, yeah, [the link is here](/wow-forever-quests/), you can see it, just pretty happy with the result. But I want to just talk a little bit about the the process of building, because it took like an hour or two hours to do it.

At the end of the day, just what I did is ask a lot of goals, say, hey, I I I did some research and there is some [add-ons that have the data for quests](https://github.com/Questie/Questie).

And I want to build a visualizer. I want something just I can see the quests by level and by zones, and I got something, got very generic, boring user interface.

And I say, okay, yeah, I don't like that. Then I say, okay, well, just just build me you know 10 different options.

Search for some map frameworks for visualization options, and bring me something different, bring me many options, and also bring me options for the page itself, because the original version it looks very boring and and common, I want to see some unique and different design. And then [Claude](https://claude.com/claude-code) just took a couple minutes, not much, and brought me you know several options.

I'll put [the link here](/wow-forever-quests/design-options/).

And then I choose one and I mix and match a little bit of one, a little bit another one, and just say, hey, do the updates and by the way this the level selection want to be arranged because sometimes you can just play some levels up, some levels down, and other tricks was just like, hey, don't don't need just to paginate the data because we we have the data on in the page already. It would take just a couple milliseconds to load everything, so just remove pagination, and that's it.

And then I asked just to add to a folder under my [Hugo page](https://gohugo.io/), and put links back to the page, link in the page, back to these, and that that was it. That was the adventure, that was then I got this all built, and a couple a couple minutes I give or take two hours total, all the tricks, and publishing, and that's it.
