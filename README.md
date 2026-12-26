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
- **Alignment, Spacing, Typography, Color**: each scored at all five levels.

That's 1 + 4 × 5 = **21 scores**. Each measurement gets a target range per
level, starting from the spread of real designs and tuned by eye.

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

### Now
- [ ] **Alignment levels:** boring → fun ranges for alignment lines, share of
  elements on a line, rotation, mixed text alignment

### Next
- [ ] Integrity: text collisions, text cut off, contrast, minimum text size
- [ ] Spacing, Typography, Color: measurements and level ranges
- [ ] Scoring: measurements → 21 scores per design
- [ ] Composition measurements for Tier 2 (balance, symmetry, focal point, grouping)
- [ ] Tier 2: damaged-pair generator, ranking model
- [ ] Tier 3: human preference study, VLM judge, argument loop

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
uv run pytest
```

Data goes to `data/` and generated images to `outputs/` and `renders/`; git
ignores all three.

## Layout

```
desbench/
  data/      Design/Element format, Crello loader, renderer
  metrics/   Tier 1 measurements (geometry helpers, alignment)
  judges/    Tier 2 model and Tier 3 judge (later)
  cli.py     `desbench download`, `desbench render`
scripts/     exploration, measurement and review tools
tests/
```
