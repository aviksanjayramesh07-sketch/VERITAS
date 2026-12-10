import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from unittest.mock import patch

from app.core.planner import QueryPlanner
class FakeError(Exception):
    def __init__(self, status_code):
        self.status_code = status_code
        super().__init__(f"HTTP {status_code}")


class FakeModels:
    def __init__(self, failures=0, error_code=503):
        self.failures = failures
        self.error_code = error_code
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1

        if self.calls <= self.failures:
            raise FakeError(self.error_code)

        return {"success": True}


class FakeClient:
    def __init__(self, models):
        self.models = models


def test_retry_then_success():
    planner = QueryPlanner.__new__(QueryPlanner)
    planner.model = "test-model"
    models = FakeModels(failures=2)
    planner.client = FakeClient(models)

    with patch("app.core.planner.time.sleep"):
        result = planner._generate_with_retry("test prompt")

    assert result == {"success": True}
    assert models.calls == 3
    print("[PASS] Retries temporary errors and succeeds")


def test_permanent_error_not_retried():
    planner = QueryPlanner.__new__(QueryPlanner)
    planner.model = "test-model"
    models = FakeModels(failures=1, error_code=401)
    planner.client = FakeClient(models)

    try:
        planner._generate_with_retry("test prompt")
        raise AssertionError("Expected permanent error")
    except FakeError as error:
        assert error.status_code == 401

    assert models.calls == 1
    print("[PASS] Permanent errors are not retried")


def test_retry_limit():
    planner = QueryPlanner.__new__(QueryPlanner)
    planner.model = "test-model"
    models = FakeModels(failures=10)
    planner.client = FakeClient(models)

    try:
        with patch("app.core.planner.time.sleep"):
            planner._generate_with_retry("test prompt")
        raise AssertionError("Expected retry exhaustion")
    except FakeError as error:
        assert error.status_code == 503

    assert models.calls == 3
    print("[PASS] Stops after maximum retry attempts")


if __name__ == "__main__":
    test_retry_then_success()
    test_permanent_error_not_retried()
    test_retry_limit()

    print("\n========== ALL PLANNER RETRY TESTS PASSED ==========")
