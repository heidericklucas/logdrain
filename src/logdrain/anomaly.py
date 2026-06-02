"""Single-pass, constant-memory rate-anomaly detection via an exponentially-weighted moving
average. Each template's per-minute count is fed in; a count that deviates from the running
baseline by more than `z_threshold` standard deviations (after a warm-up) is flagged.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class EwmaDetector:
    alpha: float = 0.3
    z_threshold: float = 3.0
    warmup: int = 5

    _mean: float = 0.0
    _variance: float = 0.0
    _count: int = 0

    @property
    def mean(self) -> float:
        return self._mean

    def update(self, value: float) -> float | None:
        """Feed the next observation; return its z-score if anomalous, else None."""
        self._count += 1
        if self._count == 1:
            self._mean = value
            return None

        std = math.sqrt(self._variance)
        z: float | None = None
        if self._count > self.warmup and std > 0:
            score = (value - self._mean) / std
            if abs(score) >= self.z_threshold:
                z = score

        # West's incremental EWMA mean/variance (computed after scoring so a spike doesn't
        # immediately absorb itself into the baseline).
        diff = value - self._mean
        increment = self.alpha * diff
        self._mean += increment
        self._variance = (1 - self.alpha) * (self._variance + diff * increment)
        return z
