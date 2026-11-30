"""Backoff helper used by every external call (CLAUDE.md rule 7).

Delays before retries are 1, 2, 4, 8 s (capped at 16 s), each scaled by a jitter factor
in [0.5, 1.5) and re-capped. Every call gets a timeout. Every retry is reported through
``on_retry`` so the caller can write it to the audit trail.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

T = TypeVar("T")

BASE_DELAYS_S: tuple[float, ...] = (1.0, 2.0, 4.0, 8.0)
CAP_S = 16.0


@dataclass(frozen=True)
class RetryEvent:
    attempt: int  # the attempt that failed, starting at 1
    delay_s: float  # sleep before the next attempt
    error: str


class RetryExhaustedError(Exception):
    """Raised when every attempt failed with a retryable error."""

    def __init__(self, attempts: int, last_error: BaseException) -> None:
        super().__init__(f"gave up after {attempts} attempts: {last_error!r}")
        self.attempts = attempts
        self.last_error = last_error


def backoff_delays(rng: random.Random | None = None) -> list[float]:
    """Jittered delays for each retry, in order."""
    rng = rng or random.Random()
    return [min(CAP_S, min(CAP_S, d) * rng.uniform(0.5, 1.5)) for d in BASE_DELAYS_S]


def call_with_retry(
    fn: Callable[[float], T],
    *,
    timeout_s: float,
    is_retryable: Callable[[BaseException], bool],
    on_retry: Callable[[RetryEvent], None] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    rng: random.Random | None = None,
) -> T:
    """Call ``fn(timeout_s)``; retry retryable errors with jittered exponential backoff.

    Non-retryable errors propagate immediately. After the last delay is used up the
    final error is wrapped in RetryExhaustedError.
    """
    if timeout_s <= 0:
        raise ValueError("timeout_s must be positive")
    delays = backoff_delays(rng)
    attempt = 0
    while True:
        attempt += 1
        try:
            return fn(timeout_s)
        except Exception as exc:
            if not is_retryable(exc):
                raise
            if attempt > len(delays):
                raise RetryExhaustedError(attempt, exc) from exc
            delay = delays[attempt - 1]
            if on_retry is not None:
                on_retry(RetryEvent(attempt=attempt, delay_s=delay, error=repr(exc)))
            sleep(delay)
