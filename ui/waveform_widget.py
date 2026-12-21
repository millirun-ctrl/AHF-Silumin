from __future__ import annotations

import csv
import math
import struct
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout,
                               QLabel, QMessageBox, QPushButton, QSizePolicy, QVBoxLayout,
                               QSpinBox, QWidget)

from services.waveform_analysis import (OSCILLOSCOPE_CHANNELS, SAMPLES_PER_PHASE,
                                        decode_phase_waveform_block, sample_statistics,
                                        waveform_capture_span)


def _tr(text: str) -> str:
    app = QApplication.instance()
    manager = getattr(app, "interface_language", None) if app is not None else None
    return manager.translate(text) if manager is not None else text


PHASES = ("L1", "L2", "L3")
PHASE_COLORS = (QColor("#ffae36"), QColor("#49d18c"), QColor("#ff6868"))
SIGNALS = {
    "voltage": ("Grid Voltage", "U raw byte code", ("voltage",)),
    "load": ("Load Current", "I raw byte code", ("load_current",)),
    "grid": ("Grid Current", "I raw byte code", ("grid_current",)),
    "compensation": ("Compensation Current", "I raw byte code", ("compensation_current",)),
    "load_grid": ("Load + Grid Current", "I raw byte code", ("load_current", "grid_current")),
    "voltage_load": ("Grid Voltage + Load Current", "Raw byte code", ("voltage", "load_current")),
    "voltage_grid": ("Grid Voltage + Grid Current", "Raw byte code", ("voltage", "grid_current")),
}
SIGNAL_LABELS = {
    "voltage": "Напряжение сети",
    "load_current": "Ток нагрузки",
    "compensation_current": "Ток компенсации",
    "grid_current": "Ток сети",
}


def _float32(registers, address: int) -> float | None:
    if registers is None or address + 1 >= len(registers):
        return None
    words = registers[address:address + 2]
    if any(not isinstance(word, int) or not 0 <= word <= 0xFFFF for word in words):
        return None
    value = struct.unpack(">f", struct.pack(">HH", *words))[0]
    return value if math.isfinite(value) else None


def _rms_register(signal_key: str, phase_index: int) -> int:
    addresses = {
        "voltage": (0x0076, 0x0078, 0x007A),
        "load_current": (0x0000, 0x0002, 0x0004),
        "compensation_current": (0x0052, 0x0054, 0x0056),
        "grid_current": (0x0028, 0x002A, 0x002C),
    }
    return addresses[signal_key][phase_index]


class WaveformCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.frame: dict | None = None
        self.baselines: dict[str, dict] = {}
        self.compare_enabled = False
        self.mode = "voltage"
        self.phases = [True, True, True]
        self.auto_scale = False
        self.view_start = 0.0
        self.view_count = float(SAMPLES_PER_PHASE)
        self.cursor_samples: list[tuple[float, float]] = []
        self._drag_x: float | None = None

    def set_data(self, frame: dict | None, baselines: dict[str, dict] | None = None,
                 compare_enabled: bool = False, mode: str | None = None,
                 phases: list[bool] | None = None, auto_scale: bool | None = None):
        self.frame = frame
        self.baselines = baselines or {}
        self.compare_enabled = compare_enabled
        if mode is not None:
            self.mode = mode
        if phases is not None:
            self.phases = phases
        if auto_scale is not None:
            self.auto_scale = auto_scale
        self.update()

    def _series_for(self, frame: dict, signal_key: str, phase_index: int):
        return (frame.get("waveforms") or {}).get(signal_key, (None, None, None))[phase_index]

    def _visible_series(self):
        signal_keys = SIGNALS.get(self.mode, SIGNALS["voltage"])[2]
        groups = []
        if self.compare_enabled and len(self.baselines) >= 2:
            source_frames = [(name, self.baselines[name]) for name in ("AHF OFF", "AHF ON")
                             if name in self.baselines]
        else:
            source_frames = [("Текущий кадр", self.frame)] if self.frame else []
        for frame_name, frame in source_frames:
            for signal_index, signal_key in enumerate(signal_keys):
                for phase_index, enabled in enumerate(self.phases):
                    if not enabled:
                        continue
                    samples = self._series_for(frame, signal_key, phase_index)
                    if samples:
                        # A zero-filled waveform is not a valid trace when the
                        # corresponding RMS register reports a live signal.
                        # Hide it instead of drawing a plausible-looking zero line.
                        analog = frame.get("analog_registers")
                        rms_value = _float32(analog, _rms_register(signal_key, phase_index))
                        if not any(samples) and rms_value is not None and abs(rms_value) > 1e-6:
                            continue
                        groups.append((frame_name, signal_key, phase_index, samples, signal_index))
        return groups

    def _plot_rect(self) -> QRectF:
        return QRectF(66, 50, max(20, self.width() - 94), max(30, self.height() - 100))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#182638"))
        rect = self._plot_rect()
        groups = self._visible_series()
        selected = SIGNALS.get(self.mode, SIGNALS["voltage"])
        painter.setPen(QColor("#d8e3ef"))
        painter.drawText(12, 20, f"{selected[0]} · {selected[1]} · {_tr('ось X: индекс отсчёта (0–127)')}")
        for index in range(6):
            y = rect.top() + rect.height() * index / 5
            painter.setPen(QPen(QColor(130, 153, 181, 50), 1))
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            painter.setPen(QColor("#92a7c0"))
            painter.drawText(QRectF(4, y - 8, 55, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                             f"{255 - index * 51:.0f}")
        for index in range(9):
            x = rect.left() + rect.width() * index / 8
            painter.setPen(QPen(QColor(130, 153, 181, 38), 1))
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            painter.setPen(QColor("#92a7c0"))
            sample = self.view_start + self.view_count * index / 8
            painter.drawText(QRectF(x - 25, rect.bottom() + 4, 50, 16), Qt.AlignmentFlag.AlignHCenter,
                             f"{sample:.0f}")

        y_min, y_max = 0.0, 255.0
        if self.auto_scale and groups:
            values = [sample for _, _, _, samples, _ in groups
                      for index, sample in enumerate(samples)
                      if self.view_start <= index <= self.view_start + self.view_count]
            if values:
                margin = max(4.0, (max(values) - min(values)) * 0.12)
                y_min, y_max = max(0.0, min(values) - margin), min(255.0, max(values) + margin)
                if y_max - y_min < 1.0:
                    y_min, y_max = 0.0, 255.0
        painter.setPen(QPen(QColor("#b6c8dc"), 1, Qt.PenStyle.DashLine))
        mean_level = 128.0
        if groups:
            means = [sum(g[3]) / len(g[3]) for g in groups]
            mean_level = sum(means) / len(means)
        mean_y = rect.bottom() - (mean_level - y_min) / max(1.0, y_max - y_min) * rect.height()
        painter.drawLine(QPointF(rect.left(), mean_y), QPointF(rect.right(), mean_y))

        if not groups:
            painter.setPen(QColor("#9fb0c5"))
            message = _tr("Блок осциллограммы заполнен нулями, но RMS-регистр показывает сигнал.\n"
                          "Эти отсчёты не отображаются как достоверная осциллограмма."
                          if self.frame else
                          "Осциллограмма ещё не получена\nПодключитесь к фильтру и нажмите «Пуск» для чтения всех четырёх блоков.")
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter,
                             message)
        else:
            for frame_name, signal_key, phase_index, samples, signal_index in groups:
                color = QColor(PHASE_COLORS[phase_index])
                if self.compare_enabled:
                    color.setAlpha(150 if frame_name == "AHF OFF" else 245)
                pen = QPen(color, 1.8 if signal_index == 0 else 1.4)
                if signal_index:
                    pen.setStyle(Qt.PenStyle.DashLine)
                if self.compare_enabled and frame_name == "AHF OFF":
                    pen.setStyle(Qt.PenStyle.DotLine)
                painter.setPen(pen)
                path = QPainterPath()
                first = True
                for index in range(max(0, int(self.view_start)),
                                   min(len(samples), math.ceil(self.view_start + self.view_count) + 1)):
                    x = rect.left() + (index - self.view_start) / max(1.0, self.view_count) * rect.width()
                    y = rect.bottom() - (samples[index] - y_min) / max(1.0, y_max - y_min) * rect.height()
                    if first:
                        path.moveTo(x, y); first = False
                    else:
                        path.lineTo(x, y)
                painter.drawPath(path)
            for index, (cursor, sample_value) in enumerate(self.cursor_samples):
                x = rect.left() + (cursor - self.view_start) / max(1.0, self.view_count) * rect.width()
                painter.setPen(QPen(QColor("#f4bd4f"), 1, Qt.PenStyle.DashLine))
                painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
                painter.setPen(QColor("#f4bd4f"))
                y = rect.bottom() - (sample_value - y_min) / max(1.0, y_max - y_min) * rect.height()
                painter.setBrush(QColor("#f4bd4f"))
                painter.drawEllipse(QPointF(x, y), 4, 4)
                painter.drawText(QPointF(x + 3, rect.top() + 15), f"C{index + 1}: {cursor:.1f}, {sample_value:.1f}")
            if len(self.cursor_samples) == 2:
                painter.setPen(QColor("#f4bd4f"))
                sample_delta = abs(self.cursor_samples[1][0] - self.cursor_samples[0][0])
                code_delta = abs(self.cursor_samples[1][1] - self.cursor_samples[0][1])
                delta_text = f"{_tr('Δ отсчётов:')} {sample_delta:.1f} · {_tr('Δ кода:')} {code_delta:.1f}"
                painter.drawText(QPointF(rect.left() + 8, rect.top() + 16), delta_text)

        legend_y = self.height() - 10
        x = 68
        selected_keys = SIGNALS.get(self.mode, SIGNALS["voltage"])[2]
        for signal_index, signal_key in enumerate(selected_keys):
            for phase_index, enabled in enumerate(self.phases):
                if not enabled:
                    continue
                short_signal = {"voltage": "U", "load_current": "Load",
                                "compensation_current": "Comp", "grid_current": "Grid"}[signal_key]
                name = f"{PHASES[phase_index]} {short_signal}"
                painter.setPen(QPen(PHASE_COLORS[phase_index], 2,
                                    Qt.PenStyle.DashLine if signal_index else Qt.PenStyle.SolidLine))
                painter.drawLine(x, legend_y - 4, x + 17, legend_y - 4)
                painter.setPen(QColor("#c7d6e7"))
                painter.drawText(x + 22, legend_y, name)
                x += 66 if len(name) <= 7 else 76
        if self.compare_enabled and len(self.baselines) >= 2:
            x = min(x, max(70, self.width() - 150))
            painter.setPen(QColor("#aab9cc")); painter.drawText(x, legend_y, _tr("OFF: точечная · ON: сплошная"))
        painter.end()

    def _sample_at(self, x: float) -> float:
        rect = self._plot_rect()
        relative = min(1.0, max(0.0, (x - rect.left()) / rect.width()))
        return min(SAMPLES_PER_PHASE - 1.0, max(0.0, self.view_start + relative * self.view_count))

    def wheelEvent(self, event):
        factor = 0.75 if event.angleDelta().y() > 0 else 1.33
        new_count = min(float(SAMPLES_PER_PHASE), max(8.0, self.view_count * factor))
        anchor = self._sample_at(event.position().x())
        ratio = (anchor - self.view_start) / max(1.0, self.view_count)
        self.view_count = new_count
        self.view_start = min(float(SAMPLES_PER_PHASE) - new_count,
                              max(0.0, anchor - ratio * new_count))
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            sample_index = self._sample_at(event.position().x())
            groups = self._visible_series()
            raw_value = 128.0
            if groups:
                samples = groups[0][3]
                raw_value = float(samples[min(len(samples) - 1, max(0, round(sample_index)))])
            self.cursor_samples.append((sample_index, raw_value))
            if len(self.cursor_samples) > 2:
                self.cursor_samples = [self.cursor_samples[-1]]
            self.update()
        elif event.button() == Qt.MouseButton.MiddleButton:
            self._drag_x = event.position().x()

    def mouseMoveEvent(self, event):
        if self._drag_x is not None and event.buttons() & Qt.MouseButton.MiddleButton:
            delta = (self._drag_x - event.position().x()) / self._plot_rect().width() * self.view_count
            self.view_start = min(float(SAMPLES_PER_PHASE) - self.view_count, max(0.0, self.view_start + delta))
            self._drag_x = event.position().x(); self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton:
            self._drag_x = None

    def reset_view(self):
        self.view_start, self.view_count, self.cursor_samples = 0.0, float(SAMPLES_PER_PHASE), []
        self.update()


class WaveformPanel(QWidget):
    capture_requested = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.frame: dict | None = None
        self.baselines: dict[str, dict] = {}
        self.capture_running = False
        self.compare_enabled = False
        self._full_capture_received = False
        self._capture_duration_started = False
        self.capture_timer = QTimer(self)
        self.capture_timer.setSingleShot(True)
        self.capture_timer.timeout.connect(self._capture_duration_elapsed)

        root = QVBoxLayout(self); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(7)
        toolbar = QHBoxLayout(); toolbar.setSpacing(6)
        self.start_button = QPushButton("Пуск")
        self.stop_button = QPushButton("Стоп"); self.stop_button.setEnabled(False)
        self.start_button.clicked.connect(lambda: self._set_capture(True))
        self.stop_button.clicked.connect(lambda: self._set_capture(False))
        toolbar.addWidget(self.start_button); toolbar.addWidget(self.stop_button)
        toolbar.addWidget(QLabel("Время захвата:"))
        self.capture_duration_combo = QComboBox()
        for caption, seconds in (("10 с", 10), ("30 с", 30), ("1 мин", 60),
                                 ("5 мин", 300), ("Без ограничения", 0)):
            self.capture_duration_combo.addItem(caption, seconds)
        self.capture_duration_combo.setCurrentIndex(1)
        toolbar.addWidget(self.capture_duration_combo)
        self.mode_combo = QComboBox()
        for key, (label_text, _unit, _signals) in SIGNALS.items():
            self.mode_combo.addItem(label_text, key)
        self.mode_combo.currentIndexChanged.connect(self._refresh)
        toolbar.addWidget(self.mode_combo, 1)
        self.auto_button = QPushButton("Автомасштаб")
        self.auto_button.setCheckable(True); self.auto_button.toggled.connect(self._refresh)
        toolbar.addWidget(self.auto_button)
        self.reset_button = QPushButton("Сбросить вид")
        self.reset_button.clicked.connect(self.canvas_reset)
        toolbar.addWidget(self.reset_button)
        root.addLayout(toolbar)

        controls = QHBoxLayout(); controls.setSpacing(8)
        controls.addWidget(QLabel("Фазы:"))
        self.phase_checks = []
        for phase in PHASES:
            check = QCheckBox(phase); check.setChecked(True); check.stateChanged.connect(self._refresh)
            self.phase_checks.append(check); controls.addWidget(check)
        self.save_state_combo = QComboBox(); self.save_state_combo.addItems(["AHF OFF", "AHF ON"])
        controls.addWidget(self.save_state_combo)
        self.save_state_button = QPushButton("Сохранить кадр")
        self.save_state_button.clicked.connect(self._save_state_frame); controls.addWidget(self.save_state_button)
        self.compare_check = QCheckBox("Сравнить OFF/ON")
        self.compare_check.setEnabled(False); self.compare_check.stateChanged.connect(self._refresh)
        controls.addWidget(self.compare_check)
        controls.addStretch(1)
        self.csv_button = QPushButton("Экспорт CSV"); self.csv_button.clicked.connect(self.export_csv); controls.addWidget(self.csv_button)
        self.open_button = QPushButton("Открыть CSV"); self.open_button.clicked.connect(self.open_csv); controls.addWidget(self.open_button)
        self.png_button = QPushButton("Сохранить PNG"); self.png_button.clicked.connect(self.export_png); controls.addWidget(self.png_button)
        root.addLayout(controls)

        self.canvas = WaveformCanvas(); root.addWidget(self.canvas, 1)
        self.info_label = QLabel("Ожидание данных. Сырые отсчёты отображаются в кодах 0–255; карта не указывает пересчёт в В/А или временную сетку.")
        self.info_label.setWordWrap(True); self.info_label.setStyleSheet("color:#9fb0c5;font-size:10px")
        root.addWidget(self.info_label)
        self.stats_label = QLabel("Метрики по отсчётам появятся после получения блока.")
        self.stats_label.setWordWrap(True); self.stats_label.setStyleSheet("color:#c7d6e7;font-size:10px")
        root.addWidget(self.stats_label)
        self.status_label = QLabel("Сравнение разных блоков не подтверждает синхронность: общая временная метка/номер выборки в карте не указаны.")
        self.status_label.setWordWrap(True); self.status_label.setStyleSheet("color:#f4bd4f;font-size:10px")
        root.addWidget(self.status_label)

    def _set_capture(self, enabled: bool):
        enabled = bool(enabled)
        if enabled == self.capture_running:
            return
        self.capture_running = enabled
        self.capture_timer.stop()
        self._capture_duration_started = False
        self.start_button.setEnabled(not enabled)
        self.stop_button.setEnabled(enabled)
        self.capture_duration_combo.setEnabled(not enabled)
        if enabled:
            duration = self.capture_duration_combo.currentData()
            duration_text = "без ограничения" if not duration else f"{duration} с после получения первого полного кадра"
            self.status_label.setText(
                f"Захват запущен: {duration_text}. Ожидаю полный набор блоков в цикле Modbus (интервал 5 с); читаются только регистры R."
            )
        else:
            self.status_label.setText("Расширенный захват четырёх блоков остановлен; обычный опрос и данные фазора продолжаются. Последний полный кадр оставлен на экране.")
        self.capture_requested.emit(enabled)

    def _capture_duration_elapsed(self):
        if self.capture_running:
            self._set_capture(False)
            self.status_label.setText("Выбранное время захвата завершено; последний кадр оставлен на экране.")

    def _snapshot(self) -> dict | None:
        if self.frame is None:
            return None
        return {**self.frame, "waveforms": {key: tuple(tuple(p) if p is not None else None for p in phases)
                                             for key, phases in self.frame["waveforms"].items()}}

    def _save_state_frame(self):
        state = self.save_state_combo.currentText()
        snapshot = self._snapshot()
        if snapshot is None:
            self.status_label.setText("Нет кадра для сохранения. Сначала получите waveform-выборку.")
            return
        self.baselines[state] = snapshot
        ready = len(self.baselines) == 2
        self.compare_check.setEnabled(ready)
        self.status_label.setText(f"Кадр сохранён как {state}. Сравнение OFF/ON доступно, когда сохранены оба состояния.")
        self._refresh()

    def set_frame(self, bundle: dict, ahf_running: bool | None = None):
        blocks = bundle.get("waveforms") or {}
        decoded = {}
        from services.waveform_analysis import decode_waveform_block
        for key, registers in blocks.items():
            decoded[key] = decode_waveform_block(registers)
        complete = all(decoded.get(key) is not None for key in SIGNAL_LABELS)
        if self.capture_running and not complete:
            missing = ", ".join(SIGNAL_LABELS[key] for key in SIGNAL_LABELS if decoded.get(key) is None)
            self.status_label.setText(f"Полный кадр ещё не получен: нет блока {missing}. Жду следующий цикл; предыдущий кадр сохранён.")
            return
        if self.capture_running and complete and not self._capture_duration_started:
            duration = self.capture_duration_combo.currentData()
            if duration:
                self.capture_timer.start(int(duration) * 1000)
            self._capture_duration_started = True
        if self._full_capture_received and not complete:
            return
        intervals = bundle.get("waveform_intervals") or {}
        span = waveform_capture_span(intervals)
        analog = bundle.get("analog_registers")
        frequency = [_float32(analog, address) for address in (0x007C, 0x007E, 0x0080)]
        ct_ratio_words = bundle.get("ct_ratio_registers")
        ct_ratio = None
        if ct_ratio_words and len(ct_ratio_words) >= 2:
            ct_ratio = _float32([None] * 0x2002 + list(ct_ratio_words), 0x2002)
        self.frame = {
            "waveforms": decoded,
            "raw_registers": blocks,
            "waveform_intervals": intervals,
            "captured_at": bundle.get("measured_at", 0),
            "waveform_span": span,
            "ct_location": bundle.get("ct_side") or "UNKNOWN",
            "ct_ratio": ct_ratio,
            "device_ip": bundle.get("device_ip"),
            "update_interval": bundle.get("waveform_update_interval_seconds", 5.0),
            "frequency": frequency,
            "ahf_running": ahf_running,
            "analog_registers": analog,
        }
        self._full_capture_received = self._full_capture_received or complete
        if ahf_running is not None:
            self.save_state_combo.setCurrentText("AHF ON" if ahf_running else "AHF OFF")
        self._refresh()

    def mark_stale(self, text: str):
        if self.frame is not None:
            self.status_label.setText(f"{text} · на экране оставлен последний кадр без обновления.")

    def refresh_freshness(self):
        if self.frame is not None and self.frame.get("captured_at"):
            age = max(0.0, datetime.now().timestamp() - float(self.frame["captured_at"]))
            if age > 10.0:
                self.status_label.setText(f"Нет новых данных {age:.0f} с · сохранён последний кадр, он устарел.")

    def stop_after_disconnect(self):
        self._set_capture(False)
        self.capture_duration_combo.setEnabled(True)
        self.mark_stale("Связь потеряна")

    def _refresh(self, *_):
        if not hasattr(self, "canvas"):
            return
        mode = self.mode_combo.currentData() if hasattr(self, "mode_combo") else "voltage"
        phases = [check.isChecked() for check in getattr(self, "phase_checks", [])]
        compare = bool(getattr(self, "compare_check", None) and self.compare_check.isChecked())
        self.canvas.set_data(self.frame, self.baselines, compare, mode, phases,
                             self.auto_button.isChecked() if hasattr(self, "auto_button") else False)
        if self.frame is None:
            self.stats_label.setText("Метрики по отсчётам появятся после получения блока.")
            return
        signal_keys = SIGNALS.get(mode, SIGNALS["voltage"])[2]
        lines = []
        for key in signal_keys:
            phase_data = (self.frame.get("waveforms") or {}).get(key)
            if phase_data is None:
                lines.append(f"{SIGNAL_LABELS[key]}: блок не получен")
                continue
            reg_addresses = {"voltage": (0x0076, 0x0078, 0x007A),
                             "load_current": (0x0000, 0x0002, 0x0004),
                             "grid_current": (0x0028, 0x002A, 0x002C),
                             "compensation_current": (0x0052, 0x0054, 0x0056)}[key]
            unit = "В" if key == "voltage" else "А"
            analog_values = [_float32(self.frame.get("analog_registers"), address) for address in reg_addresses]
            phase_parts = []
            for index, phase in enumerate(PHASES):
                samples = phase_data[index]
                stats = sample_statistics(samples)
                rms_register = analog_values[index]
                if stats is None:
                    phase_parts.append(f"{phase}: нет данных")
                elif not any(samples) and rms_register is not None and abs(rms_register) > 1e-6:
                    phase_parts.append(f"{phase}: waveform-коды нулевые при RMS рег. {rms_register:.2f} {unit} · адрес/данные недостоверны")
                else:
                    rms_text = f" · RMS рег. {rms_register:.2f} {unit}" if rms_register is not None else ""
                    phase_parts.append(f"{phase}: N={stats['count']} raw RMS={stats['rms_ac']:.1f} code, peak={stats['peak_ac']:.1f}, min/max={stats['min']:.0f}/{stats['max']:.0f}{rms_text}")
            lines.append(f"{SIGNAL_LABELS[key]}: " + " | ".join(phase_parts))
        freq = self.frame.get("frequency") or [None] * 3
        freq_text = " / ".join(f"{v:.2f}" if v is not None else "—" for v in freq)
        captured = self.frame.get("captured_at")
        stamp = datetime.fromtimestamp(captured).strftime("%H:%M:%S") if captured else "—"
        span = self.frame.get("waveform_span")
        span_text = f"{span * 1000:.0f} мс между началом/окончанием блоков" if span is not None else "неполный временной охват"
        ratio = self.frame.get("ct_ratio")
        device_ip = self.frame.get("device_ip") or "IP не указан"
        interval = self.frame.get("update_interval", 5.0)
        self.info_label.setText(f"Modbus TCP {device_ip} · кадр {stamp} · обновление {interval:g} с · CT Location {self.frame.get('ct_location','UNKNOWN')} · CT Ratio {ratio if ratio is not None else 'не прочитан'} · Grid Frequency {freq_text} Hz (регистры) · {span_text}.")
        self.stats_label.setText("\n".join(lines))

    def canvas_reset(self):
        self.canvas.reset_view()

    def export_csv(self):
        if self.frame is None:
            QMessageBox.information(self, "Нет данных", "Сначала получите хотя бы одну waveform-выборку.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт осциллограммы", "sinexcel_waveform.csv", "CSV (*.csv)")
        if not path:
            return
        frame = self.frame
        with open(path, "w", newline="", encoding="utf-8-sig") as output:
            output.write("# Sinexcel AHF raw waveform; values are original unsigned 8-bit sample codes\n")
            output.write(f"# captured_at_epoch,{frame.get('captured_at','')}\n")
            output.write(f"# ct_location,{frame.get('ct_location','UNKNOWN')}\n")
            ratio_value = frame.get("ct_ratio")
            output.write(f"# ct_ratio,{'' if ratio_value is None else ratio_value}\n")
            output.write(f"# device_ip,{frame.get('device_ip') or ''}\n")
            output.write(f"# update_interval_seconds,{frame.get('update_interval', 5.0)}\n")
            output.write(f"# grid_frequency_hz,{';'.join('' if x is None else str(x) for x in frame.get('frequency',[]))}\n")
            span_value = frame.get("waveform_span")
            output.write(f"# block_read_span_seconds,{'' if span_value is None else span_value}\n")
            for key, interval in frame.get("waveform_intervals", {}).items():
                if interval is not None and len(interval) == 2:
                    output.write(f"# block_{key}_start_epoch,{interval[0]}\n")
                    output.write(f"# block_{key}_end_epoch,{interval[1]}\n")
            writer = csv.writer(output)
            writer.writerow(("signal", "phase", "sample_index", "raw_byte_code"))
            for key, phases in frame["waveforms"].items():
                if phases is None:
                    continue
                for phase, samples in zip(PHASES, phases):
                    if samples is None:
                        continue
                    for index, value in enumerate(samples):
                        writer.writerow((key, phase, index, value))
        self.status_label.setText(f"Исходные отсчёты сохранены: {path}")

    def open_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Открыть осциллограмму CSV", "", "CSV (*.csv)")
        if not path:
            return
        try:
            with open(path, newline="", encoding="utf-8-sig") as source:
                lines = source.readlines()
            metadata = {}
            data_lines = []
            for line in lines:
                if line.startswith("# ") and "," in line:
                    name, value = line[2:].rstrip("\r\n").split(",", 1)
                    metadata[name] = value
                elif line.startswith("signal,") or data_lines:
                    data_lines.append(line)
            rows = csv.DictReader(data_lines)
            values = {key: [[None] * SAMPLES_PER_PHASE for _ in range(3)]
                      for key in SIGNAL_LABELS}
            for row in rows:
                key = row["signal"]
                if key not in values:
                    continue
                phase_index = PHASES.index(row["phase"])
                sample_index = int(row["sample_index"])
                raw = int(row["raw_byte_code"])
                if not 0 <= sample_index < SAMPLES_PER_PHASE or not 0 <= raw <= 255:
                    raise ValueError("sample index/code is out of range")
                values[key][phase_index][sample_index] = raw
            for key, phases in values.items():
                if any(any(value is None for value in phase) for phase in phases):
                    values[key] = None
                else:
                    values[key] = tuple(phases)
            epoch = float(metadata.get("captured_at_epoch", "0") or 0)
            frequency_text = metadata.get("grid_frequency_hz", "").split(";")
            frequency = [float(value) if value else None for value in frequency_text[:3]]
            frequency += [None] * (3 - len(frequency))
            waveform_intervals = {}
            for key in SIGNAL_LABELS:
                start = metadata.get(f"block_{key}_start_epoch")
                end = metadata.get(f"block_{key}_end_epoch")
                waveform_intervals[key] = (float(start), float(end)) if start and end else None
            self.frame = {"waveforms": values, "raw_registers": {},
                          "waveform_intervals": waveform_intervals, "captured_at": epoch,
                          "waveform_span": float(metadata["block_read_span_seconds"])
                          if metadata.get("block_read_span_seconds") else None,
                          "ct_location": metadata.get("ct_location", "UNKNOWN"),
                          "ct_ratio": float(metadata["ct_ratio"]) if metadata.get("ct_ratio") else None,
                          "device_ip": metadata.get("device_ip"),
                          "update_interval": float(metadata.get("update_interval_seconds", "5") or 5),
                          "frequency": frequency, "ahf_running": None, "analog_registers": None}
            self._full_capture_received = all(values.get(key) is not None for key in SIGNAL_LABELS)
            self._refresh()
            self.status_label.setText(f"Загружен сохранённый CSV: {Path(path).name}. Связь с прибором не требуется.")
        except (OSError, ValueError, KeyError, csv.Error) as exc:
            QMessageBox.warning(self, "Ошибка CSV", f"Не удалось прочитать осциллограмму: {exc}")

    def export_png(self):
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить изображение осциллограммы", "sinexcel_waveform.png", "PNG (*.png)")
        if path:
            self.canvas.grab().save(path)
            self.status_label.setText(f"Изображение сохранено: {path}")


class MultiSignalWaveformCanvas(QWidget):
    COLORS = (QColor("#f2cf36"), QColor("#35c96b"), QColor("#ef4545"))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.selections: list[str | None] = [None, None, None]
        self.channels: dict[str, list[int]] = {}
        self.reads: dict[str, dict] = {}
        self.sample_count = SAMPLES_PER_PHASE
        self.axis_mode = "degrees"
        self.engineering_mode = False
        self.compact = False
        self.frequency_hz: float | None = 50.0

    def set_engineering_mode(self, enabled: bool):
        self.engineering_mode = bool(enabled)
        self.update()

    def set_selection(self, selections: list[str | None]):
        self.selections = list(selections[:3]) + [None] * max(0, 3 - len(selections))
        self.update()

    def set_channels(self, channels: dict[str, list[int]], reads: dict[str, dict]):
        # Keep the raw unsigned 8-bit values; conversion to V/A is undocumented.
        self.channels = {key: [float(value) for value in samples]
                         for key, samples in channels.items() if samples}
        self.reads = reads
        self.update()

    def set_axis(self, mode: str, frequency_hz: float | None = None):
        self.axis_mode = mode
        self.frequency_hz = frequency_hz
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.fillRect(self.rect(), QColor("#182638"))
        rect = (QRectF(39, 12, max(20, self.width() - 54), max(30, self.height() - 43)) if self.compact else
                QRectF(64, 24, max(20, self.width() - 84), max(30, self.height() - 54)))
        # Display the waveform as AC content: remove each signal's own DC
        # level, retain every sample, and use a stable -100..+100 code scale.
        y_min, y_max = -100.0, 100.0
        for tick_value in range(-100, 101, 10):
            major = tick_value % 50 == 0
            y = rect.bottom() - (tick_value - y_min) / (y_max - y_min) * rect.height()
            painter.setPen(QPen(QColor(130, 153, 181, 65 if major else 28), 1))
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            if major:
                painter.setPen(QColor("#92a7c0"))
                painter.drawText(QRectF(2, y - 9, 32 if self.compact else 54, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                                 f"{tick_value:.0f}")
        sample_ticks = (0, 32, 64, 96, 127)
        degrees_per_sample = (360.0 * self.frequency_hz * 0.0003125
                              if self.axis_mode == "degrees" and self.frequency_hz else 0.0)
        ticks = [(float(tick), f"{tick * degrees_per_sample:.0f}°" if degrees_per_sample else
                  f"{tick * 0.3125:.1f}" if self.axis_mode == "time" else str(tick))
                 for tick in sample_ticks]
        if self.compact:
            ticks = [(0., "0°")] + [(a / degrees_per_sample, f"{a}°") for a in range(120, 721, 120) if degrees_per_sample and a / degrees_per_sample <= 127] if degrees_per_sample else [(0., "0"), (64., "64"), (127., "127")]
        if degrees_per_sample > 0 and not self.compact:
            for angle in (120, 240):
                sample = angle / degrees_per_sample
                if 0 < sample < 127 and all(abs(sample - t) > 0.5 for t, _ in ticks):
                    ticks.append((sample, f"{angle}°"))
        for tick, label in sorted(ticks):
            x = rect.left() + rect.width() * tick / 127
            painter.setPen(QPen(QColor(130, 153, 181, 45), 1))
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            painter.setPen(QColor("#92a7c0"))
            painter.drawText(QRectF(x - 25, rect.bottom() + 3, 50, 16), Qt.AlignmentFlag.AlignHCenter, label)
        painter.setPen(QColor("#c7d6e7"))
        axis_label = ("Время, мс · Δt=0,3125 мс · 128 точек сохранены" if self.axis_mode == "time" else
                      f"Электрические градусы · f={self.frequency_hz:g} Hz · 128 точек сохранены"
                      if self.axis_mode == "degrees" and self.frequency_hz else
                      "Индекс отсчёта (0–127) · сохранён полный буфер")
        if self.engineering_mode:
            painter.drawText(QRectF(64, self.height() - 18, rect.width(), 15),
                             Qt.AlignmentFlag.AlignHCenter, axis_label)

        visible = 0
        legend_x = 40 if self.compact else 70
        legend_y = self.height() - 3
        for slot, key in enumerate(self.selections):
            if not key:
                continue
            samples = self.channels.get(key)
            meta = self.reads.get(key, {})
            if not samples or len(samples) != SAMPLES_PER_PHASE:
                continue
            dc_offset = sum(samples) / len(samples)
            path = QPainterPath()
            for index, value in enumerate(samples):
                x = rect.left() + index * rect.width() / (len(samples) - 1)
                ac_value = value - dc_offset
                y = rect.bottom() - (ac_value - y_min) / (y_max - y_min) * rect.height()
                if index == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            painter.setPen(QPen(self.COLORS[slot], 1.5))
            painter.drawPath(path)
            description = OSCILLOSCOPE_CHANNELS[key]["phase"] if self.compact else OSCILLOSCOPE_CHANNELS[key]["label"]
            if meta.get("error"):
                suffix = " · ошибка чтения"
            elif meta.get("received_at"):
                suffix = f" · {datetime.fromtimestamp(meta['received_at']).strftime('%H:%M:%S')}"
            else:
                suffix = ""
            if self.compact:
                suffix = ""
            painter.setPen(QPen(self.COLORS[slot], 2))
            painter.drawLine(legend_x, legend_y - 5, legend_x + 18, legend_y - 5)
            painter.setPen(QColor("#c7d6e7"))
            painter.drawText(legend_x + 23, legend_y, description + suffix)
            legend_x += min(300, 28 + QFontMetricsF(painter.font()).horizontalAdvance(description + suffix))
            visible += 1

        if not visible and self.engineering_mode:
            painter.setPen(QColor("#9fb0c5"))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter,
                             "Выберите до трёх сигналов и подключитесь к AHF для чтения осциллограмм.")
        painter.end()

class SignalWaveformPanel(QWidget):
    """Three independently selected live waveform channels on Measurements page."""
    selection_changed = Signal(list)
    interval_changed = Signal(float)
    capture_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.frame: dict | None = None
        self.last_update_at: float | None = None
        root = QVBoxLayout(self); root.setContentsMargins(10, 4, 10, 4); root.setSpacing(4)
        self.setObjectName("panel")
        self.setStyleSheet("QWidget#panel { background:#202d40; border:1px solid #35475e; border-radius:9px; }")
        title = QLabel("ОСЦИЛЛОГРАММА ЭЛЕКТРИЧЕСКИХ СИГНАЛОВ")
        title.setStyleSheet("color:#d6e1ee;font-size:12px;font-weight:600;background:#111a29;padding:3px")
        root.addWidget(title)
        self.capture_running = False
        controls = QHBoxLayout(); controls.setSpacing(5)
        self.signal_combos: list[QComboBox] = []
        options = [("None", "")] + [(item["label"], key) for key, item in OSCILLOSCOPE_CHANNELS.items()]
        for slot in range(3):
            color = MultiSignalWaveformCanvas.COLORS[slot].name()
            label = QLabel(f"Сигнал {slot + 1}:")
            label.setStyleSheet(f"color: {color};")
            controls.addWidget(label)
            combo = QComboBox()
            for caption, key in options:
                combo.addItem(caption, key)
            combo.currentIndexChanged.connect(self._selection_changed)
            combo.setFixedHeight(28)
            self.signal_combos.append(combo)
            controls.addWidget(combo, 1)
        controls.addWidget(QLabel("Число Slave:"))
        self.slave_count = QSpinBox()
        self.slave_count.setRange(1, 32)
        self.slave_count.setValue(1)
        self.slave_count.setFixedHeight(28)
        self.slave_count.valueChanged.connect(lambda value: self.interval_changed.emit(2.0 * value))
        controls.addWidget(self.slave_count)
        controls.addWidget(QLabel("Ось X:"))
        self.axis_combo = QComboBox()
        self.axis_combo.addItem("Отсчёты", "sample")
        self.axis_combo.addItem("Время, мс", "time")
        self.axis_combo.addItem("Градусы", "degrees")
        self.axis_combo.setCurrentIndex(self.axis_combo.findData("degrees"))
        self.axis_combo.currentIndexChanged.connect(self._axis_changed)
        self.axis_combo.setFixedHeight(28)
        controls.addWidget(self.axis_combo)
        self.start_button = QPushButton("Пуск")
        self.stop_button = QPushButton("Стоп")
        self.stop_button.setEnabled(False)
        self.start_button.setFixedHeight(28)
        self.stop_button.setFixedHeight(28)
        self.start_button.clicked.connect(self.start_capture)
        self.stop_button.clicked.connect(self.stop_capture)
        controls.addWidget(self.start_button)
        controls.addWidget(self.stop_button)
        self.save_csv_button = QPushButton("Сохранить")
        self.save_csv_button.setFixedHeight(28)
        self.save_csv_button.clicked.connect(self.export_csv)
        controls.addWidget(self.save_csv_button)
        for slot, combo in enumerate(self.signal_combos):
            color = MultiSignalWaveformCanvas.COLORS[slot].name()
            combo.setStyleSheet(f"QComboBox {{ padding: 3px; min-height: 16px; color: {color}; }}")
        for widget in [self.slave_count, self.axis_combo]:
            widget.setStyleSheet("padding: 3px; min-height: 16px;")
        root.addLayout(controls)
        self.canvas = MultiSignalWaveformCanvas()
        root.addWidget(self.canvas, 1)
        self.status_label = QLabel("Ожидание подключения. Выбирайте только каналы, которые нужно читать.")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("color:#f4bd4f;font-size:10px")
        # Keep diagnostics available to the widget logic/tooltips without
        # taking vertical space from the live graph.
        self.status_label.hide()
        self.stats_label = QLabel("Сырые коды UInt8 (0–255), автошкала. Пересчёт в В/А недоступен: формула нормализации не подтверждена.")
        self.stats_label.setWordWrap(True)
        self.stats_label.setStyleSheet("color:#9fb0c5;font-size:10px")
        self.stats_label.hide()

    def selected_channels(self) -> list[str]:
        return [combo.currentData() or "" for combo in self.signal_combos]

    def start_capture(self):
        self.capture_running = True
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.capture_changed.emit(True)
        if not any(self.selected_channels()):
            self.status_label.setText("Выберите каналы для начала чтения осциллограмм.")

    def stop_capture(self):
        self.capture_running = False
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.capture_changed.emit(False)
        self.status_label.setText("Чтение остановлено · показан последний сохранённый кадр.")

    def export_csv(self):
        if not self.frame:
            QMessageBox.information(self, "Экспорт осциллограммы", "Нет полученных данных для сохранения.")
            return
        path, selected_filter = QFileDialog.getSaveFileName(
            self, "Сохранить осциллограмму", "waveform_capture.csv",
            "CSV (*.csv);;PNG (*.png)", "CSV (*.csv)"
        )
        if not path:
            return
        if "PNG" in selected_filter:
            path = str(Path(path).with_suffix(".png"))
            try:
                if not self.canvas.grab().save(path, "PNG"):
                    raise OSError("Qt не смог записать изображение.")
            except OSError as exc:
                QMessageBox.critical(self, "Сохранение осциллограммы", f"Не удалось сохранить PNG: {exc}")
                return
            self.status_label.setText(f"Изображение осциллограммы сохранено: {path}")
            return
        path = str(Path(path).with_suffix(".csv"))
        channels = self.frame.get("oscilloscope_channels") or {}
        reads = self.frame.get("oscilloscope_channel_reads") or {}
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as stream:
                writer = csv.DictWriter(stream, fieldnames=("channel", "register_address", "register_index",
                    "raw_register_hex", "sample_1_high_byte", "sample_2_low_byte", "sent_at", "received_at",
                    "duration_ms", "register_count", "read_success", "error"))
                writer.writeheader()
                for key, words in channels.items():
                    if words is None:
                        continue
                    meta = reads.get(key, {})
                    address = OSCILLOSCOPE_CHANNELS[key]["address"]
                    for index, word in enumerate(words):
                        writer.writerow({"channel": key, "register_address": f"0x{address + index:04X}",
                            "register_index": index, "raw_register_hex": f"0x{word:04X}",
                            "sample_1_high_byte": (word >> 8) & 255, "sample_2_low_byte": word & 255,
                            "sent_at": meta.get("sent_at", ""), "received_at": meta.get("received_at", ""),
                            "duration_ms": meta.get("duration_ms", ""), "register_count": meta.get("register_count", len(words)),
                            "read_success": meta.get("success", False), "error": meta.get("error", "")})
        except OSError as exc:
            QMessageBox.critical(self, "Экспорт осциллограммы", f"Не удалось сохранить CSV: {exc}")
            return
        self.status_label.setText(f"Исходные регистры и декодированные отсчёты сохранены: {path}")

    def _selection_changed(self, *_):
        selections = self.selected_channels()
        self.canvas.set_selection(selections)
        self.selection_changed.emit(selections)

    def _axis_changed(self, *_):
        mode = self.axis_combo.currentData()
        frequency = self.frame.get("grid_frequency_hz") if self.frame else None
        if mode == "degrees" and (frequency is None or frequency <= 0):
            self.canvas.set_axis("degrees", 50.0)
            self.status_label.setText("Частота сети недоступна · шкала рассчитана для 50 Гц.")
            return
        self.canvas.set_axis(mode, frequency)

    def set_frame(self, bundle: dict, ahf_running: bool | None = None):
        self.frame = {**bundle, "captured_at": bundle.get("measured_at")}
        channels = bundle.get("oscilloscope_channels") or {}
        reads = bundle.get("oscilloscope_channel_reads") or {}
        decoded = {}
        for key, registers in channels.items():
            samples = decode_phase_waveform_block(registers)
            if samples is not None:
                decoded[key] = samples
        self.canvas.set_channels(decoded, reads)
        self._axis_changed()
        self.last_update_at = float(bundle.get("measured_at") or datetime.now().timestamp())
        selected = [key for key in self.selected_channels() if key]
        missing = [key for key in selected if key not in decoded]
        intervals = [reads.get(key, {}) for key in selected if reads.get(key, {}).get("received_at")]
        if missing:
            errors = [reads.get(key, {}).get("error") for key in missing if reads.get(key, {}).get("error")]
            self.status_label.setText("Нет полного блока для выбранных каналов: " + ", ".join(
                OSCILLOSCOPE_CHANNELS[key]["label"] for key in missing) +
                ((" · " + "; ".join(errors)) if errors else " · ожидается следующий опрос"))
        elif selected and intervals:
            times = [meta["received_at"] for meta in intervals]
            durations = [meta.get("duration_ms") for meta in intervals if meta.get("duration_ms") is not None]
            span_ms = (max(times) - min(meta["sent_at"] for meta in intervals)) * 1000.0
            duration_text = ", ".join(f"{value:.0f} мс" for value in durations)
            voltage_phase_set = set(selected) == {"voltage_l1", "voltage_l2", "voltage_l3"}
            sync_text = ("синхронность между тремя Grid Voltage фазами подтверждена производителем" if voltage_phase_set
                         else "каналы читаются последовательно; синхронность не подтверждена")
            self.status_label.setText(
                f"Получено {len(selected)} выбранных сигналов · {sync_text}. "
                f"Разброс блоков {span_ms:.0f} мс" + (f" · длительность запроса {duration_text}" if duration_text else ""))
        elif selected:
            self.status_label.setText("Ожидание выбранных каналов в следующем цикле опроса Modbus.")
        else:
            self.status_label.setText("Сигналы не выбраны · дополнительные waveform-запросы не выполняются.")

    def refresh_freshness(self):
        if self.last_update_at is not None and datetime.now().timestamp() - self.last_update_at > 10:
            self.status_label.setText("Осциллограмма устарела · оставлены последние данные без обновления.")

    def stop_after_disconnect(self):
        self.status_label.setText("Связь потеряна · оставлены последние данные без обновления.")