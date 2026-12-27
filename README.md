# DesBench

A benchmark for judging graphic design quality: posters, social posts,
banners, slides. It reports *what* is good or off in a design and *how*, not
just one number, and is validated against human judgment.

## The idea

Good design depends on who it's for. A law firm's letterhead and a music
festival poster can both be excellent while breaking each other's rules. So
DesBench never scores against one universal standard.

### The boring → fun scale

Every style-dependent score is computed at five levels:

| Level | Feel | Example |
|---|---|---|
| 1 | Boring | Corporate letterhead: strict grid, muted, calm |
| 3 | In between | Café menu: tidy, with some playful touches |
| 5 | Fun | Festival poster: tilted text, clashing colors, dense |

In one line: **boring belongs in a professional setting; fun wouldn't.**
Level 1 isn't worse than level 5, just calmer. For each area the five scores
answer: *how good is this design if it was meant to be level N?* That gives a
best-fit level per area, and whether the areas agree with each other (level 1
typography with level 5 color is itself a mismatch).

### Three tiers

| Tier | Judges | How | Status |
|---|---|---|---|
| **1. Rules** | Things that can be measured | Deterministic Python on the design's layers | In progress |
| **2. Learned** | Composition: balance, focal point, grouping, flow | A neural network trained to rank designs | Planned |
| **3. Taste** | Would a person enjoy looking at it? | Vision-language model + human preferences | Planned |

**Tier 1** has one level-independent score and four style-dependent areas:

- **Integrity** (one score, same at every level): plain mistakes. Text
  colliding with text, text cut off at the edge, unreadable contrast, text too
  small, edges that *almost* line up.
- **Arrangement, Spacing, Typography, Color**: each scored at all five levels.

That's 1 + 4 × 5 = **21 scores**. Each measurement gets a target value per
level, fitted from human ratings. A design's score at a level is how close its
measurements sit to that level's targets.

**How levels are rated.** Rating full-color designs mixes everything together:
in a first round, color, fonts and imagery pulled ratings up by almost a full
level on average. So each area is rated on a stripped-down view showing only
what that area measures. For Arrangement that's a wireframe: text as dark
blocks, photos as light boxes, tilt kept, no colors, fonts or decoration.

Composition is deliberately *not* in Tier 1. Its parts can be measured
(balance, symmetry), but whether it works depends on what's in the images: a
lopsided layout can feel balanced because the subject in the photo looks
toward the text. Tier 1 computes those measurements and hands them to Tier 2
as inputs, without scoring them.

**Tier 2** learns subtler problems from pairs of designs: a professional
original vs. a damaged copy. The damage is chosen to *pass* every Tier 1 rule
(swapped headline and body sizes, neat but meaningless re-layouts, borrowed
palettes), so the model has to learn something beyond the rules. It's trained
to rank (A is better than B), like a reward model in RLHF.

**Tier 3** brings in taste:
- Human preferences ("which of these two do you prefer?") set the weights of
  the Tier 1 scores.
- A vision-language model then reviews the Tier 1 and 2 results in an argument
  loop: are they a fair reading of the design, or do they miss its intent? For
  example, text deliberately overflowing its box is flagged by Tier 1, and
  Tier 3 can decide it was on purpose.
- Every setup (tiers alone, VLM alone, VLM with scores, full loop) is compared
  against human ratings to see what actually helps.

## Progress

### Done
- [x] **Data:** Crello loader, pinned to revision `5.1.0`, converted into a
  dataset-independent `Design` / `Element` format
- [x] **Renderer:** rebuilds a design from its layers, within ~1% of Crello's
  own previews, so moved or resized layers render faithfully
- [x] **Alignment near misses** (part of Integrity): tuned by eye against real
  designs; agrees with human judgment on 7/7 tuning and 8/9 fresh designs
- [x] **Arrangement levels:** four measures with boring → fun targets fitted
  from 24 wireframe ratings (see below)

### Now
- [ ] **Spacing:** measurements and level ranges

### Next
- [ ] Integrity: text collisions, text cut off, contrast, minimum text size
- [ ] Typography, Color: measurements and level ranges
- [ ] Scoring: measurements → 21 scores per design
- [ ] Composition measurements for Tier 2 (balance, symmetry, focal point, grouping)
- [ ] Tier 2: damaged-pair generator, ranking model
- [ ] Tier 3: human preference study, VLM judge, argument loop

### Arrangement

| Measure | Level 1 | Level 3 | Level 5 | Meaning |
|---|---|---|---|---|
| Distinct positions | 0.38 | 0.62 | 0.87 | Boring reuses a few alignment lines; fun places things independently |
| Share on a line | 0.91 | 0.82 | 0.72 | More elements off-line toward fun (weak signal) |
| Largest tilt | 0° | 2° | 5° | Tilt appears toward the fun end |
| Straddling text | 4% | 23% | 42% | Text partly over photos or over other text |

Agreement with human ratings on designs left out of the fit: rank agreement
+0.49, 83% of designs within one level. It separates orderly from playful well
but blurs levels 2-4; more ratings or better measures would sharpen it.

What the ratings taught us: tilt alone isn't playful (two blocks tilted the
same way read as a tidy stack), tilt plus overlap is; and decoration is left
out because playfulness there is styling, not arrangement.

### Near-miss rules learned so far
Each came from looking at real designs together:

1. Measure the visible pixels, not the layer's declared box (text boxes carry padding).
2. Side-by-side pieces ("$" + "2100", "40" + "%") are judged as one unit.
3. Only content (text, photos) is checked; decoration placement is taste.
4. Alignment lines can't drift; two lines of the same kind a few px apart is a miss.
5. Edges get extra tolerance for large text, whose letters carry side spacing.
6. Centering is judged relative to the element's own width: a wide line 6 px
   off looks fine, a short word 7 px off doesn't.
7. The canvas's horizontal center is a target; its vertical middle isn't
   (designers sit content above it, at the optical center).
8. In multi-line text, the alignment setting says which edge was placed on
   purpose. A single line's setting is invisible, so all its edges count.
9. "Almost aligned" must be small relative to the elements themselves, so
   separate rows of small text don't count.

**Known disagreement:** small print a little off center is flagged as strongly
as a headline (the forests design, row 187). Accepted for now; Tier 3 weighs it.

## Data

Designs come from [Crello](https://huggingface.co/datasets/cyberagent/crello)
(CDLA-Permissive-2.0): about 23,000 professional templates across 67 formats,
each with its layers stored separately (position, size, rotation, text, font,
colors and the layer's own pixels). Development uses one validation shard (618
designs).

## Setup

```bash
uv sync --extra dev
uv run desbench download                    # one Crello validation shard (~470 MB)
uv run desbench render -n 20 --compare      # rebuild designs from their layers
uv run python scripts/explode_design.py     # unpack designs into per-layer images
uv run python scripts/measure.py alignment  # measure all designs, print spread
uv run python scripts/show_near_misses.py --sample 9   # draw near misses for review
uv run python scripts/contact_sheet.py --wireframe --rows 12 40 77   # blind rating sheet
uv run python scripts/fit_levels.py arrangement ratings/arrangement_round2_wireframe.csv
uv run pytest
```

Data goes to `data/` and generated images to `outputs/` and `renders/`; git
ignores all three.

## Layout

```
desbench/
  data/      Design/Element format, Crello loader, renderer
  metrics/   Tier 1 measurements (geometry, alignment/arrangement), level
             scoring (levels.py) and fitted targets (targets/*.json)
  judges/    Tier 2 model and Tier 3 judge (later)
  cli.py     `desbench download`, `desbench render`
scripts/     exploration, measurement, rating and fitting tools
ratings/     human ratings used to fit level targets
tests/
```
