# DesBench

**A benchmark that judges graphic designs (posters, social posts, banners) the
way a designer would: separating mistakes from style.**

![A design next to its DesBench scorecard](docs/scorecard_poster.png)

Most design scores collapse everything into one number. DesBench asks two
separate questions:

1. **Integrity:** are there plain mistakes? Near-miss alignment, nearly
   invisible text, colliding letters, uneven spacing. One score from 0 to 1.
2. **Style:** where does the design sit between **boring** (1, at home in a
   professional setting) and **fun** (5, wouldn't be)? A corporate flyer and a
   festival poster can both be excellent; they just sit at different levels.

## Three tiers

| Tier | Judges | Method | Status |
|---|---|---|---|
| **1. Rules** | What can be measured | Deterministic checks on the design's layers | ✅ Done |
| **2. Learned** | Composition, and mistakes rules can't see | Ranking model trained on original vs. damaged designs | Next |
| **3. Taste** | Intent and preference | Vision-language model + human preferences | Planned |

## Tier 1

| Area | Mistakes caught | Style measured | Agreement with human ratings* |
|---|---|---|---|
| **Arrangement** | Near-miss alignment | Placement variety, alignment, tilt, text over photos | +0.49 |
| **Spacing** | Rhythm slips, cramped text, text against an edge | Margins, coverage, gap variety | +0.73 |
| **Color** | Nearly invisible text | Vividness, colorfulness, palette size | +0.52 |
| **Typography** | 4+ fonts, unreadable text, squeezed lines | Signals only: fonts, size contrast, caps, display fonts | n/a |
| **Integrity** | Colliding letters, cut-off text | n/a | n/a |

<sub>*Leave-one-out rank agreement with blind human ratings. Each area was
rated on a view showing only that area (wireframes for layout, a color mosaic
for color), so the levels don't absorb each other.</sub>

Every mistake rule was checked against human judgment on real designs before
it was trusted. Each mistake multiplies the Integrity score by (1 − cost), with
costs from 0.20 (words lost) to 0.05 (usually deliberate, e.g. layered type).

![Scorecard of a tattoo design with near misses and rhythm slips](docs/scorecard_tattoo.png)

## Results on 23,302 designs

![Distribution of Tier 1 scores across the Crello dataset](docs/distribution.png)

- **61%** of professional templates have no mistakes; mean Integrity **0.93**.
- **Near-miss alignment** is the most common mistake: 27% of designs, 66% of
  all lost score.
- Text-heavy formats (posters, invitations, stories) score lowest; logos and
  email headers highest.
- Scores on the full dataset match the 618 designs the rules were tuned on
  (61% vs. 64% clean), so the rules don't overfit.

**Known limits.** Tier 1 measures mistakes, not quality: deliberate chaos
scores low, and intentional effects (layered type, faint background lettering)
are flagged like accidents. Judging intent is Tier 3's job. Level readings
cluster mid-scale; the best-fit level is the more decisive number.

## Usage

```bash
uv sync --extra dev
uv run desbench download                     # one Crello shard (~470 MB)
uv run desbench score 0 378 --out scorecards # scorecard as text + picture
uv run python scripts/score_dataset.py       # score every local design
uv run pytest
```

<details>
<summary>More scripts</summary>

| Script | Purpose |
|---|---|
| `scripts/measure.py <area>` | Measure one area across designs |
| `scripts/contact_sheet.py` | Blind rating sheets (`--wireframe`, `--mosaic`, `--text-only`) |
| `scripts/fit_levels.py <area> <ratings>` | Fit level targets from ratings |
| `scripts/show_near_misses.py`, `show_spacing.py` | Draw detected mistakes for review |
| `scripts/score_integrity.py` | Integrity score breakdown |
| `scripts/score_dataset.py --summary` | Dataset-wide distribution and chart |

</details>

## Layout

```
desbench/
  data/          Design format, Crello loader, layer renderer
  metrics/       One module per area, level scoring, fitted targets
  scorecard.py   Every Tier 1 score for a design
ratings/         Human ratings the levels were fitted from
scripts/         Measurement, review, rating and fitting tools
```

## Data

[Crello](https://huggingface.co/datasets/cyberagent/crello) v5.1.0
(CDLA-Permissive-2.0): 23,302 professional templates with every layer stored
separately. Designs shown above are from Crello.
