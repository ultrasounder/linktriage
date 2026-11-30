from __future__ import annotations

import random

import pytest

from linktriage.retry import (
    BASE_DELAYS_S,
    CAP_S,
    RetryEvent,
    RetryExhaustedError,
    backoff_delays,
    call_with_retry,
)


class Flaky(Exception):
    pass


def _flaky(failures: int):
    calls: list[float] = []

    def fn(timeout_s: float) -> str:
        calls.append(timeout_s)
        if len(calls) <= failures:
            raise Flaky(f"fail {len(calls)}")
        return "ok"

    return fn, calls


def test_schedule_is_1_2_4_8_with_jitter_and_cap() -> None:
    assert BASE_DELAYS_S == (1.0, 2.0, 4.0, 8.0)
    for seed in range(50):
        delays = backoff_delays(random.Random(seed))
        for base, d in zip(BASE_DELAYS_S, delays, strict=True):
            assert 0.5 * base <= d < 1.5 * base
            assert d <= CAP_S


def test_succeeds_after_retries_and_reports_each() -> None:
    fn, calls = _flaky(3)
    events: list[RetryEvent] = []
    slept: list[float] = []
    out = call_with_retry(
        fn,
        timeout_s=5,
        is_retryable=lambda e: isinstance(e, Flaky),
        on_retry=events.append,
        sleep=slept.append,
        rng=random.Random(0),
    )
    assert out == "ok"
    assert calls == [5, 5, 5, 5]
    assert [e.attempt for e in events] == [1, 2, 3]
    assert slept == [e.delay_s for e in events]


def test_gives_up_after_five_attempts() -> None:
    fn, calls = _flaky(99)
    with pytest.raises(RetryExhaustedError) as info:
        call_with_retry(fn, timeout_s=1, is_retryable=lambda e: True, sleep=lambda s: None)
    assert len(calls) == 5
    assert info.value.attempts == 5


def test_non_retryable_error_propagates_at_once() -> None:
    fn, calls = _flaky(1)
    with pytest.raises(Flaky):
        call_with_retry(fn, timeout_s=1, is_retryable=lambda e: False, sleep=lambda s: None)
    assert len(calls) == 1


def test_timeout_must_be_positive() -> None:
    with pytest.raises(ValueError):
        call_with_retry(lambda t: t, timeout_s=0, is_retryable=lambda e: True)
