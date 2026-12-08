from __future__ import annotations

from PySide6.QtCore import Qt, QRectF
from time import monotonic
from PySide6.QtGui import QColor, QPainter, QPen, QFont
from PySide6.QtWidgets import QWidget


PHASE_COLORS = {
    "L1": QColor("#f2cf36"),
    "L2": QColor("#35c96b"),
    "L3": QColor("#ef4545"),
}


class HistogramChart(QWidget):
    """Three-phase raw-byte diagnostic chart; not an amplitude/harmonic decoder."""
    def __init__(self, parent=None, compact=False):
        super().__init__(parent)
        self.compact = compact
        self.setMinimumHeight(110 if compact else 330)
        self.setMinimumWidth(150 if compact else 300)
        self.scale_period = 5.0
        self.scale_max = 20
        self.scale_updated = None
        self.setAutoFillBackground(False)
        self.values = {"L1": [], "L2": [], "L3": []}
        self.visible_indices = list(range(1, 51))
        self.show_values = False
        self.setToolTip("Диагностический просмотр сырых байтов. Привязка к гармоникам и масштаб пока не подтверждены.")

    def set_data(self, values: dict[str, list[int]], indices: list[int], show_values: bool = False):
        self.values = {phase: list(values.get(phase, [])) for phase in ("L1", "L2", "L3")}
        self.visible_indices = list(indices)
        self.show_values = show_values
        self.setMinimumWidth(150 if self.compact else 72 + (45 if show_values else 18) * len(indices))
        self._update_scale()
        self.update()

    def set_scale_period(self, seconds):
        self.scale_period = float(seconds)
        self.scale_updated = None
        self._update_scale()
        self.update()

    def _update_scale(self):
        peak = max((data[i-1] for data in self.values.values()
                    for i in self.visible_indices if 0 < i <= len(data)), default=0)
        self.scale_max = max(0, peak) + 20
        self.scale_updated = monotonic()

    def sizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(300, 160) if self.compact else QSize(1000, 360)

    def minimumSizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(self.minimumWidth(), 110 if self.compact else 330)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#182638"))
        left, top, bottom = (30, 12, 26) if self.compact else (54, 34, 48)
        plot_h = max(40 if self.compact else 100, self.height() - top - bottom)
        plot_w = max(100, self.width() - left - 18)
        if self.compact:
            font = QFont(painter.font()); font.setPixelSize(9); painter.setFont(font)
        # Label every horizontal scale line. Use finer intervals for small
        # ranges and wider intervals for large ranges to keep the scale readable.
        scale_limit = max(1, int(self.scale_max))
        if scale_limit <= 50:
            tick_step = 5
        elif scale_limit <= 100:
            tick_step = 10
        else:
            tick_step = 50
        ticks = list(range(0, scale_limit + 1, tick_step))
        if not ticks or ticks[-1] != self.scale_max:
            ticks.append(self.scale_max)
        label_font = QFont(painter.font())
        label_font.setPixelSize(8 if self.compact else 10)
        painter.save()
        painter.setFont(label_font)
        previous_label_y = None
        for tick in ticks:
            y = top + plot_h * (1 - tick / self.scale_max)
            is_major = (tick == 0 or tick == self.scale_max or tick % (tick_step * 2) == 0)
            painter.setPen(QPen(QColor("#40536b" if is_major else "#2c3d50"), 1))
            painter.drawLine(left, int(y), left + plot_w, int(y))
            # On compact cards omit labels that would overlap; full-size chart
            # labels every gridline, including intermediate ones.
            label_gap = 11 if self.compact else 13
            if previous_label_y is None or abs(int(y) - previous_label_y) >= label_gap:
                painter.setPen(QColor("#a9b8ca"))
                painter.drawText(8, int(y + 4), f"{tick:g}")
                previous_label_y = int(y)
        painter.restore()
        painter.setPen(QColor("#d6e1ee"))
        n = max(1, len(self.visible_indices))
        slot_w = plot_w / n
        group_w = max(3.0, slot_w - 4.0)
        bar_w = max(1.0, (group_w - 2) / 3)
        for pos, point in enumerate(self.visible_indices):
            x_center = left + (pos + .5) * slot_w
            for phase_index, phase in enumerate(("L1", "L2", "L3")):
                raw_index = point - 1
                data = self.values.get(phase, [])
                if raw_index >= len(data):
                    continue
                value = max(0, min(255, int(data[raw_index])))
                height = plot_h * value / self.scale_max
                x = x_center + (phase_index - 1) * (bar_w + 1.0) - bar_w / 2
                y = top + plot_h - height
                painter.fillRect(QRectF(x, y, bar_w, height), PHASE_COLORS[phase])
                if self.show_values:
                    painter.setPen(PHASE_COLORS[phase])
                    font = QFont(painter.font()); font.setPixelSize(10)
                    painter.save(); painter.setFont(font)
                    painter.drawText(QRectF(x + bar_w / 2 - (slot_w / 3) / 2, y - 14, slot_w / 3, 13), Qt.AlignmentFlag.AlignCenter, str(value))
                    painter.restore()
            if not self.compact or pos % 3 == 0 or pos == n - 1:
                painter.setPen(QColor("#b8c6d8"))
                painter.drawText(QRectF(x_center-slot_w/2, top+plot_h+5, slot_w, 22), Qt.AlignmentFlag.AlignCenter, str(point))
        painter.end()
