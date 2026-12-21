"""Regression tests for the established waveform Modbus read order."""
from __future__ import annotations

import unittest

from communication.modbus_tcp import ModbusError
from services.connection_worker import ConnectionWorker


def varying_waveform() -> list[int]:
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


class WaveformReadOrderTests(unittest.TestCase):
    def test_prefers_fc03_even_when_raw_samples_are_flat(self):
        flat = [0x8080] * 64
        client = FakeModbusClient(flat, AssertionError("FC04 must not be probed after successful FC03"))

        words, metadata = ConnectionWorker._read_single_scope_channel(client, "load_current_l1")

        self.assertEqual(words, flat)
        self.assertEqual(metadata["function"], "FC03")
        self.assertTrue(metadata["success"])
        self.assertEqual(metadata["register_count"], 64)
        self.assertEqual(client.calls, [("FC03", 0x05C0, 64)])

    def test_uses_fc04_only_when_fc03_returns_modbus_error(self):
        expected = varying_waveform()
        client = FakeModbusClient(ModbusError("FC03 unavailable"), expected)

        words, metadata = ConnectionWorker._read_single_scope_channel(client, "grid_current_l2")

        self.assertEqual(words, expected)
        self.assertEqual(metadata["function"], "FC04")
        self.assertTrue(metadata["success"])
        self.assertEqual(client.calls, [("FC03", 0x0780, 64), ("FC04", 0x0780, 64)])

    def test_reports_failure_when_both_register_tables_fail(self):
        client = FakeModbusClient(
            ModbusError("FC03 unavailable"),
            ModbusError("FC04 unavailable"),
        )

        words, metadata = ConnectionWorker._read_single_scope_channel(client, "compensation_current_l3")

        self.assertIsNone(words)
        self.assertFalse(metadata["success"])
        self.assertEqual(metadata["register_count"], 0)
        self.assertIn("FC03: FC03 unavailable", metadata["error"])
        self.assertIn("FC04: FC04 unavailable", metadata["error"])

    def test_returns_exactly_64_registers_and_original_address(self):
        expected = varying_waveform()
        client = FakeModbusClient(expected, AssertionError("FC04 is not required"))

        words, metadata = ConnectionWorker._read_single_scope_channel(client, "load_current_l1")

        self.assertEqual(words, expected)
        self.assertEqual(metadata["address"], 0x05C0)
        self.assertEqual(metadata["quantity"], 64)
        self.assertEqual(metadata["function"], "FC03")


if __name__ == "__main__":
    unittest.main()
