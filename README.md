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
  (Typography records its style signals without fitted levels for now; see
  below.)

That's 1 + 4 × 5 = **21 scores**. Each measurement gets a target value per
level, fitted from human ratings. A design's score at a level is how close its
measurements sit to that level's targets.

**How levels are rated.** Rating full-color designs mixes everything together:
in a first round, color, fonts and imagery pulled ratings up by almost a full
level on average. So each area is rated on a stripped-down view showing only
what that area measures. For Arrangement that's a wireframe: text as dark
blocks, photos as light boxes, tilt kept, no colors, fonts or decoration. For
Color it's a mosaic: the design pixelated into big blocks, nothing readable.

Composition is deliberately *not* in Tier 1. Its parts can be measured
(balance, symmetry), but whether it works depends on what's in the images: a
lopsided layout can feel balanced because the subject in the photo looks
toward the text. Tier 1 computes those measurements and hands them to Tier 2
as inputs, without scoring them.

**Tier 2** learns subtler problems from pairs of designs: a professional
original vs. a damaged copy. The damage is chosen to *pass* every Tier 1 rule
(swapped headline and body sizes, neat but meaningless re-layouts, borrowed
palettes, a text block shrunk to cram in more words, a text nudged into another
text or partly off the canvas), so the model has to learn something beyond the
rules. It's trained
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
- [x] **Spacing:** Integrity checks (crammed edges, rhythm slips, cramped text)
  and level targets fitted from 24 wireframe ratings (see below)

- [x] **Typography:** Integrity checks and style signals, fonts sorted into
  kinds via Google Fonts' categories (see below)

- [x] **Color:** nearly-invisible-text check and level targets fitted from 24
  mosaic ratings (see below)

- [x] **Integrity:** colliding letters and cut-off text (see below)

- [x] **Integrity score:** every mistake check combined into one score (see
  below)

- [x] **Scorecard:** every Tier 1 score for a design in one place (see below)

### Now
- [ ] Pull request: `tier1-rules` into `main`

### Next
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

### Spacing

| Measure | Level 1 | Level 3 | Level 5 | Meaning |
|---|---|---|---|---|
| Nearest text to an edge | 18% | 10% | 2% | Share of the short side: generous borders → pushed to the edge |
| Canvas covered | 18% | 42% | 66% | Lots of empty space → filled canvas |
| Gap variety | 0.56 | 0.72 | 0.87 | Even gaps → varied gaps |
| Content pieces | 4 | 6 | 8 | Few pieces → many |

Agreement with human ratings on designs left out of the fit: rank agreement
+0.73, 71% within one level. It ranks designs well; predicted levels bunch a
little toward the middle (a side effect of averaging), which a calibration step
can stretch back out.

What the ratings taught us: by eye, boring spacing is generous margins and
plenty of empty canvas; fun spacing fills the canvas and runs to the edges.

**Spacing Integrity checks** (same at every level):
- *Text crammed against an edge*: closer than 1.5% of the short side (4% of designs).
- *Rhythm slips*: within one stack of text, a gap just off a spacing used at
  least twice (24, 24, 24, 31 flags the 31). Gaps within 15% count as the same
  spacing, so only slips visible at first sight are flagged; more than 30% off
  reads as a deliberate section break. Never compared across unrelated parts of
  the layout or between vertical and horizontal gaps (6% of designs).
- *Cramped text*: blocks closer than 15% of their font size (5% of designs).

### Typography

Most of what makes typography work (whether fonts pair well, suit the message,
put the important words biggest) can't be judged by rules, so Tier 1 does two
modest things here.

**Integrity checks:**
- *Four or more fonts* (1% of designs). In professional templates these are
  deliberately eclectic lettering designs; flagged anyway, for Tier 3 to forgive.
- *Unreadable text*, below 0.8% of the short side (about 9 px on a 1080 px
  post), and *squeezed lines*, line height under 0.8. Neither happens in
  professional templates; they're safety nets for user- or AI-made designs.
  A higher size limit (1.5%) flagged 20 designs, but only one (row 185, text
  shrunk to cram it into a card) looked wrong by eye: small print is normal in
  letterheads, resumes and logo taglines. Cramming goes to Tier 2.

**Style signals**, recorded for Tier 3 to weigh. Shares are of the visible text
area, so a headline counts more than small print:

| Signal | Typical (median) | Meaning |
|---|---|---|
| Fonts | 2 | Distinct font families |
| Size contrast | 3.4× | Largest text vs. smallest |
| Headline scale | 13% | Largest text vs. the canvas's short side |
| Capitals | 49% | Text set in capitals |
| Spaced out | 0% (p90 32%) | Letter spacing over 0.1 of the font size |
| Bold | 34% | Bold text |
| Expressive fonts | 0% (p75 79%) | Display and handwriting fonts |

No rating round: with most designs using one or two fonts, ratings would mostly
reflect pairing and mood, which these signals can't explain. Font kinds come
from [Google Fonts' metadata](https://fonts.google.com/metadata/fonts); 26
non-Google fonts were sorted by eye from rendered samples
(`scripts/font_categories.py`).

### Color

Measured on the rendered design, photos included.

| Measure | Level 1 | Level 3 | Level 5 | Meaning |
|---|---|---|---|---|
| Vividness (chroma) | 0.04 | 0.21 | 0.38 | Greys and muted tones → strong color |
| Colorfulness | 26 | 63 | 100 | Hasler & Süsstrunk's measure of varied, vivid color |
| Distinct colors | 5 | 6.6 | 8.3 | Colors covering at least 2% of the canvas |

Agreement with human ratings on designs left out of the fit: rank agreement
+0.52, 79% within one level. Hue spread (one hue vs. many), lightness range
and neon share were measured but didn't help; they're recorded for Tier 3.
Known miss: warm beiges and tans read as calm but measure as mid-vivid.

**Contrast check** (Integrity): text whose letters barely differ in lightness
from what's right behind them (WCAG contrast ratio below 1.25, at any size).
Only nearly invisible text counts. The web standard (3:1) flags 36% of
professional templates, and a size-tiered rule still disagreed with the eye on
8 of 12 designs: readable low-contrast text is a style choice. Text is measured
against the non-text layers behind it, and shadow copies of the same words are
skipped. Flags 2% of designs.

### Colliding and cut-off text

Measured on the letters' own pixels, not their boxes:
- *Colliding letters*: over 5% of the smaller text's letters sit on another
  text's letters (4% of designs).
- *Cut-off text*: over 5% of a text's letters past the canvas edge or under a
  photo or shape layered on top (2% of designs).

Shadow copies of the same words are skipped. Every flag in the professional
templates turned out deliberate (layered type, a mug in front of "BEER",
lettering bleeding off the edge); they're kept because accidental overlaps are
a common failure in generated designs. Tier 3 forgives the deliberate ones and
Tier 2 learns the difference.

### Scorecard

`uv run desbench score 0 378 556 --out outputs/scorecards` prints each design's
scorecard and, with `--out`, saves the design next to it as a picture:

- **Integrity**: the score and each mistake that cost it something.
- **Arrangement, Spacing, Color**: how well the design fits each of the five
  levels, the best fit, and a continuous reading (e.g. 2.9).
- **Typography**: style signals (fonts, size contrast, capitals, bold, spacing,
  display and script fonts).

```
Integrity  0.90
  cramped text x1  (-10%)

Style, boring 1 -> 5 fun     1     2     3     4     5   fits
  Arrangement                0.87  0.74  0.58  0.41  0.27   1  (2.5)
  Spacing                    0.74  0.86  0.87  0.77  0.63   3  (2.9)
  Color                      0.35  0.50  0.68  0.81  0.75   4  (3.4)
```

The gym poster (row 0): strictly aligned, so Arrangement reads boring, while its
vivid orange reads fun.

### Integrity score

A design starts at 1 and every mistake multiplies the score by (1 − its cost),
so each extra mistake still hurts but the score never goes below 0. Costs follow
how often a check is a real slip in professional work:

| Cost | Checks |
|---|---|
| 0.20 | Nearly invisible text, unreadable text (words are lost) |
| 0.15 | Near-miss alignment, squeezed lines |
| 0.10 | Rhythm slips, cramped text, text crammed against an edge |
| 0.05 | Colliding letters, cut-off text, four or more fonts (deliberate in templates; Tier 3 decides) |

Near misses are counted per slip, not per pair: one block a few pixels off
usually near-misses several neighbours at once.

Across the 618 designs: 64% score 1, 25% score 0.80–0.95, 8% 0.60–0.80, 2%
below 0.60. Near misses cause 64% of all lost score, being the most common real
mistake. The score measures plain mistakes, not quality: deliberate chaos (row
602, street art) sits at the bottom, and small-print near misses weigh as much
as headline ones. Both are for Tier 3 to judge.

### Near-miss rules learned so far
Each came from looking at real designs together:

1. Measure the visible pixels, not the layer's declared box (text boxes carry padding).
2. Side-by-side pieces ("$" + "2100", "40" + "%") are judged as one unit.
3. Only content (text, photos) is checked; decoration placement is taste.
4. Alignment lines can't drift; two lines of the same kind a few px apart is a miss.
5. Edges get extra tolerance for large text, whose letters carry side spacing.
6. Centering is judged relative to the element's own width: a wide line 6 px
   off looks fine, a short word 7 px off doesn't. Capped at 1% of the canvas,
   so a very wide element can't hide a large offset ("HOMELESS", 17 px off).
7. The canvas's horizontal center is a target; its vertical middle isn't
   (designers sit content above it, at the optical center).
8. In multi-line text, the alignment setting says which edge was placed on
   purpose. A single line's setting is invisible, so all its edges count.
9. "Almost aligned" must be small relative to the elements themselves, so
   separate rows of small text don't count.

**Known disagreement:** small print a little off center is flagged as strongly
as a headline (the forests design, row 187). Accepted for now; Tier 3 weighs it.

### Left for Tier 3
Things Tier 1 deliberately doesn't judge, noted as they come up:
- **Text overflowing a decorative box** (row 81, "Nothing haunts us"): a
  deliberate, eye-catching choice that should be flagged. Tier 1 ignores
  decorative shapes, so it can't see the box; the vision model can.
- **Small-print vs headline slips** (row 187): the same offset matters less in
  small print.
- **Four or more fonts**: flagged, but in professional templates it's a
  deliberate eclectic style (rows 56, 436).
- **Deliberate layered type** (rows 39, 181, 422, 556): letters over letters,
  objects in front of words, lettering bleeding off the edge. Flagged as
  collisions or cut-off text.
- **Faint background lettering** (rows 278, 295, 552, 597): a giant pale "10"
  or "AI" behind the headline is texture, not text to read, but Tier 1 can't
  tell it from text that disappears, so it's flagged as low contrast.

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
uv run python scripts/measure.py spacing    # spacing measurements across all designs
uv run python scripts/show_spacing.py --slips 6   # draw gaps and rhythm slips for review
uv run python scripts/fit_levels.py spacing ratings/spacing_round1_wireframe.csv
uv run python scripts/measure.py typography # typography measurements across all designs
uv run python scripts/contact_sheet.py --text-only --rows 0 378 184   # typography-only view
uv run python scripts/measure.py color      # color measurements (renders each design)
uv run python scripts/contact_sheet.py --mosaic --rows 12 40 77   # color-only view
uv run python scripts/fit_levels.py color ratings/color_round1_mosaic.csv
uv run python scripts/measure.py integrity  # colliding and cut-off text
uv run python scripts/score_integrity.py    # Integrity score for every design
uv run desbench score 0 378 --out outputs/scorecards   # full Tier 1 scorecard
uv run pytest
```

Data goes to `data/` and generated images to `outputs/` and `renders/`; git
ignores all three.

## Layout

```
desbench/
  data/      Design/Element format, Crello loader, renderer
  metrics/   Tier 1 measurements (geometry, alignment/arrangement, spacing,
             typography, color, integrity; fonts.json = font kinds), level
             scoring (levels.py) and fitted targets (targets/*.json)
  judges/    Tier 2 model and Tier 3 judge (later)
  scorecard.py  every Tier 1 score for a design, as text or a picture
  cli.py     `desbench download`, `desbench render`, `desbench score`
scripts/     exploration, measurement, rating and fitting tools
ratings/     human ratings used to fit level targets
tests/
```
