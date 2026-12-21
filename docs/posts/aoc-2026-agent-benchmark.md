---
date: 2026-12-21
image: assets/aoc-2026-og-light.jpg
tags:
  - AI
---

# Advent of Code 2026 agent benchmark

I let AI coding agents loose on Advent of Code 2026 to see which combination of harness, model, and effort level does best.
Spoiler: they are all very good, and the cheap options are usually enough.

<!-- more -->

![Advent of Code 2026 agent benchmark overview](/assets/aoc-2026-og-light.jpg#only-light){: .rounded }
![Advent of Code 2026 agent benchmark overview](/assets/aoc-2026-og-dark.jpg#only-dark){: .rounded }

## The test

- 12 days of puzzles, scored per part.
- 4 harnesses (Claude Code, Codex, Copilot CLI, and [FreeHand](https://github.com/microsoft/FreeHand)), 13 models (including 2 local Qwen models running through Ollama), and 2 effort levels.
- That makes 48 contestants and 576 runs.
- [[orca]] helped greatly in orchestrating all the agents, via a hub and contestant model with a workspace per contestant.

## The conclusion

- 97.6% of puzzle parts were solved on the first try, and 36 of 48 contestants never missed a part.
- Bigger models and higher effort mostly just cost more: high effort roughly doubled the cost and was needed in only 7 of 506 cases.
- The winner was Luna 6 on low effort in Codex, for a total cost of EUR 0.10 to solve all the puzzles.
- Provider harnesses used 2.7x to 3.8x the tokens of the lean FreeHand harness for the same model and effort.
- Local models work, but they are slow, and the models I tested (`qwen4:35b-a3b-nvfp4` and `qwen3.8:27b`) were not on the same level as the cheapest frontier models.

![Podium of the best contestants](/assets/aoc-2026-podium-light.jpg#only-light){: .rounded }
![Podium of the best contestants](/assets/aoc-2026-podium-dark.jpg#only-dark){: .rounded }

## Read more

I tracked every benchmark run in the [aoc-2026 repo](https://github.com/RamsesKools/aoc-2026).
I also built a results site at [https://aoc-2026-agent-benchmark.ramseskools.nl/](https://aoc-2026-agent-benchmark.ramseskools.nl/) to dig into the full numbers per contestant, day, and model.
