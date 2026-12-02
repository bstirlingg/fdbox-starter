"""Seeded draws. Callers pass the Random; nothing here touches the global RNG."""

from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence


def scaled_count(total: int, rate: float) -> int:
    """Half-up count of `rate * total`, stable for the fractions in config.yaml."""
    if total < 0:
        raise ValueError(total)
    if not 0 <= rate <= 1:
        raise ValueError(rate)
    return int(math.floor(total * rate + 0.5))


def allocate_counts(total: int, weights: Mapping[str, float]) -> dict[str, int]:
    """Largest-remainder allocation. Counts sum to `total` and follow weight order."""
    if total < 0:
        raise ValueError(total)
    if abs(sum(weights.values()) - 1.0) > 1e-6:
        raise ValueError(f"weights sum to {sum(weights.values())}, not 1")
    raw = {key: total * weight for key, weight in weights.items()}
    counts = {key: int(math.floor(value)) for key, value in raw.items()}
    left = total - sum(counts.values())
    order = sorted(weights, key=lambda key: (raw[key] - counts[key], key), reverse=True)
    for key in order[:left]:
        counts[key] += 1
    return counts


def assign_labels(
    keys: Sequence[str],
    weights: Mapping[str, float],
    rng: random.Random,
) -> dict[str, str]:
    """Give each key one label. Which key gets which label is the only random part."""
    counts = allocate_counts(len(keys), weights)
    labels: list[str] = []
    for label in weights:
        labels.extend([label] * counts[label])
    rng.shuffle(labels)
    return dict(zip(keys, labels, strict=True))


def assign_count(keys: Sequence[str], rate: float, rng: random.Random) -> list[str]:
    """Return `scaled_count` distinct keys. `keys` must already be in a stable order."""
    count = scaled_count(len(keys), rate)
    return rng.sample(list(keys), count)
