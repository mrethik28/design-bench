# DesBench

A benchmark and toolkit for scoring graphic design quality: alignment, overlap,
contrast, hierarchy and balance, measured against human judgments.

## Setup

```bash
uv sync --extra dev
uv run desbench download            # one Crello validation shard (~470 MB, ~600 designs)
uv run desbench render -n 20 --compare
uv run pytest
```

## Data

Designs come from [Crello](https://huggingface.co/datasets/cyberagent/crello)
(CDLA-Permissive-2.0), pinned to revision `5.1.0`. Each layer ships with
pre-rendered pixels, so `desbench.data.render` rebuilds a design by compositing
layers. It matches Crello's own previews to within ~1% mean pixel difference,
and any moved or resized layer renders just as easily.

## Layout

```
desbench/
  data/      schema (Design, Element), Crello loader, renderer
  metrics/   design quality metrics (next)
  judges/    learned scorer and VLM judge (later)
  cli.py
tests/
```
