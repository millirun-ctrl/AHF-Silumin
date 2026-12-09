"""Independent UI for the experimental six-vector Sinexcel Phasor Engine."""
from __future__ import annotations

import csv
import json
import math
import time
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFileDialog, QDoubleSpinBox, QFrame, QHeaderView, QHBoxLayout, QLabel,
    QApplication, QMessageBox, QPushButton, QPlainTextEdit, QSizePolicy, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from services.phasor_calculator import wrap_degrees
from services.phasor_engine import PhasorEngine
from services.phasor_model import PhasorSnapshot
from services.phasor_quality import QualityThresholds
from services.phasor_sources import (
    COMPENSATION_CURRENT_PHASE_WAVEFORM_ADDRESSES,
    GRID_CURRENT_PHASE_WAVEFORM_ADDRESSES, LOAD_CURRENT_PHASE_WAVEFORM_ADDRESSES,
    VOLTAGE_PHASE_WAVEFORM_ADDRESSES,
)


def _tr(text: str) -> str:
    app = QApplication.instance()
    manager = getattr(app, "interface_language", None) if app is not None else None
    return manager.translate(text) if manager is not None else text


PHASES = ("L1", "L2", "L3")
SIGNALS = (("U", "Напряжение", VOLTAGE_PHASE_WAVEFORM_ADDRESSES, "voltage"),
           ("I", "Ток", None, "current"),
           ("Comp", "Компенсация", COMPENSATION_CURRENT_PHASE_WAVEFORM_ADDRESSES, "compensation"))
COLORS = (QColor("#f2cf36"), QColor("#35c96b"), QColor("#ef4545"))
PHASE_COLORS = dict(zip(PHASES, COLORS))
PEN_STYLES = {"U": Qt.PenStyle.SolidLine, "I": Qt.PenStyle.DashLine,
              "Comp": Qt.PenStyle.DotLine}


class PhasorDiagram(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(300, 290)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.snapshot: PhasorSnapshot | None = None
        self.relative_mode = True
        self.visible = {f"{signal}_{phase}": True for signal, *_ in SIGNALS for phase in PHASES}

    def set_snapshot(self, snapshot: PhasorSnapshot | None):
        self.snapshot = snapshot
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        painter.fillRect(rect, QColor("#202d40"))
        cx, cy = rect.width() / 2, rect.height() / 2
        radius = max(50.0, min(rect.width() * 0.43, rect.height() * 0.43))
        # Color-coded angular sectors: yellow -60..+60, red +60..+180,
        # green +180..+300 (equivalent to -180..-60). Vector colors remain
        # conventionally assigned to L1/L2/L3 independently of the grid.
        sector_colors = (
            (-60, 60, QColor("#f2cf36")),
            (60, 180, QColor("#ef4545")),
            (180, 300, QColor("#35c96b")),
        )
        grid_pen = QPen(QColor(159, 176, 197, 65), 1)
        painter.setPen(grid_pen)
        for fraction in (0.25, 0.5, 0.75, 1.0):
            r = radius * fraction
            painter.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))

        # Color each part of every concentric scale arc by its angular sector.
        for fraction in (0.25, 0.5, 0.75, 1.0):
            r = radius * fraction
            for start_deg, end_deg, color in sector_colors:
                points = []
                for step in range(73):
                    angle = start_deg + (end_deg - start_deg) * step / 72
                    radians = math.radians(angle)
                    points.append(QPointF(cx + r * math.cos(radians),
                                          cy - r * math.sin(radians)))
                arc_pen = QPen(color)
                arc_pen.setWidthF(2.0)
                arc_pen.setCosmetic(True)
                painter.setPen(arc_pen)
                painter.drawPolyline(QPolygonF(points))

        # Thirty-degree spokes inherit the color of the sector they point into.
        for angle in range(0, 360, 30):
            normalized_mid = ((angle + 15 + 180) % 360) - 180
            if -60 <= normalized_mid < 60:
                spoke_color = QColor("#f2cf36")
            elif 60 <= normalized_mid < 180:
                spoke_color = QColor("#ef4545")
            else:
                spoke_color = QColor("#35c96b")
            radians = math.radians(angle)
            spoke_pen = QPen(spoke_color)
            spoke_pen.setWidthF(1.8)
            spoke_pen.setCosmetic(True)
            painter.setPen(spoke_pen)
            painter.drawLine(QPointF(cx, cy), QPointF(cx + radius * math.cos(radians),
                                                       cy - radius * math.sin(radians)))

        # Emphasize the sector boundaries at -60, +60 and 180 degrees.
        boundary_pen = QPen(QColor("#d7e0eb"))
        boundary_pen.setWidthF(2.2)
        boundary_pen.setCosmetic(True)
        painter.setPen(boundary_pen)
        for angle in (-60, 60, 180):
            radians = math.radians(angle)
            painter.drawLine(QPointF(cx, cy), QPointF(cx + radius * math.cos(radians),
                                                       cy - radius * math.sin(radians)))
        painter.setPen(QColor("#a9bbd1"))
        labels = ((0, "0°"), (90, "+90°"), (120, "+120°"), (180, "±180°"), (240, "−120°"), (270, "−90°"))
        for angle, title in labels:
            radians = math.radians(angle)
            x = cx + (radius + 15) * math.cos(radians)
            y = cy - (radius + 15) * math.sin(radians)
            painter.drawText(QRectF(x - 28, y - 10, 56, 20), Qt.AlignmentFlag.AlignCenter, title)
        if self.snapshot is None:
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, _tr("Ожидание измерений"))
            return

        groups = {"U": self.snapshot.voltage, "I": self.snapshot.current,
                  "Comp": self.snapshot.compensation}
        for signal, group in groups.items():
            channels = group.channels
            max_rms = max((item.rms or 0.0 for item in channels.values()), default=0.0)
            if max_rms <= 0:
                continue
            group_radius = radius * (0.88 if signal == "U" else 0.60 if signal == "I" else 0.39)
            for index, phase in enumerate(PHASES):
                key = f"{signal}_{phase}"
                channel = channels.get(phase)
                if (not self.visible.get(key, True) or channel is None or channel.rms is None
                        or channel.rms <= 0):
                    continue
                angle = (channel.phase_relative_deg if self.relative_mode
                         else channel.phase_absolute_deg)
                if angle is None:
                    continue
                length = group_radius * channel.rms / max_rms
                radians = math.radians(angle)
                ex, ey = cx + length * math.cos(radians), cy - length * math.sin(radians)
                pen = QPen(COLORS[index], 4.6 if signal == "U" else 3.8)
                pen.setStyle(PEN_STYLES[signal])
                painter.setPen(pen)
                painter.drawLine(QPointF(cx, cy), QPointF(ex, ey))
                painter.setBrush(COLORS[index])
                # Keep the arrow tip at the original vector endpoint.
                ux, uy = math.cos(radians), -math.sin(radians)
                head = min(18.0, length * 0.48)
                half_width = head * 0.48
                bx, by = ex - head * ux, ey - head * uy
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawPolygon(QPolygonF([
                    QPointF(ex, ey),
                    QPointF(bx - uy * half_width, by + ux * half_width),
                    QPointF(bx + uy * half_width, by - ux * half_width),
                ]))
                painter.setPen(QColor(COLORS[index]))
                painter.drawText(int(ex + 6), int(ey - 5), f"{signal} {phase}")


class PhasorWidget(QWidget):
    compensation_capture_changed = Signal(bool)
    global_angles_requested = Signal()

    def __init__(self, settings=None, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.engine = PhasorEngine()
        self.snapshot: PhasorSnapshot | None = None
        self._last_bundle: dict | None = None
        self._offline_path: str | None = None
        self._build_ui()

    def _setting(self, key: str, default):
        return self.settings.value(f"phasor_engine/{key}", default) if self.settings else default

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        panel = QFrame(); panel.setObjectName("panel")
        outer = QVBoxLayout(panel); outer.setContentsMargins(12, 10, 12, 10); outer.setSpacing(7)
        title = QLabel("ФАЗОР СЕТИ"); title.setObjectName("sectionTitle")
        outer.addWidget(title)

        controls = QHBoxLayout(); controls.setSpacing(6)
        self.relative_button = QPushButton("Относительные углы")
        self.absolute_button = QPushButton("Абсолютные углы")
        for button in (self.relative_button, self.absolute_button):
            button.setCheckable(True); button.setObjectName("toggle")
        self.relative_button.setChecked(True)
        self.relative_button.clicked.connect(lambda: self._set_mode(True))
        self.absolute_button.clicked.connect(lambda: self._set_mode(False))
        controls.addWidget(self.relative_button); controls.addWidget(self.absolute_button)
        self.global_angle_button = QPushButton("Общие смещения углов…")
        self.global_angle_button.clicked.connect(self.global_angles_requested.emit)
        controls.addWidget(self.global_angle_button)
        self.png_button = QPushButton("Сохранить изображение PNG")
        self.png_button.clicked.connect(self.save_png)
        controls.addWidget(self.png_button)
        controls.addStretch(1)
        self.export_button = QPushButton("Сохранить диагностику CSV")
        self.export_button.clicked.connect(self.save_csv)
        self.open_button = QPushButton("Открыть CSV")
        self.open_button.clicked.connect(self.open_csv)
        self.diagnostics_button = QPushButton("Диагностика")
        self.diagnostics_button.clicked.connect(self.show_diagnostics)
        controls.addWidget(self.export_button); controls.addWidget(self.open_button)
        controls.addWidget(self.diagnostics_button)
        outer.addLayout(controls)

        filters = QHBoxLayout(); filters.setSpacing(5)
        filters.addWidget(QLabel("Векторы:"))
        self.vector_checks = {}
        for signal, title_text, _addresses, _rms in SIGNALS:
            for phase in PHASES:
                key = f"{signal}_{phase}"
                check = QCheckBox(f"{signal} {phase}")
                check.setStyleSheet(f"QCheckBox {{ color: {PHASE_COLORS[phase].name()}; }}")
                check.setChecked(signal != "Comp")
                check.toggled.connect(lambda checked, k=key: self._set_vector_visible(k, checked))
                self.vector_checks[key] = check
                filters.addWidget(check)
        self.compensation_checkbox = QCheckBox("Читать Comp Current")
        self.compensation_checkbox.toggled.connect(self.compensation_capture_changed.emit)
        filters.addWidget(self.compensation_checkbox)
        filters.addStretch(1)
        outer.addLayout(filters)

        quality_row = QHBoxLayout(); quality_row.setSpacing(5)
        self.min_amplitude = self._spin("min_amplitude_counts", 1.0, 0.0, 100.0, 1, 0.5, " кодов")
        self.min_snr = self._spin("min_snr_db", 2.0, -20.0, 80.0, 1, 1.0, " дБ")
        self.min_r2 = self._spin("min_r_squared", 0.25, 0.0, 1.0, 2, 0.05, "")
        self.period_tolerance = self._spin("period_tolerance_samples", 1.0, 0.0, 8.0, 1, 0.5, " отсч.")
        self.stability_limit = self._spin("stability_tolerance_deg", 5.0, 0.01, 60.0, 2, 0.25, "°")
        for title_text, widget in (("Мин. амплитуда:", self.min_amplitude), ("Мин. SNR:", self.min_snr),
                                   ("Мин. R²:", self.min_r2), ("Допуск периода:", self.period_tolerance),
                                   ("Стабильность:", self.stability_limit)):
            quality_row.addWidget(QLabel(title_text)); quality_row.addWidget(widget)
        quality_row.addStretch(1)
        outer.addLayout(quality_row)

        body = QHBoxLayout(); body.setSpacing(8)
        self.table = QTableWidget(9, 6)
        self.table.setHorizontalHeaderLabels(["Канал", "RMS", "Угол выборки", "К L1 группы", "I−U (предв.)", "Статус"])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        for col in range(1, 6):
            self.table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumWidth(630)
        for row, (signal, label, _addresses, _rms) in enumerate((entry for entry in SIGNALS for _ in PHASES)):
            phase = PHASES[row % 3]
            values = (f"{label} {phase}", "—", "—", "—", "—", "Нет данных")
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                if col == 0:
                    item.setForeground(PHASE_COLORS[phase])
                    font = item.font(); font.setBold(True); item.setFont(font)
                self.table.setItem(row, col, item)
        self.table.verticalHeader().setDefaultSectionSize(26)
        self.table.setMaximumHeight(9 * 27 + 36)
        self.diagram = PhasorDiagram()
        body.addWidget(self.table, 5); body.addWidget(self.diagram, 4)
        outer.addLayout(body, 1)

        self.status_label = QLabel("Ожидание данных устройства")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("color:#9fb0c5;background:#101a2a;padding:5px")
        self.warning_label = QLabel("I/U и токовые межфазные углы предварительные: синхронность токов с другими захватами не подтверждена.")
        self.warning_label.setWordWrap(True)
        self.warning_label.setStyleSheet("color:#f4bd4f;background:#101a2a;padding:5px")
        outer.addWidget(self.status_label); outer.addWidget(self.warning_label)
        root.addWidget(panel, 1)
        self._threshold_controls = (self.min_amplitude, self.min_snr, self.min_r2, self.period_tolerance)
        for widget in (*self._threshold_controls, self.stability_limit):
            widget.valueChanged.connect(self._recalculate_latest)

    def _spin(self, key, default, minimum, maximum, decimals, step, suffix):
        widget = QDoubleSpinBox()
        widget.setRange(minimum, maximum); widget.setDecimals(decimals)
        widget.setSingleStep(step); widget.setValue(float(self._setting(key, default)))
        widget.setSuffix(suffix); widget.setMaximumWidth(110)
        return widget

    def _thresholds(self):
        return QualityThresholds(self.min_amplitude.value(), self.min_snr.value(),
                                 self.min_r2.value(), self.period_tolerance.value())

    def _set_mode(self, relative: bool):
        self.relative_button.setChecked(relative); self.absolute_button.setChecked(not relative)
        self.diagram.relative_mode = relative
        if self.snapshot is not None:
            self._render_snapshot(self.snapshot)
        self.diagram.update()

    def _set_vector_visible(self, key: str, visible: bool):
        self.diagram.visible[key] = bool(visible)
        self.diagram.update()

    def update_capture(self, bundle: dict):
        self._last_bundle = dict(bundle)
        self.engine.quality_thresholds = self._thresholds()
        self.engine.stability_tolerance_deg = self.stability_limit.value()
        self.snapshot = self.engine.process_capture(self._last_bundle)
        self._render_snapshot(self.snapshot)

    def _recalculate_latest(self, *_):
        if self._last_bundle is None:
            return
        for key, widget in (("min_amplitude_counts", self.min_amplitude), ("min_snr_db", self.min_snr),
                            ("min_r_squared", self.min_r2), ("period_tolerance_samples", self.period_tolerance),
                            ("stability_tolerance_deg", self.stability_limit)):
            if self.settings:
                self.settings.setValue(f"phasor_engine/{key}", widget.value())
        self.update_capture(self._last_bundle)

    def _render_snapshot(self, snapshot: PhasorSnapshot):
        groups = (("U", snapshot.voltage), ("I", snapshot.current), ("Comp", snapshot.compensation))
        row = 0
        for signal, group in groups:
            for phase in PHASES:
                channel = group.channels[phase]
                name = f"{signal} {phase}" if signal != "Comp" else f"Comp {phase}"
                angle = channel.phase_absolute_deg
                rel = channel.phase_relative_deg
                selected_angle = rel if self.diagram.relative_mode else angle
                rms_text = "—" if channel.rms is None else f"{channel.rms:.2f}"
                angle_text = "—" if angle is None else f"{angle:+.2f}°"
                rel_text = "—" if rel is None else f"{rel:+.2f}°"
                voltage_channel = snapshot.voltage.channels[phase]
                iu_shift = (wrap_degrees(channel.phase_absolute_deg - voltage_channel.phase_absolute_deg)
                            if signal == "I" and channel.phase_absolute_deg is not None
                            and voltage_channel.phase_absolute_deg is not None else None)
                iu_text = "—" if iu_shift is None else f"{iu_shift:+.2f}°"
                status = channel.angle_status
                if not channel.quality.get("valid"):
                    status = channel.quality.get("reason", "Нет корректных данных")
                values = (name, rms_text, angle_text, rel_text, iu_text, status)
                for col, value in enumerate(values):
                    item = self.table.item(row, col)
                    item.setText(value)
                    if col == 4 and signal == "I":
                        item.setToolTip("Предварительная оценка I−U. Общая временная привязка токового и напряженческого захватов не подтверждена.")
                    elif col == 2 and signal in ("I", "Comp"):
                        item.setToolTip("Фаза относительно начала собственного waveform-буфера; общая опора с напряжением не подтверждена.")
                    elif col == 3:
                        group_reference = {"U": "U L1", "I": "I L1", "Comp": "Comp L1"}[signal]
                        item.setToolTip(f"Относительный угол рассчитан относительно {group_reference}.")
                    item.setForeground(QColor("#f4bd4f" if col == 5 and "предвар" in value.lower()
                                              or col == 5 and "недостовер" in value.lower()
                                              or col == 5 and "не подтверж" in value.lower()
                                              else "#e8eef7"))
                checkbox = self.vector_checks.get(f"{signal}_{phase}")
                if checkbox:
                    checkbox.setEnabled(signal != "Comp" or bool(channel.raw_registers))
                row += 1
        self.diagram.relative_mode = self.relative_button.isChecked()
        self.diagram.set_snapshot(snapshot)
        voltage_fit = snapshot.voltage.channels["L1"].fit
        timebase = snapshot.voltage.channels["L1"].timebase
        reason = snapshot.voltage.reason
        if snapshot.ct_location is None:
            current_warning = "Не удалось определить положение ТТ: токовый источник не выбран."
        else:
            current_warning = f"Токовый источник: {snapshot.current.name}. Токовые захваты читаются последовательно и предварительны."
        self.status_label.setText(
            f"Цикл {snapshot.cycle or '—'} · Fs={snapshot.sample_rate_hz:.0f} Гц · "
            f"f L1={snapshot.frequencies_hz.get('L1') if snapshot.frequencies_hz.get('L1') is not None else '—'} Гц · "
            f"T={timebase.get('period_ms', 0):.3f} мс · окно={timebase.get('buffer_duration_ms', 0):.3f} мс · "
            f"{timebase.get('expected_cycles', 0):.2f} периода · U: {snapshot.voltage.status} · {reason} · {current_warning}"
        )
        self._engineering_warning = snapshot.i_over_u_status + ". Напряжения синхронны по данным производителя; расчёт углов по waveform остаётся экспериментальным."
        self.warning_label.setText(self._engineering_warning if getattr(self, "_engineering_mode", False) else "Предварительные измерения: синхронность токов и напряжений не подтверждена.")

    def set_engineering_mode(self, enabled):
        self._engineering_mode = enabled
        self.table.setColumnHidden(5, not enabled)
        self.status_label.setVisible(enabled)
        self.warning_label.setVisible(enabled)
        for button in (self.export_button, self.open_button, self.diagnostics_button):
            button.setVisible(enabled)
        self.warning_label.setText(getattr(self, "_engineering_warning", self.warning_label.text()) if enabled else "Предварительные измерения: синхронность токов и напряжений не подтверждена.")

    def capture_failed(self, message: str):
        self.snapshot = None
        self.diagram.set_snapshot(None)
        self.status_label.setText(f"Чтение фазора недостоверно: {message}")
        for row in range(self.table.rowCount()):
            for col in range(1, self.table.columnCount()):
                self.table.item(row, col).setText("Нет данных")

    def mark_stale(self):
        if self.snapshot is not None:
            self.status_label.setText("Данные фазора устарели; векторы временно скрыты.")
            self.diagram.set_snapshot(None)

    def show_diagnostics(self):
        if self.snapshot is None:
            QMessageBox.information(self, "Диагностика фазора", "Нет захвата для диагностики.")
            return
        dialog = QDialog(self); dialog.setWindowTitle("Диагностика источников фазора"); dialog.resize(1000, 720)
        layout = QVBoxLayout(dialog); output = QPlainTextEdit(); output.setReadOnly(True)
        output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        output.setPlainText(json.dumps(self.snapshot.to_dict(), ensure_ascii=False, indent=2))
        layout.addWidget(output)
        buttons = QHBoxLayout(); save = QPushButton("Сохранить CSV"); save.clicked.connect(self.save_csv)
        close = QPushButton("Закрыть"); close.clicked.connect(dialog.accept)
        buttons.addWidget(save); buttons.addStretch(1); buttons.addWidget(close); layout.addLayout(buttons)
        dialog.exec()

    def save_png(self):
        if self.diagram.snapshot is None:
            QMessageBox.information(self, "Фазор сети", "Нет актуальных данных для сохранения.")
            return
        # Capture both widgets before the file dialog can process new samples.
        table = self.table.grab()
        diagram = self.diagram.grab()
        mode = "относительные углы" if self.diagram.relative_mode else "абсолютные углы"
        margin, header, footer = 20, 52, 64
        tw, th = self.table.width(), self.table.height()
        dw, dh = self.diagram.width(), self.diagram.height()
        body_height = max(th, dh)
        width = max(1000, tw + dw + 3 * margin)
        image = QPixmap(width, header + body_height + footer)
        image.fill(QColor("#202d40"))
        painter = QPainter(image)
        try:
            painter.setPen(QColor("#e8eef7"))
            font = painter.font(); font.setPointSize(15); font.setBold(True)
            painter.setFont(font)
            painter.drawText(QRectF(margin, 0, width - 2 * margin, header),
                             Qt.AlignmentFlag.AlignVCenter, f"Фазор сети — {mode}")
            painter.drawPixmap(QRectF(margin, header + (body_height-th)/2, tw, th), table, QRectF(table.rect()))
            painter.drawPixmap(QRectF(2*margin+tw, header + (body_height-dh)/2, dw, dh), diagram, QRectF(diagram.rect()))
            font.setPointSize(10); font.setBold(False); painter.setFont(font)
            painter.setPen(QColor("#f4bd4f"))
            painter.drawText(QRectF(margin, header+body_height+8, width-2*margin, footer-12),
                             Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap,
                             "Предварительные измерения: синхронность токов и напряжений не подтверждена.")
        finally:
            painter.end()
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить фазор", "phasor.png", "PNG (*.png)")
        if path:
            if not path.lower().endswith(".png"):
                path += ".png"
            if not image.save(path, "PNG"):
                QMessageBox.warning(self, "Фазор сети", "Не удалось сохранить изображение.")

    def save_csv(self):
        if self.snapshot is None:
            QMessageBox.information(self, "Диагностика фазора", "Нет захвата для сохранения.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить диагностику фазора", "phasor_diagnostic.csv", "CSV (*.csv)")
        if not path:
            return
        snapshot = self.snapshot
        groups = (("U", snapshot.voltage), ("I", snapshot.current), ("Comp", snapshot.compensation))
        fields = ("cycle", "device_ip", "signal", "source", "phase", "register_address", "register_index",
                  "raw_register_hex", "sample_1_high_byte", "sample_2_low_byte", "sample_index", "sample_uint8",
                  "rms", "frequency_hz", "sample_rate_hz", "frequency_sent_at", "frequency_received_at",
                  "frequency_to_waveform_delta_ms", "waveform_function", "waveform_sent_at", "waveform_received_at",
                  "waveform_duration_ms", "register_count", "read_success", "read_error", "A", "B", "C",
                  "phase_candidate_deg", "phase_relative_deg", "amplitude_peak_counts", "residual_rms_counts",
                  "r_squared", "snr_db", "unique_sample_count", "clipped_sample_count", "minimum_sample",
                  "maximum_sample", "sample_interval_us", "period_ms", "period_samples", "buffer_duration_ms",
                  "expected_cycles", "period_error_samples", "period_tolerance_samples", "timebase_valid", "quality_valid",
                  "quality_status", "quality_reason", "ct_location", "ct_registers", "ct_read_started_at",
                  "ct_read_received_at", "group_synchronization_confirmed", "I_over_U_status")
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields); writer.writeheader()
                for signal, group in groups:
                    for phase, channel in group.channels.items():
                        fit, timebase, quality, meta = channel.fit, channel.timebase, channel.quality, channel.read_metadata
                        regs, samples = channel.raw_registers, channel.samples
                        for index in range(64):
                            word = regs[index] if index < len(regs) else None
                            for point_number in (0, 1):
                                sample_index = index * 2 + point_number
                                sample = samples[sample_index] if sample_index < len(samples) else None
                                writer.writerow({
                                    "cycle": snapshot.cycle, "device_ip": snapshot.device_ip, "signal": signal,
                                    "source": group.name, "phase": phase, "register_address": f"0x{channel.register_address + index:04X}",
                                    "register_index": index, "raw_register_hex": f"0x{word:04X}" if word is not None else "",
                                    "sample_1_high_byte": ((word >> 8) & 255) if word is not None else "",
                                    "sample_2_low_byte": (word & 255) if word is not None else "",
                                    "sample_index": sample_index, "sample_uint8": sample if sample is not None else "",
                                    "rms": channel.rms, "frequency_hz": channel.frequency_hz,
                                    "sample_rate_hz": snapshot.sample_rate_hz,
                                    "frequency_sent_at": channel.frequency_read_at[0],
                                    "frequency_received_at": channel.frequency_read_at[1],
                                    "frequency_to_waveform_delta_ms": meta.get("frequency_to_waveform_delta_ms"),
                                    "waveform_function": meta.get("function"), "waveform_sent_at": meta.get("sent_at"),
                                    "waveform_received_at": meta.get("received_at"), "waveform_duration_ms": meta.get("duration_ms"),
                                    "register_count": meta.get("register_count", len(regs)), "read_success": meta.get("success", bool(regs)),
                                    "read_error": meta.get("error", ""), "A": fit.get("A"), "B": fit.get("B"), "C": fit.get("C"),
                                    "phase_candidate_deg": fit.get("phase_candidate_deg"),
                                    "phase_relative_deg": channel.phase_relative_deg,
                                    "amplitude_peak_counts": fit.get("amplitude_peak_counts"),
                                    "residual_rms_counts": fit.get("residual_rms_counts"), "r_squared": fit.get("r_squared"),
                                    "snr_db": fit.get("snr_db"), "unique_sample_count": fit.get("unique_sample_count"),
                                    "clipped_sample_count": fit.get("clipped_sample_count"),
                                    "minimum_sample": fit.get("minimum_sample"), "maximum_sample": fit.get("maximum_sample"),
                                    "sample_interval_us": timebase.get("sample_interval_us"), "period_ms": timebase.get("period_ms"),
                                    "period_samples": timebase.get("period_samples"),
                                    "buffer_duration_ms": timebase.get("buffer_duration_ms"),
                                    "expected_cycles": timebase.get("expected_cycles"),
                                    "period_error_samples": timebase.get("period_error_samples"),
                                    "period_tolerance_samples": timebase.get("period_tolerance_samples"),
                                    "timebase_valid": timebase.get("valid"), "quality_valid": quality.get("valid"),
                                    "quality_status": channel.angle_status, "quality_reason": quality.get("reason"),
                                    "ct_location": snapshot.ct_location,
                                    "ct_registers": " ".join(f"0x{x:04X}" for x in snapshot.ct_location_registers),
                                    "ct_read_started_at": snapshot.ct_location_read_at[0],
                                    "ct_read_received_at": snapshot.ct_location_read_at[1],
                                    "group_synchronization_confirmed": group.synchronized,
                                    "I_over_U_status": snapshot.i_over_u_status,
                                })
        except OSError as exc:
            QMessageBox.critical(self, "Диагностика фазора", f"Не удалось сохранить CSV: {exc}")
            return
        QMessageBox.information(self, "Диагностика фазора", f"Сохранены Modbus-регистры, Uint8-точки и расчётная диагностика:\n{path}")

    def open_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Открыть диагностику фазора", "", "CSV (*.csv)")
        if not path:
            return
        registers = {key: [] for key in ("U_L1", "U_L2", "U_L3", "I_L1", "I_L2", "I_L3",
                                          "Comp_L1", "Comp_L2", "Comp_L3")}
        frequencies = {phase: None for phase in PHASES}
        rms = {key: [None] * 3 for key in ("voltage", "current", "compensation")}
        reads = {}
        ct_location = None
        ct_registers = None
        cycle = None
        frequency_read_at = (None, None)
        try:
            with open(path, newline="", encoding="utf-8-sig") as stream:
                reader = csv.DictReader(stream)
                for row in reader:
                    signal, phase = row.get("signal", ""), row.get("phase", "")
                    key = f"{signal}_{phase}"
                    if key not in registers:
                        continue
                    index = int(row.get("register_index") or 0)
                    word_text = row.get("raw_register_hex", "").strip()
                    while len(registers[key]) <= index:
                        registers[key].append(None)
                    registers[key][index] = int(word_text, 16) if word_text else None
                    if row.get("frequency_hz"):
                        frequencies[phase] = float(row["frequency_hz"])
                    if row.get("frequency_sent_at") and row.get("frequency_received_at"):
                        frequency_read_at = (float(row["frequency_sent_at"]),
                                             float(row["frequency_received_at"]))
                    group_key = "voltage" if signal == "U" else "current" if signal == "I" else "compensation"
                    if row.get("rms"):
                        rms[group_key][PHASES.index(phase)] = float(row["rms"])
                    ct_location = row.get("ct_location") or ct_location
                    ct_registers = row.get("ct_registers") or ct_registers
                    cycle = row.get("cycle") or cycle
                    reads[key] = {"address": int(row["register_address"], 16) - index,
                                  "function": row.get("waveform_function"),
                                  "sent_at": float(row["waveform_sent_at"]) if row.get("waveform_sent_at") else None,
                                  "received_at": float(row["waveform_received_at"]) if row.get("waveform_received_at") else None,
                                  "duration_ms": float(row["waveform_duration_ms"]) if row.get("waveform_duration_ms") else None,
                                  "register_count": int(row.get("register_count") or 0),
                                  "success": row.get("read_success", "").lower() in ("true", "1"),
                                  "error": row.get("read_error") or None}
        except (OSError, ValueError, KeyError, csv.Error) as exc:
            QMessageBox.critical(self, "Открыть диагностику", f"CSV не удалось прочитать: {exc}")
            return
        to_map = lambda prefix: {phase: registers[f"{prefix}_{phase}"] if len(registers[f"{prefix}_{phase}"]) == 64
                                 and None not in registers[f"{prefix}_{phase}"] else None for phase in PHASES}
        side = ct_location if ct_location in ("load", "grid") else None
        self._offline_path = path
        self.update_capture({"voltage_waveforms_by_phase": to_map("U"),
                             "current_waveforms_by_phase": to_map("I"),
                             "compensation_current_waveforms_by_phase": to_map("Comp"),
                             "frequency_by_phase": frequencies, "ct_side": side,
                             "frequency_read_at": frequency_read_at,
                             "ct_location_registers": [int(v, 16) for v in (ct_registers or "").split() if v.startswith("0x")],
                             "phasor_rms": rms, "phasor_channel_reads": reads,
                             "phasor_capture_cycle": f"CSV {cycle or ''}", "measured_at": time.time(),
                             "device_ip": "CSV"})
        self.status_label.setText(f"Открыты сохранённые диагностические данные: {Path(path).name}. Новые Modbus-запросы не выполнялись.")
