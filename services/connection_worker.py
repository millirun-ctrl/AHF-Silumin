from __future__ import annotations

import threading
import time
import math
import struct
from queue import Empty, Queue

from PySide6.QtCore import QThread, Signal

from communication.modbus_tcp import ModbusError, ModbusTCP
from services.phasor_sources import (
    LOAD_CURRENT_PHASE_WAVEFORM_ADDRESSES,
    VOLTAGE_PHASE_WAVEFORM_ADDRESSES,
    current_waveform_address,
    decode_ct_location,
)
from services.waveform_analysis import OSCILLOSCOPE_CHANNELS, WAVEFORM_BLOCKS
from services.histogram_codec import registers_to_bytes
from services.filter_settings import ct_mode_allowed, mode_register, decode_mode_mask, encode_mode_mask, HARMONICS
from services.filter_live import spectrum_rows, thdi_rows


class PageChanged(Exception):
    """Normal cancellation of a background read, not a transport failure."""


class VisiblePageReader:
    def __init__(self, client, worker, page_token):
        self.client = client
        self.worker = worker
        self.page_token = page_token

    def __getattr__(self, name):
        method = getattr(self.client, name)
        if not name.startswith("read_"):
            return method
        def read(*args, **kwargs):
            if self.worker._page_token != self.page_token or self.worker._stop.is_set():
                raise PageChanged()
            result = method(*args, **kwargs)
            self.worker._verify_deferred_batch(self.client)
            return result
        return read


from services.mode3_auto import trial

class ConnectionWorker(QThread):
    comp_progress = Signal(str)
    comp_finished = Signal(str)
    diagnostic_status = Signal(str)
    report_completed = Signal(dict)
    csv_export_completed = Signal(dict)
    mode3_auto_completed = Signal(int, bool, object, str, bool)
    state_changed = Signal(str, str)
    sample_received = Signal(dict)
    connection_failed = Signal(str)
    register_scan_completed = Signal(dict, str)
    register_scan_progress = Signal(str)
    phasor_capture_failed = Signal(str)
    register_write_completed = Signal(dict, bool, str)
    register_range_read_completed = Signal(dict, bool, str)
    histogram_completed = Signal(dict)
    power_status = Signal(bool)
    power_result = Signal(bool, str)
    status_only_received = Signal(list)
    journal_read_completed = Signal(str)
    PAGE_NAMES = ("Состояние", "Фазор сети", "Измерения", "Гармоники", "Параметры",
                  "Настройка фильтра", "Журнал событий", "Журнал аварий", "Подключение")

    FILTER_SCHEDULE = {"THDI": (1, 0), "Grid": (1, .25), "Load": (1, .5),
                       "CompRate": (5, .75), "Phase Angle": (5, 1.75),
                       "MODE1": (5, 2.75), "MODE2": (5, 3.25), "MODE3": (5, 3.75),
                       "Status": (5, 4.75)}
    GLOBAL_ANGLES = {0x2500, 0x250E, 0x2510, 0x2512}

    def _read_filter_group(self, page_reader, group):
        if group == "THDI":
            analog = [None] * 0x34
            for address in (0x0006, 0x002E):
                analog[address:address+6] = page_reader.read_input_registers(address, 6)
            self.sample_received.emit({"filter_thdi_rows": thdi_rows(analog), "filter_thdi_only": True})
            words = page_reader.read_input_registers(0x0052, 6)
            currents = [None] * 3
            if len(words) == 6:
                for i in range(3):
                    value = struct.unpack(">f", struct.pack(">HH", *words[2*i:2*i+2]))[0]
                    currents[i] = value if math.isfinite(value) and value >= 0 else None
            self.sample_received.emit({"filter_thdi_only": True, "filter_output_currents": currents})
        elif group in ("Grid", "Load"):
            spectra = {}
            blocks = []
            base = 0x0BF0 if group == "Grid" else 0x0B78
            for address in range(base, base+120, 40):
                words = page_reader.read_input_registers(address, 40)
                blocks.append(words)
                spectra.update({f"FC04:{address+i:04X}": word for i, word in enumerate(words)})
            self.sample_received.emit({"filter_thdi_only": True, "filter_spectra": spectra,
                                       "filter_source": group.lower(),
                                       "filter_spectrum_rows": spectrum_rows(group.lower(), blocks)})
        else:
            if group.startswith("MODE"):
                base = 0x3200 + (int(group[-1])-1)*6
                values = {}
                for address in range(base, base+6, 2):
                    words = page_reader.read_input_registers(address, 2)
                    values.update({f"FC04:{address+i:04X}": word for i, word in enumerate(words)})
            else:
                sheet = {"CompRate": "Comp_Degree", "Phase Angle": "Phase_Offsets"}.get(group)
                records = [r for r in self.register_records if (r.get("sheet") == sheet if sheet else (r.get("sheet") == "Settings_0x2000" and r.get("name") in ("Compensation Mode", "CT location")) or ("FC02" in r.get("function", "") and r.get("address") == "0x0001"))]
                if group == "Phase Angle":
                    records = [r for r in records if int(r["address"], 16) not in self.GLOBAL_ANGLES]
                values, _ = self._read_register_catalog(page_reader, records)
            self.register_scan_completed.emit(values, f"Данные вкладки «Настройка фильтра» обновлены; {group}: {len(values)} точек")

    def _read_global_angles(self, reader):
        values = {}
        for address, count in ((0x2500, 2), (0x250E, 6)):
            words = reader.read_input_registers(address, count)
            if len(words) != count:
                raise ModbusError("Неполное чтение общих углов")
            values.update({f"FC04:{address+i:04X}": word for i, word in enumerate(words)})
        return values

    def _read_attached_comp_rate(self, reader):
        try:
            request = self._next_filter_reads.get_nowait()
        except Empty:
            return
        try:
            if request["page_token"] != self._page_token:
                raise PageChanged()
            started = time.perf_counter()
            request["values"] = list(reader.read_holding_registers(request["address"], request["quantity"]))
            if len(request["values"]) != request["quantity"] or request["page_token"] != self._page_token:
                raise ValueError("Неполное чтение или смена вкладки")
            request["duration_seconds"] = time.perf_counter() - started
            self._defer_written_group(request["address"])
            self.register_range_read_completed.emit(request, True, "Предварительное чтение параметров выполнено.")
        except (PageChanged, ValueError, OSError, TimeoutError, ModbusError) as exc:
            self.register_range_read_completed.emit(request, False, f"Предварительное чтение отменено: {exc}")
            if isinstance(exc, (OSError, TimeoutError, ModbusError)):
                raise

    def _verify_deferred_batch(self, client):
        batch = self._deferred_batch
        if batch is None:
            return
        self._deferred_batch = None
        results = []
        # Only contiguous written addresses are grouped; never read gaps.
        pending = sorted(batch["written"], key=lambda r: r["address"])
        while pending:
            group = [pending.pop(0)]
            while pending and pending[0]["address"] == group[-1]["address"] + len(group[-1]["words"]) and sum(len(r["words"]) for r in group) + len(pending[0]["words"]) <= 125:
                group.append(pending.pop(0))
            address = group[0]["address"]
            count = sum(len(r["words"]) for r in group)
            raw = None
            error = ""
            for read in ((client.read_input_registers,) if (group[0].get("filter_ref") or (None,))[0] == "mode_block" else (client.read_holding_registers, client.read_input_registers)):
                try:
                    raw = list(read(address, count))
                    if len(raw) != count:
                        raise ValueError("Неполный ответ")
                    break
                except (OSError, TimeoutError, ModbusError, ValueError) as exc:
                    raw = None
                    error = str(exc)
                    if isinstance(exc, (OSError, TimeoutError)):
                        break
            offset = 0
            for r in group:
                n = len(r["words"])
                actual = raw[offset:offset+n] if raw is not None else None
                results.append(dict(r, readback=actual, error=error if actual is None else ""))
                offset += n
                self._defer_written_group(r["address"])
        self.register_write_completed.emit(dict(batch, deferred_event="finished", results=results), True, "Контрольное чтение завершено")

    @staticmethod
    def _guard_ct_mode_write(client, address, words):
        touched = set(range(address, address + len(words)))
        modes = [mode for mode, start in (("mode1", 0x3200), ("mode2", 0x3206))
                 if touched.intersection(range(start, start + 6))]
        if not modes:
            return
        raw = client.read_input_registers(0x2022, 2)
        if len(raw) != 2:
            raise ModbusError("CT Location: неполное чтение; запись MODE запрещена")
        ct = struct.unpack(">f", struct.pack(">HH", *raw))[0]
        if not all(ct_mode_allowed(mode, ct) for mode in modes):
            raise ModbusError("CT Location: запись выбранного MODE запрещена")

    def _write_selected_mode(self, client, mode):
        results = []
        status_values = {}
        failure = ""
        try:
            raw = list(client.read_input_registers(0x2020, 4))
            if len(raw) != 4:
                raise ModbusError("Не удалось прочитать схему ТТ и режим компенсации.")
            cm, ct = struct.unpack(">ff", struct.pack(">HHHH", *raw))
            status_values = {f"FC04:{0x2020+i:04X}": word for i, word in enumerate(raw)}
            if not ct_mode_allowed(mode, ct):
                raise ModbusError("Текущая схема ТТ не соответствует выбранному режиму. " +
                                  ("MODE1 требует Load." if mode == "mode1" else "MODE2 требует Supply/Grid."))
            if mode == "mode2" and (not math.isfinite(cm) or abs(cm-1) >= .01):
                raise ModbusError("MODE2 требует Compensation Mode = Sequential.")
            if not math.isfinite(cm) or abs(cm-round(cm)) >= .01:
                raise ModbusError("Не удалось подтвердить режим компенсации.")
            other = "mode2" if mode == "mode1" else "mode1"
            groups = {}
            for key in (other, mode):
                for h in HARMONICS:
                    address, bit = mode_register(h, key)
                    groups.setdefault((key, address), []).append((h, bit))
            # Read all affected masks before any write. Clear the opposite mode first.
            snapshots = {address: decode_mode_mask(client.read_input_registers(address, 2))
                         for key, address in groups}
            for (key, address), pairs in groups.items():
                if self._stop.is_set():
                    raise ModbusError("Операция остановлена.")
                current = snapshots[address]
                bits = sum(1 << bit for _, bit in pairs)
                target = current | bits if key == mode else current & ~bits
                words = encode_mode_mask(target)
                if target != current:
                    # Recheck the selected scheme before each actual write, including clearing.
                    self._guard_ct_mode_write(client, mode_register(2, mode)[0], [0, 0])
                    client.write_multiple_registers(address, words)
                actual = list(client.read_input_registers(address, 2))
                r = {"address": address, "words": words, "readback": actual,
                     "record": {"sheet": "Harmonic_Modes", "address": f"0x{address:04X}"},
                     "filter_ref": ("mode_block", (key, tuple((h, key) for h, _ in pairs)), key)}
                results.append(r)
                self._defer_written_group(address)
                if actual != words:
                    raise ModbusError(f"Контрольное чтение {key.upper()} не совпало. Операция остановлена.")
        except (OSError, TimeoutError, ModbusError, ValueError, struct.error) as exc:
            failure = str(exc)
            if isinstance(exc, (OSError, TimeoutError)):
                client.close()
        self.register_write_completed.emit({"bulk_mode_selection": mode, "deferred_event": "finished",
            "results": results, "status_values": status_values, "failure": failure}, not failure,
            failure or "Запись подтверждена.")

    def _write_deferred_batch(self, client, batch):
        written = []
        failure = ""
        for r in batch["requests"]:
            if self._stop.is_set():
                failure = "Операция остановлена"
                break
            try:
                if (r.get("filter_ref") or (None,))[0] == "mode_block":
                    raw = list(client.read_input_registers(r["address"], 2))
                    if len(raw) != 2:
                        raise ModbusError("Неполная маска MODE")
                    value = struct.unpack(">f", struct.pack(">HH", *raw))[0]
                    if not math.isfinite(value) or not 0 <= value <= 0x7FFFFF or value != int(value):
                        raise ModbusError("Некорректная маска MODE")
                    target = int(value)
                    for bit, enabled in r["mode_changes"]:
                        target = target | (1 << bit) if enabled else target & ~(1 << bit)
                    r = dict(r, value=target, words=list(struct.unpack(">HH", struct.pack(">f", float(target)))))
                    if target == int(value):
                        written.append(r)
                        self.register_write_completed.emit(dict(r, deferred_event="ack"), True, "Маска уже совпадает; FC16 пропущен")
                        continue
                self._guard_ct_mode_write(client, r["address"], r["words"])
                client.write_multiple_registers(r["address"], r["words"])
            except (OSError, TimeoutError, ModbusError) as exc:
                failure = f"FC16 {r['address']:#06x}: {exc}; повтор не выполнялся"
                if isinstance(exc, (OSError, TimeoutError)):
                    client.close()
                break
            written.append(r)
            self._defer_written_group(r["address"])
            self.register_write_completed.emit(dict(r, deferred_event="ack"), True, "FC16 принят; ожидается проверка")
        state = dict(batch, written=written, failure=failure)
        if written:
            self._deferred_batch = state
        else:
            self.register_write_completed.emit(dict(state, deferred_event="finished", results=[]), False, failure)

    def _defer_written_group(self, address):
        if 0x2A00 <= address < 0x2A78: group = "CompRate"
        elif address in self.GLOBAL_ANGLES: return
        elif 0x2500 <= address < 0x256A: group = "Phase Angle"
        elif 0x3200 <= address <= 0x3210: group = f"MODE{(address-0x3200)//6+1}"
        elif address in (0x2020, 0x2022): group = "Status"
        else: return
        if group in self._filter_due:
            self._filter_due[group] = time.monotonic() + self.FILTER_SCHEDULE[group][0]

    def __init__(self, host: str, port: int, unit_id: int, timeout: float,
                 interval: float, retries: int, register_records: list[dict] | None = None):
        super().__init__()
        self.host, self.port, self.unit_id = host, port, unit_id
        self.timeout, self.interval, self.retries = timeout, interval, retries
        self.register_records = register_records or []
        self.diagnostic = None
        self._stop = threading.Event()
        self._work_available = threading.Event()
        self._scan_requested = threading.Event()
        self._waveform_capture = threading.Event()
        self._phasor_waveform_capture = threading.Event()
        self._phasor_compensation_capture = threading.Event()
        self._waveform_selection_lock = threading.Lock()
        self._waveform_selection: tuple[str, ...] = ()
        self._deferred_batch = None
        self._register_writes: Queue[dict] = Queue()
        self._priority_register_writes: Queue[dict] = Queue()
        self._priority_register_reads: Queue[dict] = Queue()
        self._next_filter_reads: Queue[dict] = Queue()
        self._report_requests = Queue()
        self._csv_export_requests = Queue()
        self._histogram_requests: Queue[dict] = Queue()
        self._client_lock = threading.Lock()
        self._client: ModbusTCP | None = None
        self.waveform_interval = 2.0
        self.dashboard_waveform_interval = 5.0
        self._dashboard_histogram_kind = "grid_thdi"
        self.dashboard_analog_interval = 1.0
        self.dashboard_status_interval = 5.0
        self._phasor_cycle_number = 0
        self._active_page = 0
        self._page_token = (0, 0)
        self._filter_due = {}
        self._filter_initialized_token = None
        self._last_filter_page_read = 0.0
        self._parameter_scan_due = 0.0
        self._parameter_auto_enabled = False
        self.parameter_interval = 5.0
        self._interval_updates = Queue()

    def set_poll_intervals(self, values):
        self._interval_updates.put(dict(values))
        self._work_available.set()

    def _apply_poll_intervals(self):
        while True:
            try: values = self._interval_updates.get_nowait()
            except Empty: return
            old = self.FILTER_SCHEDULE
            self.FILTER_SCHEDULE = {name: (values[name], min(offset, values[name] * .95))
                                    for name, (_, offset) in type(self).FILTER_SCHEDULE.items()}
            now = time.monotonic()
            for name in list(self._filter_due):
                if old[name][0] != self.FILTER_SCHEDULE[name][0]:
                    self._filter_due[name] = now + sum(self.FILTER_SCHEDULE[name])
            if self.parameter_interval != values["Parameters"]:
                self.parameter_interval = values["Parameters"]
                if self._parameter_auto_enabled:
                    self._parameter_scan_due = now + self.parameter_interval
            self.interval = values["General"]
            self.dashboard_waveform_interval = values.get("Dashboard Waveforms Synced", 5.0)
            self.dashboard_analog_interval = values.get("Dashboard Analog", 1.0)
            self.dashboard_status_interval = values.get("Dashboard Status", 5.0)

    def stop(self) -> None:
        self._stop.set()
        with self._client_lock:
            client = self._client
        self._work_available.set()
        if client is not None:
            client.interrupt()

    def set_active_page(self, page_index: int) -> None:
        """Restrict cyclic Modbus polling to data used by the visible page."""
        page_index = int(page_index)
        if page_index == 5 and self._active_page != 5:
            self._filter_due = {}
            self._last_filter_page_read = 0.0  # Read the complete filter page on entry.
        if page_index != self._active_page:
            if self._active_page == 4:
                self._parameter_auto_enabled = False
                self._scan_requested.clear()
            if page_index == 4:
                self._parameter_scan_due = 0.0
            self._page_token = (page_index, self._page_token[1] + 1)
            self._active_page = page_index
            while True:
                try: pending = self._next_filter_reads.get_nowait()
                except Empty: break
                self.register_range_read_completed.emit(pending, False, "Вкладка изменена; запись отменена.")
        self._work_available.set()

    def set_dashboard_histogram_kind(self, kind: str) -> None:
        if kind in ("grid_thdu", "load_thdi", "grid_thdi"):
            self._dashboard_histogram_kind = kind
            self._work_available.set()

    def request_register_scan(self) -> None:
        if self._active_page == 4:
            self._parameter_auto_enabled = True
        self._scan_requested.set()
        self._work_available.set()

    def request_register_write(self, request: dict) -> None:
        """Queue one Modbus write; harmonic-table edits use a priority queue."""
        queued = dict(request)
        if self.diagnostic is not None:
            self.diagnostic.row("write_requested", decoded=queued)
        # Any user-initiated write has priority over cyclic/background reads,
        # regardless of which page originated it.
        self._priority_register_writes.put(queued)
        self._work_available.set()

    def request_register_range_read(self, request: dict) -> None:
        """Queue a targeted FC03 read for fresh source values; serialized on the same TCP worker."""
        if request.get("purpose") in ("comp_rate_source_snapshot", "angle_source_snapshot"):
            self._next_filter_reads.put(dict(request, page_token=self._page_token))
        else:
            self._priority_register_reads.put(dict(request))
        self._work_available.set()

    def request_csv_export(self, request):
        self._csv_export_requests.put(request)
        self._work_available.set()

    def request_report(self, request):
        self._report_requests.put(request)
        self._work_available.set()

    def request_histogram(self, request: dict) -> None:
        """Queue one selected histogram type; all three phases are read in the worker."""
        self._histogram_requests.put(dict(request))
        self._work_available.set()

    def set_waveform_capture_enabled(self, enabled: bool) -> None:
        """Enable periodic reads of selected waveform channels only."""
        if enabled:
            self._waveform_capture.set()
        else:
            self._waveform_capture.clear()
        self._work_available.set()

    def set_phasor_waveform_capture_enabled(self, enabled: bool) -> None:
        """Schedule phasor waveforms in the existing serialized poll loop."""
        if enabled:
            self._phasor_waveform_capture.set()
        else:
            self._phasor_waveform_capture.clear()

    def set_phasor_compensation_capture_enabled(self, enabled: bool) -> None:
        """Include Comp Current blocks in the next serialized phasor capture."""
        if enabled:
            self._phasor_compensation_capture.set()
        else:
            self._phasor_compensation_capture.clear()

    def set_waveform_selection(self, channels: list[str] | tuple[str, ...]) -> None:
        """Set up to three read-only waveform channels for the next sample cycle."""
        selected = tuple(dict.fromkeys(key for key in channels if key in OSCILLOSCOPE_CHANNELS))
        with self._waveform_selection_lock:
            self._waveform_selection = selected

    def set_waveform_interval(self, seconds: float) -> None:
        self.waveform_interval = max(2.0, float(seconds))

    @staticmethod
    def _read_optional_register_block(client: ModbusTCP, start: int, quantity: int) -> list[int] | None:
        for read in (client.read_input_registers, client.read_holding_registers):
            try:
                return read(start, quantity)
            except ModbusError as exc:
                if not str(exc).startswith("Исключение Modbus от устройства"):
                    raise
        return None

    @staticmethod
    def _read_grid_dashboard_block(client: ModbusTCP) -> list[int] | None:
        """Read the nine dashboard values from FC03 in one regular poll request."""
        values, _error = ConnectionWorker._read_grid_dashboard_block_diagnostic(client)
        return values

    @staticmethod
    def _read_grid_dashboard_block_diagnostic(
            client: ModbusTCP) -> tuple[list[int] | None, str | None]:
        """Same FC03 request as before, with its failure reason retained for diagnostics."""
        try:
            values = client.read_holding_registers(0x0076, 18)
        except ModbusError as exc:
            if str(exc).startswith("Исключение Modbus от устройства"):
                return None, str(exc)
            raise
        if len(values) != 18:
            return None, f"Неполный ответ FC03: получено {len(values)} из 18 регистров"
        return values, None

    @staticmethod
    def _read_waveform_block(client: ModbusTCP, start: int) -> list[int] | None:
        """Read three contiguous byte arrays, preferring the live FC03 map."""
        # The device answers FC04 successfully but returns zero-filled L3 data
        # for some waveform blocks. FC03 returns the live waveform at the same
        # PDU addresses, so it is the preferred table; FC04 remains fallback
        # for firmware that exposes these documented read-only blocks there.
        for read in (client.read_holding_registers, client.read_input_registers):
            result: list[int] = []
            offset = start
            remaining = 192
            try:
                while remaining:
                    quantity = min(125, remaining)
                    result.extend(read(offset, quantity))
                    offset += quantity
                    remaining -= quantity
                return result
            except ModbusError as exc:
                if not str(exc).startswith("Исключение Modbus от устройства"):
                    raise
        return None

    @staticmethod
    def _read_voltage_phase_block(client: ModbusTCP, start: int) -> list[int]:
        """Read exactly one 128-sample phase channel (64 Modbus registers)."""
        errors = []
        for read in (client.read_holding_registers, client.read_input_registers):
            try:
                registers = read(start, 64)
                if len(registers) != 64:
                    raise ModbusError(
                        f"Неполный блок осциллограммы 0x{start:04X}: получено {len(registers)} из 64 регистров"
                    )
                return registers
            except ModbusError as exc:
                errors.append(str(exc))
        raise ModbusError("; ".join(errors))

    def _read_voltage_phase_waveforms(self, client: ModbusTCP):
        return self._read_three_phase_waveforms(client, VOLTAGE_PHASE_WAVEFORM_ADDRESSES, "U")

    def _read_three_phase_waveforms(self, client: ModbusTCP, addresses, signal_name: str):
        channels: dict[str, list[int] | None] = {}
        intervals: dict[str, tuple[float, float]] = {}
        durations_ms: dict[str, float] = {}
        errors: dict[str, str] = {}
        for phase, address in zip(("L1", "L2", "L3"), addresses):
            started_at = time.time()
            started = time.perf_counter()
            try:
                channels[phase] = self._read_voltage_phase_block(client, address)
            except (OSError, TimeoutError) as exc:
                self.phasor_capture_failed.emit(f"{signal_name} {phase}: ошибка чтения осциллограммы 0x{address:04X}: {exc}")
                raise
            except ModbusError as exc:
                channels[phase] = None
                errors[phase] = str(exc)
            finished = time.perf_counter()
            finished_at = time.time()
            intervals[phase] = (started_at, finished_at)
            durations_ms[phase] = (finished - started) * 1000.0
        return channels, intervals, durations_ms, errors

    def _read_load_current_phase_waveforms(self, client: ModbusTCP):
        """Read the three Load Current channels as independent 64-register requests."""
        return self._read_three_phase_waveforms(client, LOAD_CURRENT_PHASE_WAVEFORM_ADDRESSES, "I")

    @staticmethod
    def _scope_reference_rms(analog_registers: list[int | None] | None, key: str) -> float | None:
        """Return the matching measured RMS value, when the ordinary analog poll has it."""
        if not analog_registers:
            return None
        config = OSCILLOSCOPE_CHANNELS.get(key)
        if not config:
            return None
        rms_addresses = {
            "voltage": (0x0076, 0x0078, 0x007A),
            "load_current": (0x0000, 0x0002, 0x0004),
            "compensation_current": (0x0052, 0x0054, 0x0056),
            "grid_current": (0x0028, 0x002A, 0x002C),
        }
        address_set = rms_addresses.get(config["signal"])
        if not address_set:
            return None
        try:
            phase_index = ("L1", "L2", "L3").index(config["phase"])
            address = address_set[phase_index]
            words = analog_registers[address:address + 2]
            if len(words) != 2 or any(value is None for value in words):
                return None
            high, low = int(words[0]), int(words[1])
            if not (0 <= high <= 0xFFFF and 0 <= low <= 0xFFFF):
                return None
            value = struct.unpack(">f", struct.pack(">HH", high, low))[0]
        except (IndexError, TypeError, ValueError, OverflowError, struct.error):
            return None
        return value if math.isfinite(value) and value > 1e-6 else None

    @staticmethod
    def _waveform_peak_to_peak(registers: list[int] | None) -> int | None:
        """Measure variation of the 128 raw Uint8 samples without scaling them."""
        if registers is None or len(registers) != 64:
            return None
        samples = [byte for word in registers for byte in ((word >> 8) & 0xFF, word & 0xFF)]
        return max(samples) - min(samples)

    @staticmethod
    def _read_single_scope_channel(
        client: ModbusTCP, key: str, reference_rms: float | None = None
    ) -> tuple[list[int] | None, dict]:
        """Read one phase block; retry FC04 only when FC03 is flat despite live RMS."""
        config = OSCILLOSCOPE_CHANNELS[key]
        started_at = time.time()
        started = time.perf_counter()
        words = None
        function_code = None
        selected_peak_to_peak = None
        errors = []
        fallback_attempted = False
        fallback_used = False
        fallback_error = None

        for function, read in (("FC03", client.read_holding_registers),
                               ("FC04", client.read_input_registers)):
            try:
                candidate = read(config["address"], 64)
                if len(candidate) != 64:
                    raise ModbusError(f"Неполный ответ: получено {len(candidate)} из 64 регистров")
            except ModbusError as exc:
                errors.append(f"{function}: {exc}")
                if function == "FC04" and words is not None:
                    fallback_error = str(exc)
                continue

            candidate_peak_to_peak = ConnectionWorker._waveform_peak_to_peak(candidate)
            if words is None:
                words = candidate
                function_code = function
                selected_peak_to_peak = candidate_peak_to_peak
                # Keep FC03 as the preferred source when it contains a real trace.
                # Some firmware returns a successful but constant FC03 placeholder;
                # only in that case, and only while the corresponding RMS is live,
                # probe FC04 for an actual waveform.
                if (function == "FC03" and reference_rms is not None
                        and candidate_peak_to_peak == 0):
                    fallback_attempted = True
                    continue
                break

            # A flat FC03 block is retained unless FC04 supplies actual variation.
            if function == "FC04" and candidate_peak_to_peak is not None and candidate_peak_to_peak > 0:
                words = candidate
                function_code = function
                selected_peak_to_peak = candidate_peak_to_peak
                fallback_used = True
            break

        ended = time.perf_counter()
        received_at = time.time()
        flat_with_nonzero_rms = bool(
            reference_rms is not None and selected_peak_to_peak == 0
        )
        return words, {
            "address": config["address"],
            "function": function_code,
            "quantity": 64,
            "sent_at": started_at,
            "received_at": received_at,
            "duration_ms": (ended - started) * 1000.0,
            "register_count": len(words) if words is not None else 0,
            "success": words is not None,
            "error": None if words is not None else "; ".join(errors),
            "fallback_attempted": fallback_attempted,
            "fallback_used": fallback_used,
            "fallback_error": fallback_error,
            "sample_peak_to_peak": selected_peak_to_peak,
            "reference_rms": reference_rms,
            "flat_with_nonzero_rms": flat_with_nonzero_rms,
        }

    def _read_register_catalog(self, client: ModbusTCP, records=None) -> tuple[dict[str, int | bool], str]:
        # Keep the normal high-rate dashboard poll small. The full map is read
        # only after the operator requests it from the Modbus register page.
        spans: dict[str, list[tuple[int, int]]] = {"FC02": [], "FC04": []}
        for record in (self.register_records if records is None else records):
            if "R" not in str(record.get("access", "")).upper():
                continue
            function = str(record.get("function", ""))
            family = "FC02" if "FC02" in function else "FC04" if "FC03/FC04" in function else None
            if family is None:
                continue
            try:
                address = int(str(record["address"]), 16)
                byte_count = int(record.get("bytes", 0))
            except (KeyError, TypeError, ValueError):
                continue
            if byte_count <= 0 or not record.get("data_type"):
                continue
            quantity = 1 if family == "FC02" else max(1, (byte_count + 1) // 2)
            spans[family].append((address, address + quantity))

        values: dict[str, int | bool] = {}
        errors: list[str] = []
        for family, intervals in spans.items():
            if not intervals:
                continue
            intervals.sort()
            merged: list[list[int]] = []
            for start, end in intervals:
                if merged and start <= merged[-1][1]:
                    merged[-1][1] = max(merged[-1][1], end)
                else:
                    merged.append([start, end])
            # FC04 blocks of 100 are known to work on the live monitor; some
            # firmware returns a malformed/truncated response for 125 words.
            limit = 2000 if family == "FC02" else 100
            for start, end in merged:
                offset = start
                while offset < end and not self._stop.is_set():
                    quantity = min(limit, end - offset)
                    self.register_scan_progress.emit(
                        f"Читаю {family}, адрес 0x{offset:04X}, элементов: {quantity}…"
                    )
                    try:
                        if family == "FC02":
                            reply = client.read_discrete_inputs(offset, quantity)
                        else:
                            # Most catalog entries allow either FC03 or FC04.
                            # Try FC04 first (the regular poll uses it), then
                            # FC03 if firmware rejects or malforms that reply.
                            try:
                                reply = client.read_input_registers(offset, quantity)
                            except ModbusError as input_error:
                                try:
                                    reply = client.read_holding_registers(offset, quantity)
                                except ModbusError as holding_error:
                                    input_is_device_exception = str(input_error).startswith(
                                        "Исключение Modbus от устройства"
                                    )
                                    holding_is_device_exception = str(holding_error).startswith(
                                        "Исключение Modbus от устройства"
                                    )
                                    if quantity > 1 and not (
                                        input_is_device_exception and holding_is_device_exception
                                    ):
                                        # Reduce the block and retry at the same
                                        # address; some firmware has a lower
                                        # per-request limit than the protocol.
                                        limit = max(1, quantity // 2)
                                        continue
                                    errors.append(
                                        f"FC04/FC03 0x{offset:04X}: {input_error} / {holding_error}"
                                    )
                                    offset += quantity
                                    continue
                    except ModbusError as exc:
                        if not str(exc).startswith("Исключение Modbus от устройства"):
                            raise
                        errors.append(f"{family} 0x{offset:04X}: {exc}")
                    else:
                        for index, value in enumerate(reply):
                            values[f"{family}:{offset + index:04X}"] = value
                    offset += quantity
                if self._stop.is_set():
                    break
            if self._stop.is_set():
                break
        summary = f"Карта опрошена: получено точек {len(values)}"
        if self._stop.is_set():
            summary = f"Чтение остановлено: получено точек {len(values)}"
        if errors:
            summary += f"; блоков с ответом-ошибкой {len(errors)}. " + " | ".join(errors[:4])
            if len(errors) > 4:
                summary += " | …"
        return values, summary

    def run(self) -> None:
        client = ModbusTCP(self.host, self.port, self.unit_id, self.timeout)
        with self._client_lock:
            self._client = client
            if self._stop.is_set():
                client.interrupt()
        connected = False
        last_waveform_read = 0.0
        last_page_token = None
        dashboard_index = 0
        dashboard_initial = 4
        dashboard_last = 0.0
        analog_due = status_due = header_due = 0.0
        dashboard_groups = ("harmonics", "load_current", "compensation_current", "grid_current")
        try:
            while not self._stop.is_set():
                self._apply_poll_intervals()
                started = time.monotonic()
                for attempt in range(self.retries + 1):
                    if self._stop.is_set():
                        break
                    stage = "TCP"
                    try:
                        if client.sock is None:
                            self.state_changed.emit("connecting", "Подключение к прибору…")
                            client.connect()
                        if (not self._csv_export_requests.empty() and self._priority_register_writes.empty()
                                and self._register_writes.empty()):
                            request = self._csv_export_requests.get_nowait()
                            try:
                                values, summary = self._read_register_catalog(client, request['records'])
                                if self._stop.is_set():
                                    raise RuntimeError("Чтение прервано")
                                self.csv_export_completed.emit(dict(request=request, values=values))
                            except Exception as exc:
                                self.csv_export_completed.emit(dict(request=request, error=str(exc)))
                            continue
                        if not self._report_requests.empty() and self._priority_register_writes.empty():
                            request = self._report_requests.get_nowait()
                            try:
                                from services.pdf_report import collect
                                snapshot = collect(client, request['selected'], [self.host,self.port,self.unit_id], self._stop.is_set)
                                self.report_completed.emit({'request':request,'snapshot':snapshot})
                            except Exception as exc:
                                self.report_completed.emit({'request':request,'error':str(exc)})
                            continue
                        user_work_processed = False
                        polled_power_status = None
                        try:
                            write_request = self._priority_register_writes.get_nowait()
                        except Empty:
                            try:
                                write_request = self._register_writes.get_nowait()
                            except Empty:
                                write_request = None
                        if write_request is not None and write_request.get("comp_live"):
                            if write_request.get("global_angle_points"):
                                from services.global_angle_points import optimize
                            elif write_request.get("angle_points"):
                                from services.angle_points import optimize
                            else:
                                from services.comp_points import optimize
                            try:
                                result = optimize(client, write_request['config'], lambda: self._stop.is_set() or write_request['cancel'].is_set() or not self._priority_register_writes.empty(), self.comp_progress.emit)
                            except Exception as exc:
                                result = str(exc)
                            self.comp_finished.emit(result)
                            continue
                        if write_request is not None and "power_command" in write_request:
                            target = bool(write_request["power_command"])
                            write_request = None
                            user_work_processed = True
                            try:
                                actual = bool(client.read_discrete_inputs(1, 1)[0])
                                if actual != target:
                                    client.write_multiple_registers(0x2C1E if target else 0x2C20, [0x3F80, 0])
                                actual = bool(client.read_discrete_inputs(1, 1)[0])
                                self.power_status.emit(actual)
                                self.power_result.emit(actual == target, "Состояние подтверждено" if actual == target else "Команда отправлена, состояние пока не подтверждено. Проверьте фильтр.")
                            except (OSError, TimeoutError, ModbusError) as exc:
                                self.power_result.emit(False, f"Команда не подтверждена: {exc}. Автоповтор не выполняется.")
                                raise
                        if write_request is not None and write_request.get("mode3_auto"):
                            h = write_request["harmonic"]
                            result = trial(client, h, write_request["enable"], write_request["config"], self._stop.is_set)
                            self.mode3_auto_completed.emit(h, *result)
                            write_request = None
                            user_work_processed = True
                        if write_request is not None and write_request.get("bulk_mode_selection"):
                            self._write_selected_mode(client, write_request["bulk_mode_selection"])
                            write_request = None
                            user_work_processed = True
                        if write_request is not None and write_request.get("deferred_batch"):
                            self._write_deferred_batch(client, write_request)
                            write_request = None
                            user_work_processed = True
                        if write_request is not None:
                            user_work_processed = True
                            address = int(write_request["address"])
                            words = list(write_request["words"])
                            is_comp_rate_block = (write_request.get("filter_ref") or (None,))[0] == "comp_rate_block"
                            if is_comp_rate_block:
                                chunk_size = 2
                                chunks = [
                                    (offset, words[offset:offset + chunk_size])
                                    for offset in range(0, len(words), chunk_size)
                                ]
                                completed_chunks = 0
                                fc16_durations = []
                                inter_request_wait = 0.0
                                last_fc16_finished = None
                                try:
                                    for offset, chunk in chunks:
                                        if last_fc16_finished is not None:
                                            inter_request_wait += max(0.0, time.perf_counter() - last_fc16_finished)
                                        stage = f"FC16 Comp.Rate 0x{address + offset:04X} / {len(chunk)}"
                                        fc16_started = time.perf_counter()
                                        client.write_multiple_registers(address + offset, chunk)
                                        last_fc16_finished = time.perf_counter()
                                        fc16_durations.append(last_fc16_finished - fc16_started)
                                        completed_chunks += 1
                                except (OSError, TimeoutError) as exc:
                                    write_request["chunks_completed"] = completed_chunks
                                    write_request["chunks_total"] = len(chunks)
                                    self.register_write_completed.emit(
                                        write_request, False,
                                        f"Соединение потеряно при пакетной записи Comp.Rate: "
                                        f"успешно FC16-блоков {completed_chunks}/{len(chunks)}; "
                                        f"последний ответ не получен: {exc}. "
                                        "Часть значений могла примениться; автоматический повтор не выполнялся."
                                    )
                                    raise
                                except ModbusError as exc:
                                    write_request["chunks_completed"] = completed_chunks
                                    write_request["chunks_total"] = len(chunks)
                                    self.register_write_completed.emit(
                                        write_request, False,
                                        f"FC16 отклонён на блоке {completed_chunks + 1}/{len(chunks)}: {exc}. "
                                        "Оставшиеся блоки не отправлялись; автоматический переход на одиночные записи не выполнялся."
                                    )
                                    if not str(exc).startswith("Исключение Modbus от устройства"):
                                        raise
                                else:
                                    write_request["chunks_completed"] = completed_chunks
                                    write_request["chunks_total"] = len(chunks)
                                    stage = "FC03 Comp.Rate readback 0x2A00 / 98"
                                    readback_started = time.perf_counter()
                                    try:
                                        readback = client.read_holding_registers(address, len(words))
                                        write_request["fc03_seconds"] = time.perf_counter() - readback_started
                                    except (OSError, TimeoutError) as exc:
                                        write_request["readback"] = None
                                        self.register_write_completed.emit(
                                            write_request, True,
                                            f"Все {completed_chunks}/{len(chunks)} FC16-блоков подтверждены, "
                                            f"но соединение потеряно при контрольном FC03: {exc}."
                                        )
                                        raise
                                    except ModbusError as exc:
                                        write_request["readback"] = None
                                        self.register_write_completed.emit(
                                            write_request, True,
                                            f"Все {completed_chunks}/{len(chunks)} FC16-блоков подтверждены, "
                                            f"но контрольное чтение FC03 не удалось: {exc}."
                                        )
                                        if not str(exc).startswith("Исключение Modbus от устройства"):
                                            raise
                                    else:
                                        write_request["readback"] = readback
                                        write_request["fc16_durations"] = fc16_durations
                                        write_request["inter_request_wait_seconds"] = inter_request_wait
                                        message = (
                                            f"Подтверждены все {completed_chunks}/{len(chunks)} FC16-блоков "
                                            f"(шаг до 8 регистров); выполнено контрольное FC03 чтение 98 регистров."
                                        )
                                        self.register_write_completed.emit(write_request, True, message)
                            else:
                                stage = f"FC16 0x{address:04X} / {len(words)}"
                                if (write_request.get("filter_ref") or (None,))[0] == "mode_block":
                                    # Fresh FC04 pre-read and bit-level merge protect all untouched bits.
                                    try:
                                        mode_words = client.read_input_registers(address, 2)
                                    except Exception as mode_read_exc:
                                        self.register_write_completed.emit(
                                            write_request, False,
                                            f"FC04 предварительное чтение 0x{address:04X} не выполнено: "
                                            f"{mode_read_exc}. FC16 не отправлялся."
                                        )
                                        raise
                                    if len(mode_words) != 2:
                                        mode_read_exc = ModbusError(
                                            f"FC04 0x{address:04X}: получено {len(mode_words)} из 2 регистров."
                                        )
                                        self.register_write_completed.emit(
                                            write_request, False,
                                            f"{mode_read_exc}. FC16 не отправлялся."
                                        )
                                        raise mode_read_exc
                                    mode_value = struct.unpack(">f", struct.pack(">HH", mode_words[0], mode_words[1]))[0]
                                    if (not math.isfinite(mode_value) or mode_value < 0
                                            or abs(mode_value - round(mode_value)) > 0.001
                                            or round(mode_value) > 0x7FFFFF):
                                        raise ModbusError(f"FC04 0x{address:04X}: некорректная Float32 маска MODE {mode_value!r}.")
                                    fresh_mask = int(round(mode_value))
                                    target_mask = fresh_mask
                                    for bit_index, bit_enabled in write_request.get("mode_changes", []):
                                        if bit_enabled:
                                            target_mask |= (1 << int(bit_index))
                                        else:
                                            target_mask &= ~(1 << int(bit_index))
                                    words = list(struct.unpack(">HH", struct.pack(">f", float(target_mask))))
                                    write_request["before_mask"] = fresh_mask
                                    write_request["value"] = target_mask
                                    write_request["words"] = words
                                fc16_started = time.perf_counter()
                                try:
                                    # A profile may clear an opposite MODE mask, but never enable it.
                                    if not (write_request.get("profile_load") and address in (0x3200, 0x3202, 0x3204, 0x3206, 0x3208, 0x320A) and words == [0, 0]):
                                        self._guard_ct_mode_write(client, address, words)
                                    client.write_multiple_registers(address, words)
                                    write_request["fc16_seconds"] = time.perf_counter() - fc16_started
                                except (OSError, TimeoutError) as exc:
                                    self.register_write_completed.emit(
                                        write_request, False,
                                        f"Ответ FC16 не получен: {exc}. Значение могло примениться; автоматический повтор не выполнялся."
                                    )
                                    raise
                                except ModbusError as exc:
                                    # A device exception is a definitive rejection;
                                    # socket/timeout failures are also reported, but
                                    # the write is never silently retried.
                                    self.register_write_completed.emit(
                                        write_request, False, f"FC16 не подтверждён: {exc}. Повтор не выполнялся."
                                    )
                                    if not str(exc).startswith("Исключение Modbus от устройства"):
                                        raise
                                else:
                                    readback = None
                                    readback_error = None
                                    write_kind = (write_request.get("filter_ref") or (None,))[0]
                                    if write_kind == "comp_rate_block":
                                        read_functions = (client.read_holding_registers,)
                                    elif write_kind == "mode_block":
                                        # MODE readback is explicitly FC04 per the V15.61 implementation.
                                        read_functions = (client.read_input_registers,)
                                    else:
                                        read_functions = (client.read_holding_registers, client.read_input_registers)
                                    readback_started = time.perf_counter()
                                    for read in read_functions:
                                        try:
                                            readback = read(address, len(words))
                                            write_request["readback_seconds"] = time.perf_counter() - readback_started
                                            break
                                        except (OSError, TimeoutError) as exc:
                                            self.register_write_completed.emit(
                                                write_request, True,
                                                f"FC16 подтверждён; соединение потеряно при проверке чтения: {exc}."
                                            )
                                            raise
                                        except ModbusError as exc:
                                            if not str(exc).startswith("Исключение Modbus от устройства"):
                                                readback_error = exc
                                                break
                                    if readback_error is not None:
                                        write_request["readback"] = None
                                        self.register_write_completed.emit(
                                            write_request, True,
                                            f"FC16 подтверждён; чтение для проверки не удалось: {readback_error}."
                                        )
                                        raise readback_error
                                    if readback == words:
                                        message = "FC16 подтверждён; чтение регистра совпало с записанными словами."
                                    elif readback is None:
                                        message = "FC16 подтверждён устройством; карта не разрешила проверить чтение назад."
                                    else:
                                        message = "FC16 подтверждён, но прочитанное значение отличается; проверьте параметр."
                                    write_request["readback"] = readback
                                    self.register_write_completed.emit(write_request, True, message)
                        if write_request is not None:
                            self._defer_written_group(address)
                        # Targeted register reads use this same worker/client and therefore
                        # cannot overlap with writes or cyclic Modbus transactions.
                        try:
                            range_request = self._priority_register_reads.get_nowait()
                        except Empty:
                            range_request = None
                        if range_request is not None and range_request.get("cancel_event") is not None and range_request["cancel_event"].is_set():
                            range_request = None
                        if range_request is not None:
                            user_work_processed = True
                            read_started = time.perf_counter()
                            try:
                                if range_request.get("purpose") == "global_angles_open":
                                    range_request["angle_values"] = self._read_global_angles(client)
                                elif range_request.get("purpose") == "comp_current_settings":
                                    nominal = list(client.read_input_registers(0x2006, 2))
                                    actual = list(client.read_input_registers(0x0052, 6))
                                    if len(nominal) != 2 or len(actual) != 6:
                                        raise ModbusError("Неполное чтение токов фильтра")
                                    range_request["current_words"] = [nominal] + [actual[i:i+2] for i in (0, 2, 4)]
                                elif range_request.get("purpose") == "mode3_reset_snapshot":
                                    range_request["values"] = list(client.read_input_registers(0x320C, 6))
                                elif range_request.get("purpose") == "harmonic_angles_open":
                                    values = {}
                                    for address in range_request["addresses"]:
                                        if range_request["cancel_event"].is_set(): break
                                        words = client.read_input_registers(address, 2)
                                        if len(words) != 2: raise ModbusError("Неполное чтение угла")
                                        values.update({f"FC04:{address+i:04X}": word for i, word in enumerate(words)})
                                    range_request["angle_values"] = values
                                else:
                                    read_values = client.read_holding_registers(
                                        int(range_request["address"]), int(range_request["quantity"])
                                    )
                                    range_request["values"] = list(read_values)
                                range_request["duration_seconds"] = time.perf_counter() - read_started
                                self.register_range_read_completed.emit(
                                    range_request, True, "Адресное чтение FC03 выполнено."
                                )
                            except (OSError, TimeoutError, ModbusError) as exc:
                                self.register_range_read_completed.emit(
                                    range_request, False, f"Адресное чтение FC03 не выполнено: {exc}"
                                )
                                raise

                        # Read only the requested histogram type, all three phases,
                        # plus its three Float32 THD summary registers. This runs on
                        # the serialized Modbus worker, never on the GUI thread.
                        try:
                            histogram_request = (
                                self._histogram_requests.get_nowait()
                                if self._active_page == 3 and not user_work_processed else None
                            )
                        except Empty:
                            histogram_request = None
                        if (histogram_request is not None and not user_work_processed
                                and self._priority_register_writes.empty()):
                            kind = str(histogram_request.get("kind", "grid_thdu"))
                            histogram_map = {
                                "grid_thdu": (0x0B00, 0x0082),
                                "load_thdi": (0x0B78, 0x0006),
                                "grid_thdi": (0x0BF0, 0x002E),
                            }
                            if kind not in histogram_map:
                                self.histogram_completed.emit({"success": False, "error": "Неизвестный тип Histogram.", "request": histogram_request})
                            else:
                                base, thd_base = histogram_map[kind]
                                result = {"success": True, "kind": kind, "request": histogram_request,
                                          "received_at": time.time(), "phases": {}, "thd": {}, "errors": {}}
                                for phase_index, phase in enumerate(("L1", "L2", "L3")):
                                    address = base + phase_index * 0x28
                                    words = None
                                    errors = []
                                    for function, read in (("FC03", client.read_holding_registers),
                                                           ("FC04", client.read_input_registers)):
                                        try:
                                            candidate = read(address, 40)
                                            if len(candidate) != 40:
                                                raise ModbusError(f"Неполный ответ: {len(candidate)}/40 регистров")
                                            words = candidate
                                            break
                                        except ModbusError as exc:
                                            errors.append(f"{function}: {exc}")
                                    if words is None:
                                        result["success"] = False
                                        result["errors"][phase] = "; ".join(errors)
                                        continue
                                    raw_bytes = registers_to_bytes([int(word) for word in words])
                                    result["phases"][phase] = {"address": address, "words": words, "bytes": raw_bytes}
                                    thd_words = None
                                    thd_errors = []
                                    for function, read in (("FC03", client.read_holding_registers),
                                                           ("FC04", client.read_input_registers)):
                                        try:
                                            candidate = read(thd_base + phase_index * 2, 2)
                                            if len(candidate) != 2:
                                                raise ModbusError(f"Неполный Float32: {len(candidate)}/2")
                                            thd_words = candidate
                                            break
                                        except ModbusError as exc:
                                            thd_errors.append(f"{function}: {exc}")
                                    if thd_words is not None:
                                        result["thd"][phase] = thd_words
                                    else:
                                        result["errors"][phase + "_THD"] = "; ".join(thd_errors)
                                if len(result["phases"]) != 3:
                                    result["success"] = False
                                self.histogram_completed.emit(result)
                        # Preserve the known-working read sequence and batch sizes.
                        page_token = self._page_token
                        active_page = page_token[0]
                        page_reader = VisiblePageReader(client, self, page_token)
                        if page_token != last_page_token:
                            last_waveform_read = 0.0
                            last_page_token = page_token
                            dashboard_index = 0
                            dashboard_initial = 4
                            dashboard_last = 0.0
                            analog_due = status_due = header_due = 0.0
                        if (not user_work_processed and self._priority_register_writes.empty()
                                and self._register_writes.empty() and active_page in (0, 1, 2)):
                            poll_started = time.monotonic()
                            refresh_status = active_page != 0 or time.monotonic() >= status_due
                            refresh_analog = active_page != 0 or time.monotonic() >= analog_due
                            if refresh_status:
                                status_started = time.monotonic()
                                stage = "FC02 0x0000 / 75"
                                status = page_reader.read_discrete_inputs(0x0000, 75)
                                polled_power_status = bool(status[1])
                            if refresh_analog:
                                analog_started = time.monotonic()
                                stage = "FC04 0x0000 / 100"
                                analog_read_started_at = time.time()
                                analog = page_reader.read_input_registers(0x0000, 100)
                                analog_read_finished_at = time.time()
                                analog.extend([None] * 62)
                                # Preserve the established FC04 extension for existing
                                # measurements and COSPHI.
                                extended_started_at = time.time()
                                stage = "FC04/FC03 0x0064 / 18"
                                extended_registers = self._read_optional_register_block(page_reader, 0x0064, 18)
                                extended_finished_at = time.time()
                                frequency_registers = None
                                if extended_registers is not None:
                                    analog[0x0064:0x0076] = extended_registers
                                # The new dashboard readings follow the requested FC03
                                # map. They stay in this ordinary poll cycle and do not
                                # change the old extension's function code or values.
                                analog[0x0076:0x0088] = [None] * 18
                                dashboard_grid_started_at = time.time()
                                stage = "FC03 0x0076 / 18"
                                dashboard_grid_registers, dashboard_grid_error = (
                                    self._read_grid_dashboard_block_diagnostic(page_reader)
                                )
                                dashboard_grid_finished_at = time.time()
                                voltage_rms_started_at = dashboard_grid_started_at if dashboard_grid_registers is not None else None
                                voltage_rms_finished_at = dashboard_grid_finished_at if dashboard_grid_registers is not None else None
                                voltage_thd_started_at = dashboard_grid_started_at if dashboard_grid_registers is not None else None
                                voltage_thd_finished_at = dashboard_grid_finished_at if dashboard_grid_registers is not None else None
                                frequency_started_at = dashboard_grid_started_at if dashboard_grid_registers is not None else None
                                frequency_finished_at = dashboard_grid_finished_at if dashboard_grid_registers is not None else None
                                if dashboard_grid_registers is not None:
                                    analog[0x0076:0x0088] = dashboard_grid_registers
                                    frequency_registers = dashboard_grid_registers[6:12]
                                phasor_read_diagnostics = {
                                    "requests": [
                                        {
                                            "source": "RMS токов и другие аналоговые параметры",
                                            "function": "FC04",
                                            "address": 0x0000,
                                            "quantity": 100,
                                            "sent_at": analog_read_started_at,
                                            "received_at": analog_read_finished_at,
                                            "raw_registers": list(analog[:100]),
                                            "success": len(analog) >= 100,
                                            "error": None if len(analog) >= 100 else "Неполный ответ FC04",
                                        },
                                        {
                                            "source": "RMS напряжений, частота и THDU",
                                            "function": "FC03",
                                            "address": 0x0076,
                                            "quantity": 18,
                                            "sent_at": dashboard_grid_started_at,
                                            "received_at": dashboard_grid_finished_at,
                                            "raw_registers": list(dashboard_grid_registers or []),
                                            "success": dashboard_grid_registers is not None,
                                            "error": dashboard_grid_error,
                                        },
                                    ],
                                    "angle_sources": {
                                        "voltage": "Регистр измеренного фундаментального угла не указан в официальной Table A-7; запрос не выполнялся.",
                                        "current": "Регистр измеренного фундаментального угла не указан в официальной Table A-7; запрос не выполнялся.",
                                        "current_voltage": "Не рассчитывается: отсутствуют подтверждённые углы тока и напряжения.",
                                    },
                                }
                                analog_due = max(analog_started + self.dashboard_analog_interval, time.monotonic() + .05)
                            if refresh_status:
                                ct_location = None
                                ct_location_started_at = time.time()
                                ct_location_finished_at = None
                                try:
                                    stage = "FC03/FC04 0x2022 / 2"
                                    ct_location = page_reader.read_input_registers(0x2022, 2)
                                except ModbusError as exc:
                                    if not str(exc).startswith("Исключение Modbus от устройства"):
                                        raise
                                    # The map allows either FC03 or FC04 for settings.
                                    try:
                                        ct_location = None
                                        ct_location = page_reader.read_holding_registers(0x2022, 2)
                                    except ModbusError as holding_exc:
                                        if not str(holding_exc).startswith("Исключение Modbus от устройства"):
                                            raise
                                if ct_location is not None:
                                    ct_location_finished_at = time.time()
                                ct_side = decode_ct_location(ct_location)
                                status_due = max(status_started + self.dashboard_status_interval, time.monotonic() + .05)
                            poll_duration = time.monotonic() - poll_started
                            polled_power_status = bool(status[1])
                            waveform_bundle = None
                            now_monotonic = time.monotonic()
                            with self._waveform_selection_lock:
                                selected_scope_channels = self._waveform_selection if active_page == 2 else ()
                            if (((active_page == 2 and self._waveform_capture.is_set() and selected_scope_channels)
                                 or (active_page == 1 and self._phasor_waveform_capture.is_set()))
                                    and now_monotonic - last_waveform_read >= self.waveform_interval):
                                last_waveform_read = now_monotonic
                                waveform_batch_id = self._phasor_cycle_number + 1
                                oscilloscope_channels = {}
                                oscilloscope_channel_reads = {}
                                phasor_keys = [f"voltage_{phase.lower()}" for phase in ("L1", "L2", "L3")]
                                current_signal = ("grid_current" if ct_side == "grid" else
                                                  "load_current" if ct_side == "load" else None)
                                if current_signal:
                                    phasor_keys.extend(f"{current_signal}_{phase.lower()}" for phase in ("L1", "L2", "L3"))
                                if active_page == 1 and self._phasor_compensation_capture.is_set():
                                    phasor_keys.extend(f"compensation_current_{phase.lower()}" for phase in ("L1", "L2", "L3"))
                                phasor_request_keys = phasor_keys if (
                                    active_page == 1 and self._phasor_waveform_capture.is_set()
                                ) else ()
                                request_keys = tuple(dict.fromkeys(tuple(phasor_request_keys) + tuple(selected_scope_channels)))
                                captured_channels = {}
                                captured_reads = {}
                                for key in request_keys:
                                    words, metadata = self._read_single_scope_channel(page_reader, key, self._scope_reference_rms(analog, key))
                                    metadata["batch_id"] = waveform_batch_id
                                    captured_channels[key] = words
                                    captured_reads[key] = metadata
                                    if key in selected_scope_channels:
                                        oscilloscope_channels[key] = words
                                        oscilloscope_channel_reads[key] = metadata
                                phasor_voltage = {phase: captured_channels.get(f"voltage_{phase.lower()}")
                                                  for phase in ("L1", "L2", "L3")}
                                phasor_current = ({phase: captured_channels.get(f"{current_signal}_{phase.lower()}")
                                                   for phase in ("L1", "L2", "L3")}
                                                  if current_signal else {})
                                phasor_compensation = ({phase: captured_channels.get(f"compensation_current_{phase.lower()}")
                                                        for phase in ("L1", "L2", "L3")}
                                                       if active_page == 1 and self._phasor_compensation_capture.is_set() else {})
                                phasor_reads = {}
                                for phase in ("L1", "L2", "L3"):
                                    phasor_reads[f"U_{phase}"] = captured_reads.get(f"voltage_{phase.lower()}", {})
                                    if current_signal:
                                        phasor_reads[f"I_{phase}"] = captured_reads.get(f"{current_signal}_{phase.lower()}", {})
                                    if self._phasor_compensation_capture.is_set():
                                        phasor_reads[f"Comp_{phase}"] = captured_reads.get(f"compensation_current_{phase.lower()}", {})
                                waveform_bundle = {
                                    "oscilloscope_channels": oscilloscope_channels,
                                    "oscilloscope_channel_reads": oscilloscope_channel_reads,
                                    "scope_capture_active": bool(selected_scope_channels and self._waveform_capture.is_set()),
                                    "measured_at": time.time(),
                                    "waveform_update_interval_seconds": self.waveform_interval,
                                    "device_ip": self.host,
                                    "frequency_registers": list(analog[0x007C:0x0082]),
                                    "frequency_read_at": [dashboard_grid_started_at, dashboard_grid_finished_at],
                                    "phasor_capture_cycle": waveform_batch_id,
                                    "phasor_voltage_waveforms_by_phase": phasor_voltage,
                                    "phasor_current_waveforms_by_phase": phasor_current,
                                    "compensation_current_waveforms_by_phase": phasor_compensation,
                                    "phasor_current_source": ("Grid Current" if ct_side == "grid" else
                                                               "Load Current" if ct_side == "load" else None),
                                    "phasor_channel_reads": phasor_reads,
                                }
                            dashboard_waveform = None
                            if (active_page == 0 and
                                    (dashboard_initial > 0 or time.monotonic() - dashboard_last >= self.dashboard_waveform_interval)
                                    and self._priority_register_writes.empty() and self._register_writes.empty()):
                                group = dashboard_groups[dashboard_index]
                                channels, reads = {}, {}
                                if group == "harmonics":
                                    spectra = {}
                                    kind = self._dashboard_histogram_kind
                                    base = {"grid_thdu": 0x0B00, "load_thdi": 0x0B78, "grid_thdi": 0x0BF0}[kind]
                                    for phase_index, phase in enumerate(("L1", "L2", "L3")):
                                        if self._page_token != page_token or not self._priority_register_writes.empty() or not self._register_writes.empty():
                                            break
                                        address = base + phase_index * 0x28
                                        for read in (page_reader.read_holding_registers, page_reader.read_input_registers):
                                            try:
                                                words = read(address, 40)
                                                if len(words) == 40:
                                                    spectra[phase] = registers_to_bytes(words)
                                                    break
                                            except ModbusError:
                                                continue
                                    if self._page_token == page_token:
                                        dashboard_waveform = {"group": group, "channels": {}, "reads": {}, "spectra": spectra, "kind": kind}
                                else:
                                    for phase in ("l1", "l2", "l3"):
                                        if self._page_token != page_token or not self._priority_register_writes.empty() or not self._register_writes.empty():
                                            break
                                        key = f"{group}_{phase}"
                                        channels[key], reads[key] = self._read_single_scope_channel(page_reader, key, self._scope_reference_rms(analog, key))
                                    if len(channels) == 3 and self._page_token == page_token:
                                        dashboard_waveform = {"group": group, "channels": channels, "reads": reads}
                                dashboard_initial = max(0, dashboard_initial - 1)
                                dashboard_index = (dashboard_index + 1) % len(dashboard_groups)
                                dashboard_last = time.monotonic()
                            phasor_bundle = {
                                "analog_registers": list(analog),
                                "ct_location_registers": list(ct_location) if ct_location is not None else None,
                                "ct_location_read_at": [ct_location_started_at, ct_location_finished_at],
                                "ct_side": ct_side,
                                "current_source": "Grid Current" if ct_side == "grid" else "Load Current" if ct_side == "load" else "Unknown",
                                "phasor_cycle_number": self._phasor_cycle_number,
                                "phasor_timebase_confirmed": False,
                                "phasor_synchronization_confirmed": False,
                                "frequency_registers": frequency_registers,
                                "device_ip": self.host,
                                "measured_at": time.time(),
                                "waveform_measured_at": None,
                                "angle_source_available": False,
                                "phasor_read_diagnostics": phasor_read_diagnostics,
                            }
                            if waveform_bundle is not None:
                                self._phasor_cycle_number += 1
                                phasor_bundle.update({
                                    "voltage_waveforms_by_phase": waveform_bundle["phasor_voltage_waveforms_by_phase"],
                                    "current_waveforms_by_phase": waveform_bundle["phasor_current_waveforms_by_phase"],
                                    "compensation_current_waveforms_by_phase": waveform_bundle["compensation_current_waveforms_by_phase"],
                                    "current_source": waveform_bundle["phasor_current_source"],
                                    "phasor_channel_reads": waveform_bundle["phasor_channel_reads"],
                                    "waveform_measured_at": waveform_bundle["measured_at"],
                                    "waveform_update_interval_seconds": self.waveform_interval,
                                    "frequency_by_phase_registers": waveform_bundle["frequency_registers"],
                                    "frequency_read_at": waveform_bundle["frequency_read_at"],
                                    "phasor_capture_cycle": waveform_bundle["phasor_capture_cycle"],
                                })
                            if self._page_token != page_token:
                                raise PageChanged()
                            self.sample_received.emit({"running": status[1],
                                                       "status_bits": status,
                                                       "analog_registers": analog,
                                                       "ct_location": ct_location,
                                                       "phasor_bundle": phasor_bundle,
                                                       "waveform_bundle": waveform_bundle,
                                                       "dashboard_waveform": dashboard_waveform,
                                                       "analog_fresh": refresh_analog,
                                                       "status_fresh": refresh_status,
                                                       "poll_duration_seconds": poll_duration,
                                                       "received_at": time.time(),
                                                       "source_page": self.PAGE_NAMES[active_page]})
                        elif (not user_work_processed and active_page == 5
                              and self._priority_register_writes.empty() and self._register_writes.empty()):
                            if self._filter_initialized_token != page_token:
                                for group in self.FILTER_SCHEDULE:
                                    stage = "Первичное чтение: " + group
                                    self._read_filter_group(page_reader, group)
                                if self._page_token != page_token:
                                    raise PageChanged()
                                now = time.monotonic()
                                self._filter_due = {name: now + period + offset
                                                    for name, (period, offset) in self.FILTER_SCHEDULE.items()}
                                self._filter_initialized_token = page_token
                                self._read_attached_comp_rate(page_reader)
                            else:
                                now = time.monotonic()
                                due = [name for name, deadline in self._filter_due.items() if deadline <= now]
                                if due:
                                    group = min(due, key=self._filter_due.get)
                                    stage = "Настройка фильтра: " + group
                                    self._filter_due[group] = now + self.FILTER_SCHEDULE[group][0]
                                    self._read_filter_group(page_reader, group)
                                    self._read_attached_comp_rate(page_reader)
                        elif not user_work_processed and active_page == 7:
                            # Only the alarm journal needs live discrete status.
                            # The local event journal (6) never polls the device.
                            stage = "FC02 journal status 0x0000 / 75"
                            status_only = page_reader.read_discrete_inputs(0x0000, 75)
                            polled_power_status = bool(status_only[1])
                            if self._page_token != page_token:
                                raise PageChanged()
                            self.status_only_received.emit(status_only)
                            self.journal_read_completed.emit(f"Вкладка «{self.PAGE_NAMES[active_page]}»: прочитано FC02, {len(status_only)} точек")
                        # Pages 3 (Histogram), 4 (register map), 6 (event journal), and 8 (connection)
                        # do not run unrelated periodic analog/status reads.
                        if (not user_work_processed and self._priority_register_writes.empty()
                                and self._register_writes.empty() and self._page_token == page_token
                                and (((active_page == 4 or active_page == 5) and self._scan_requested.is_set())
                                     or (active_page == 4 and self._parameter_auto_enabled
                                         and time.monotonic() >= self._parameter_scan_due))):
                            self._scan_requested.clear()
                            stage = "чтение карты регистров"
                            try:
                                values, summary = self._read_register_catalog(page_reader)
                                if self._page_token != page_token:
                                    raise PageChanged()
                            except PageChanged:
                                self.journal_read_completed.emit(f"Вкладка «{self.PAGE_NAMES[active_page]}»: чтение остановлено при смене вкладки")
                                self.register_scan_completed.emit({}, "Чтение карты остановлено при смене вкладки.")
                                raise
                            except Exception as exc:
                                # A transport timeout used to escape directly to
                                # the reconnect loop without notifying the UI,
                                # leaving its scan button stuck in the busy state.
                                self.register_scan_completed.emit(
                                    {}, f"Вкладка «{self.PAGE_NAMES[active_page]}»: чтение карты прервано ({stage}): {exc}"
                                )
                                raise
                            else:
                                if active_page == 5:
                                    self._last_filter_page_read = time.monotonic()
                                if active_page == 4:
                                    self._parameter_scan_due = time.monotonic() + self.parameter_interval
                                self.register_scan_completed.emit(values, f"Вкладка «{self.PAGE_NAMES[active_page]}»: {summary}")
                        if user_work_processed:
                            status_due = header_due = 0.0
                        # Header status on every page; no extra analog polling.
                        if not user_work_processed:
                            if polled_power_status is not None:
                                self.power_status.emit(polled_power_status)
                                header_due = time.monotonic() + self.dashboard_status_interval
                            elif time.monotonic() >= header_due:
                                self.power_status.emit(bool(page_reader.read_discrete_inputs(1, 1)[0]))
                                header_due = time.monotonic() + self.dashboard_status_interval
                        if self.diagnostic is not None and not self.diagnostic.closed:
                            result = self.diagnostic.step(client, self.register_records, self._stop.is_set,
                                lambda: not self._priority_register_writes.empty() or not self._register_writes.empty())
                            if result: self.diagnostic_status.emit(result)
                        if not connected:
                            self.state_changed.emit("connected", "Связь установлена; данные читаются")
                            connected = True
                        break
                    except PageChanged:
                        break
                    except (OSError, TimeoutError, ModbusError) as exc:
                        client.close()
                        connected = False
                        analog_due = status_due = header_due = 0.0
                        dashboard_index = 0
                        dashboard_initial = 4
                        dashboard_last = 0.0
                        if self._stop.is_set():
                            break
                        error = f"{stage}: {exc}"
                        if attempt >= self.retries:
                            self.connection_failed.emit(error)
                            self.state_changed.emit("disconnected", "Нет связи — выполняется повторное подключение")
                        else:
                            self._stop.wait(min(0.25 * (attempt + 1), 1.0))
                base_interval = self.interval if self._active_page in (0, 1, 2, 3) else 2.0
                remaining_wait = max(0.05, base_interval - (time.monotonic() - started))
                if self._active_page == 4 and self._parameter_auto_enabled:
                    remaining_wait = min(remaining_wait, max(0.05, self._parameter_scan_due - time.monotonic()))
                if self._active_page == 5:
                    remaining_wait = min(remaining_wait, max(0.05, min(self._filter_due.values(), default=time.monotonic()+1) - time.monotonic()))
                if self._active_page == 0 and connected:
                    remaining_wait = max(.05, min(analog_due, status_due) - time.monotonic())
                if self._active_page == 0 and connected:
                    due = 0.05 if dashboard_initial else max(0.05, dashboard_last + self.dashboard_waveform_interval - time.monotonic())
                    remaining_wait = min(remaining_wait, due)
                # User writes wake the worker immediately instead of waiting for the
                # next cyclic polling interval. The current Modbus transaction is
                # never interrupted and all operations remain serialized.
                if self.diagnostic is not None and not self.diagnostic.closed:
                    remaining_wait = min(remaining_wait, .5)
                self._work_available.wait(remaining_wait)
                self._work_available.clear()
        finally:
            if self.diagnostic is not None and not self.diagnostic.closed:
                self.diagnostic.close("connection stopped")
                self.diagnostic_status.emit("connection stopped")
            if self._deferred_batch is not None:
                batch = self._deferred_batch
                self._deferred_batch = None
                self.register_write_completed.emit(dict(batch, deferred_event="finished", results=[], failure="Связь остановлена до проверки"), False, "Проверка не выполнена")
            while True:
                try:
                    pending_read = (self._next_filter_reads if not self._next_filter_reads.empty() else self._priority_register_reads).get_nowait()
                except Empty:
                    break
                self.register_range_read_completed.emit(
                    pending_read, False, "Опрос остановлен до адресного чтения FC03."
                )
            for pending_queue in (self._priority_register_writes, self._register_writes):
                while True:
                    try:
                        pending_write = pending_queue.get_nowait()
                    except Empty:
                        break
                    self.register_write_completed.emit(
                        dict(pending_write, deferred_event="finished", results=[], failure="Запись отменена") if pending_write.get("deferred_batch") else pending_write, False, "Опрос остановлен до отправки FC16; запись не выполнялась."
                    )
            client.close()
            with self._client_lock:
                self._client = None
            self.state_changed.emit("disconnected", "Отключено")
