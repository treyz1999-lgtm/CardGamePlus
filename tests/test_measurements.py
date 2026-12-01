import unittest
from scripts.measurement_utils import summary, timed


class MeasurementUtilityTests(unittest.TestCase):
    def test_empty_samples_are_not_zero_latency(self):
        self.assertIsNone(summary([])["p95_ms"])
        self.assertEqual(summary([])["count"], 0)

    def test_percentiles_preserve_raw_samples(self):
        values = list(range(1, 101))
        result = summary(values)
        self.assertEqual(result["median_ms"], 50.5)
        self.assertEqual(result["p95_ms"], 95)
        self.assertEqual(result["p99_ms"], 99)
        self.assertEqual(result["samples_ms"], values)

    def test_failed_operation_is_not_silently_timed_as_success(self):
        with self.assertRaises(ValueError):
            timed(lambda: (_ for _ in ()).throw(ValueError("expected")))

    def test_timed_operation_returns_its_result(self):
        result, elapsed = timed(lambda: "done")
        self.assertEqual(result, "done")
        self.assertGreaterEqual(elapsed, 0)
