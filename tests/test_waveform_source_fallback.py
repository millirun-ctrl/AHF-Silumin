"""Regression tests for source selection in live waveform reads."""
from __future__ import annotations

import struct
import unittest

from services.connection_worker import ConnectionWorker


def varying_waveform() -> list[int]:
    """Return a valid 64-register block with changing unsigned byte samples."""
    return [
        (((128 + (index % 24)) & 0xFF) << 8) | ((128 + ((index * 3) % 24)) & 0xFF)
        for index in range(64)
    ]


class FakeModbusClient:
    def __init__(self, holding, inputs):
        self.holding = holding
        self.inputs = inputs
        self.calls = []

    def read_holding_registers(self, address, quantity):
        self.calls.append(("FC03", address, quantity))
        if isinstance(self.holding, Exception):
            raise self.holding
        return list(self.holding)

    def read_input_registers(self, address, quantity):
        self.calls.append(("FC04", address, quantity))
        if isinstance(self.inputs, Exception):
            raise self.inputs
        return list(self.inputs)


class WaveformSourceFallbackTests(unittest.TestCase):
    def test_prefers_non_flat_fc03_without_extra_fc04_read(self):
        expected = varying_waveform()
        client = FakeModbusClient(expected, AssertionError("FC04 should not be requested"))

        words, metadata = ConnectionWorker._read_single_scope_channel(
            client, "load_current_l1", reference_rms=2.0
        )

        self.assertEqual(words, expected)
        self.assertEqual(metadata["function"], "FC03")
        self.assertFalse(metadata["fallback_attempted"])
        self.assertFalse(metadata["flat_with_nonzero_rms"])
        self.assertEqual([call[0] for call in client.calls], ["FC03"])

    def test_uses_fc04_when_fc03_is_flat_but_rms_is_nonzero(self):
        expected = varying_waveform()
        client = FakeModbusClient([0x8080] * 64, expected)

        words, metadata = ConnectionWorker._read_single_scope_channel(
            client, "load_current_l1", reference_rms=2.2
        )

        self.assertEqual(words, expected)
        self.assertEqual(metadata["function"], "FC04")
        self.assertTrue(metadata["fallback_attempted"])
        self.assertTrue(metadata["fallback_used"])
        self.assertFalse(metadata["flat_with_nonzero_rms"])
        self.assertGreater(metadata["sample_peak_to_peak"], 0)

    def test_keeps_fc03_for_flat_zero_current_without_extra_read(self):
        flat = [0x8080] * 64
        client = FakeModbusClient(flat, AssertionError("FC04 is not needed at zero RMS"))

        words, metadata = ConnectionWorker._read_single_scope_channel(
            client, "load_current_l1", reference_rms=None
        )

        self.assertEqual(words, flat)
        self.assertEqual(metadata["function"], "FC03")
        self.assertFalse(metadata["fallback_attempted"])
        self.assertFalse(metadata["flat_with_nonzero_rms"])
        self.assertEqual([call[0] for call in client.calls], ["FC03"])

    def test_reports_flat_response_when_both_tables_are_flat_with_nonzero_rms(self):
        flat = [0x8080] * 64
        client = FakeModbusClient(flat, flat)

        words, metadata = ConnectionWorker._read_single_scope_channel(
            client, "grid_current_l2", reference_rms=1.8
        )

        self.assertEqual(words, flat)
        self.assertEqual(metadata["function"], "FC03")
        self.assertTrue(metadata["fallback_attempted"])
        self.assertFalse(metadata["fallback_used"])
        self.assertTrue(metadata["flat_with_nonzero_rms"])

    def test_reads_matching_phase_rms_from_analog_registers(self):
        analog = [None] * 100
        high, low = struct.unpack(">HH", struct.pack(">f", 2.25))
        analog[2:4] = [high, low]

        value = ConnectionWorker._scope_reference_rms(analog, "load_current_l2")

        self.assertAlmostEqual(value, 2.25, places=5)
        self.assertIsNone(ConnectionWorker._scope_reference_rms(analog, "load_current_l3"))


if __name__ == "__main__":
    unittest.main()
