# Brewed to Perfection: A Sleepy Owl Barista's First Latte Art

[![make.fun bounty](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db?ref=xmc7n7gx)
[![rank](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/Richkys1/sleepy-owl-barista/rank.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db?ref=xmc7n7gx)
[![reward](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/Richkys1/sleepy-owl-barista/reward.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db?ref=xmc7n7gx)

![preview](preview.png)

First shift, sunrise through the cafe window, and the little owl is already
losing to sleep: one eye shut, lashes down, Zzz drifting off her head while
she yawns through the pour. The steamed milk lands anyway — and the latte
heart comes out hilariously crooked, one fat lobe and one shrivelled one,
tilted like it is nodding off too. A stray blob of milk has escaped onto
the coffee for good measure.

## Run

```sh
python3 -P -s main.py
# writes /output/entry.png (1024x1024)
python3 -P -s main.py preview.png   # optional explicit path
```

`main.py` uses only the Python standard library — no Pillow, no network, no
randomness. It draws the scene with scanline fills (ellipses, polygons,
Bezier strokes) on a 2048x2048 buffer, box-downsamples to 1024x1024 for
clean edges, and encodes the PNG by hand with `zlib` and `struct`. The
crooked heart is a parametric heart curve with one lobe deliberately
inflated and the other shrunk, then tilted. Every run writes identical
bytes; `preview.png` in this repo is exactly what the program produces.

## Layout

- `main.py` — the whole entry: rasterizer, scene, PNG writer
- `preview.png` — deterministic output of `main.py`
- `.makefun/owner.json` — payout wallet

---

<sub>Entered on [make.fun](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db?ref=xmc7n7gx)</sub>
