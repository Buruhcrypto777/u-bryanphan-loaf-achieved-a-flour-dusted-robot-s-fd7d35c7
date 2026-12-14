# Loaf Achieved — He Lost to the Flour, He Won the Loaf

[![make.fun bounty](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7.svg)](https://make.fun/bounty/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)
[![make.fun rank](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/Buruhcrypto777/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/rank.svg)](https://make.fun/bounty/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)
[![make.fun reward](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/Buruhcrypto777/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/reward.svg)](https://make.fun/bounty/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)

A tiny mint-and-teal kitchen robot stands on the tabletop in a coral apron,
absolutely covered in flour — cap of it on his head, smears and a handprint
across the apron, dust on his cheeks and shoes — and hoists his first
sourdough overhead on a tilted wooden board. One amber eye is wide and
hopeful; the other is squeezed shut in a proud squint. The loaf is the
punchline: a big golden boule with a tall dome on the left that sags,
slumps and droops over the board's low right edge, one fold away from
sliding off entirely, while steam curls and pride sparkles rise around it.
Behind him, the tipped flour sack and its spill tell you how the morning
went; a sunlit window, a jar shelf and a little stove with a round fire
window keep the kitchen warm and uncluttered so the robot and his loaf own
the frame.

## How it is made

`main.py` is a self-contained Python 3.13 program using only the standard
library — no Pillow, no numpy, no assets. It carries its own little
rasterizer: signed-distance ellipses, rounded rectangles and capsules with
anti-aliased edges, scanline polygons, thick arcs for the squint, grin and
crust scoring, alpha blending, soft layered shading from an upper-left
light, and seeded speckle for flour dust, baked crust and drifting motes.
The scene is painted back to front — kitchen, sack, robot, board, loaf,
hands, atmosphere — into an RGB buffer, which is then encoded as a PNG by
hand with `zlib` and `struct`.

Everything is deterministic: the only randomness comes from a fixed seed,
so every run produces a byte-identical image.

## Running

```sh
python3 main.py            # writes /output/entry.png
OUTPUT_DIR=out python3 main.py   # writes out/entry.png
```

The output is a single 1024×1024 PNG, well under 1 MiB.
