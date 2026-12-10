# CollagePoster

**Turn a handful of street photos and a neighbourhood name into a monochrome halftone collage poster.**

CollagePoster cuts landmarks, signs and vehicles out of your photos and locks them into one dense, asymmetric collage. It then prints the whole thing as a coarse round-dot halftone, softens the base with torn paper, and sets the place name in big, motion-blurred type. You get a 1080 × 1920 (Instagram Story) poster background, both on white and with a transparent background, ready for you to add your own overlays.

<table>
  <tr>
    <th>Input: 6 photos + “SoHo”</th>
    <th>Output: <code>soho_white_bg.png</code></th>
  </tr>
  <tr>
    <td><img src="docs/soho-inputs.jpg" alt="Six street photos of SoHo used as input" width="420"></td>
    <td><img src="examples/soho/out/soho_white_bg.png" alt="Generated SoHo halftone collage poster" width="270"></td>
  </tr>
</table>

## What you get

Each run produces two PNGs at 1080 × 1920 px, 144 PPI:

| File | What it is |
| --- | --- |
| `<name>_white_bg.png` | The poster flattened on pure white. |
| `<name>_transparent.png` | The same poster with a transparent background, to drop onto any colour or photo. |

Every poster follows the same look:

- **Strictly black and white.** No colour anywhere.
- **One tight collage.** A hero building, a few supporting structures and some sticker-like details (signs, lamps, signals), cut with hard scissor edges and stretched, flipped or rotated so they lock together.
- **Bold halftone.** Large round dots over a soft, mid-gray image.
- **Torn-paper wash.** A scanned torn-paper strip softens the bottom of the collage.
- **Display title.** The place name in Libre Franklin Black with a 29° motion blur and a gritty print texture, adapted to the name's length: short names go big and distorted, long ones shrink, multi-word ones split.
- **Fixed caption.** A tiny, crisp `© 2026 - 3361. All rights reserved` line in Inter ExtraLight.
- **Room for overlays.** A calm, empty band at the bottom is always kept free.

## How it works

The work is split between an AI art director and a deterministic renderer:

1. **Art direction (Claude).** [Claude Code](https://claude.com/claude-code) looks at your photos and decides what to cut out, which piece is the hero, and how the pieces overlap. It also chooses where the title goes. All of that is written to a small `plan.json`.
2. **Rendering (Python).** `scripts/render.py` turns the plan into pixels. It enforces the hard rules itself: margins, dot size, no colour, and the wash coverage cap.
3. **QA.** `scripts/qa.py` checks the result against a checklist and builds a preview sheet so you can check it by eye.

You can use it the easy way, through Claude Code, or write the `plan.json` yourself.

## Requirements

- Python 3.10 or newer
- The packages in `requirements.txt`: Pillow, NumPy, OpenCV and SciPy

```bash
git clone https://github.com/isYeyee/CollagePoster.git
cd CollagePoster
pip install -r requirements.txt
```

Fonts are bundled in `assets/fonts/`, so you don't need to install anything else.

## Quick start: render the example

The repository ships a finished plan for the SoHo sample photos in `samples/`:

```bash
python scripts/render.py examples/soho/plan.json
python scripts/qa.py examples/soho/out/soho_manifest.json
```

The posters land in `examples/soho/out/`. `soho_qa_preview.png` shows the poster over white, black, colour and a checkerboard, with close-ups of the halftone, title and caption.

## Make your own poster with Claude Code

This repository is a [Claude Code skill](https://docs.claude.com/en/docs/claude-code/skills). `SKILL.md` holds the full design spec and the step-by-step workflow Claude follows.

1. Make the skill available to Claude Code. Either clone the repository into your personal skills folder:

   ```bash
   git clone https://github.com/isYeyee/CollagePoster.git ~/.claude/skills/halftone-collage-poster
   ```

   or open Claude Code inside the cloned repository.
2. Ask for a poster, for example:

   > Make a halftone collage poster for "Williamsburg" from the photos in `~/Pictures/williamsburg/`.

3. Claude surveys the photos, writes a `plan.json`, renders it, runs QA, and iterates until the checks pass. Then it reports both PNG paths.

For the best results, give it 4–7 photos with at least one distinctive building, plus some vehicles, signs or street furniture.

## Make your own poster by hand

You can also drive the renderer yourself:

1. **Grid your photos** to read off cut-out coordinates (0–1, top-left origin):

   ```bash
   python scripts/grid_preview.py path/to/photos/*.jpg --out work/grids
   ```

2. **Write a `plan.json`.** Copy `examples/soho/plan.json` and edit it:
   - the photos
   - the cut-out polygons
   - each piece's position, size, rotation and stacking order
   - the title and the wash

   Every field is documented in `SKILL.md`, Part B, step 3.
3. **Check your cut-outs**, then render and QA:

   ```bash
   python scripts/grid_preview.py --plan my/plan.json --out work/cuts
   python scripts/render.py my/plan.json
   python scripts/qa.py my/out/<slug>_manifest.json
   ```

`render.py` refuses plans that break a hard rule (for example, too few cut-outs) and says why. `qa.py` exits with an error if any automated check fails.

## Repository layout

```
.
├── README.md              # You are here
├── SKILL.md               # Full spec + workflow, read by Claude Code
├── requirements.txt
├── scripts/
│   ├── render.py          # plan.json → white_bg.png + transparent.png + manifest
│   ├── qa.py              # Checklist + visual preview sheet
│   ├── grid_preview.py    # Gridded photo previews for authoring cut-outs
│   └── hcollage/          # The renderer (cut-outs, layout, halftone, washes, type)
├── assets/
│   ├── fonts/             # Libre Franklin and Inter (SIL Open Font License)
│   └── wash/              # Torn-paper scans used for the washes
├── references/            # Reference posters and design notes (see references/INDEX.md)
├── samples/               # Sample photos
├── examples/soho/         # A worked example: plan + outputs
└── docs/                  # Images for this README
```

## Customising

- **Wash textures:** drop more torn-paper scans (PNG, paper on transparency) into `assets/wash/`. They're picked up automatically.
- **Look and limits:** dot size, gray range, margins, wash opacity and coverage, and so on live in `scripts/hcollage/constants.py`. Changing them changes the house style, so update `SKILL.md` to match.

## Roadmap

- **Phase 1 (now):** a reusable Claude Code skill.
- **Phase 2:** a standalone generator (CLI or web app) built on the same spec.

## Credits

- [**Libre Franklin**](https://github.com/googlefonts/Libre-Franklin) (© The Libre Franklin Project Authors) and [**Inter**](https://github.com/rsms/inter) (© The Inter Project Authors) are used under the [SIL Open Font License 1.1](https://openfontlicense.org). Their licence files are in `assets/fonts/*/OFL.txt`.
