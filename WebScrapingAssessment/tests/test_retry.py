import logging

import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from lcbo_scraper.retry import with_retries


class Flaky:
    """Fails a set number of times, then returns "ok"."""

    def __init__(self, failures, error=None):
        self.failures = failures
        self.error = error or PlaywrightTimeoutError("page did not load")
        self.calls = 0

    def __call__(self):
        self.calls += 1
        if self.calls <= self.failures:
            raise self.error
        return "ok"


@pytest.fixture
def delays():
    return []


class TestWithRetries:
    def test_returns_result_on_first_try_without_waiting(self, delays):
        action = Flaky(failures=0)
        assert with_retries(action, sleep=delays.append) == "ok"
        assert action.calls == 1
        assert delays == []

    def test_retries_with_doubling_delay_until_success(self, delays):
        action = Flaky(failures=2)
        assert with_retries(action, sleep=delays.append) == "ok"
        assert action.calls == 3
        assert delays == [2.0, 4.0]

    def test_raises_after_last_attempt(self, delays):
        action = Flaky(failures=5)
        with pytest.raises(PlaywrightTimeoutError):
            with_retries(action, sleep=delays.append)
        assert action.calls == 3
        assert delays == [2.0, 4.0]

    def test_uses_given_attempts_and_base_delay(self, delays):
        action = Flaky(failures=3)
        assert with_retries(action, attempts=4, base_delay=1.0, sleep=delays.append) == "ok"
        assert delays == [1.0, 2.0, 4.0]

    def test_does_not_retry_other_errors(self, delays):
        action = Flaky(failures=1, error=ValueError("not a browser problem"))
        with pytest.raises(ValueError):
            with_retries(action, sleep=delays.append)
        assert action.calls == 1
        assert delays == []

    def test_logs_a_warning_before_each_retry(self, delays, caplog):
        with caplog.at_level(logging.WARNING):
            with_retries(Flaky(failures=1), description="detail page", sleep=delays.append)
        assert "detail page" in caplog.text
        assert "attempt 1/3" in caplog.text
