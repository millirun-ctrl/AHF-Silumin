"""Regression tests for adaptive weak-current phasor quality."""
import unittest
from services.phasor_quality import QualityThresholds, assess_quality


class WeakSignalQualityTests(unittest.TestCase):
    def setUp(self):
        self.thresholds = QualityThresholds()
        self.timebase = {"valid": True}

    def fit(self, amplitude, snr=8.0, r_squared=0.8):
        return {"valid": True, "amplitude_peak_counts": amplitude, "snr_db": snr,
                "r_squared": r_squared, "unique_sample_count": 32, "clipped_sample_count": 0}

    def test_coherent_weak_signal_is_kept_and_flagged(self):
        result = assess_quality(self.fit(0.45), self.timebase, self.thresholds)
        self.assertTrue(result["valid"])
        self.assertTrue(result["weak_signal"])
        self.assertEqual(result["confidence"], "низкая")

    def test_signal_below_absolute_floor_is_rejected(self):
        self.assertFalse(assess_quality(self.fit(0.10), self.timebase, self.thresholds)["valid"])

    def test_weak_signal_with_low_snr_is_rejected(self):
        result = assess_quality(self.fit(0.45, snr=1.0), self.timebase, self.thresholds)
        self.assertFalse(result["valid"])
        self.assertIn("SNR", result["reason"])

    def test_weak_signal_with_poor_fit_is_rejected(self):
        result = assess_quality(self.fit(0.45, r_squared=0.1), self.timebase, self.thresholds)
        self.assertFalse(result["valid"])
        self.assertIn("R²", result["reason"])

    def test_weak_signal_with_invalid_timebase_is_rejected(self):
        result = assess_quality(self.fit(0.45), {"valid": False, "reason": "bad timebase"},
                                self.thresholds)
        self.assertFalse(result["valid"])

    def test_normal_signal_keeps_existing_behavior(self):
        result = assess_quality(self.fit(2.0), self.timebase, self.thresholds)
        self.assertTrue(result["valid"])
        self.assertFalse(result["weak_signal"])
        self.assertEqual(result["confidence"], "обычная")


if __name__ == "__main__":
    unittest.main()
