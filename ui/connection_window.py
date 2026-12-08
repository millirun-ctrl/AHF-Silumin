from __future__ import annotations
from ui.register_language import name_ru, detail_ru

import json
import csv
import math
import re
import struct
import sys
import time
from threading import Event
from collections import deque
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QUrl, QEvent, QRect, QPointF, QRectF, QSettings, QTimer, Qt, Signal
from PySide6.QtGui import QDesktopServices, QColor, QDoubleValidator, QFontMetricsF, QIcon, QKeySequence, QLinearGradient, QPainter, QPalette, QPen, QPixmap, QPolygonF, QShortcut
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame,
                               QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QInputDialog,
                               QButtonGroup,
                               QMainWindow, QMessageBox, QPushButton, QSpinBox, QCheckBox,
                               QStackedWidget, QTableWidget, QTableWidgetItem,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget, QPlainTextEdit,
                               QSizePolicy, QScrollArea, QCheckBox, QStyledItemDelegate, QStyle, QStyleOptionViewItem, QStyleOptionButton)

from services.connection_worker import ConnectionWorker
from services.github_updater import GithubReleaseWorker, clear_saved_token, start_self_update
from version import APP_VERSION
from services.profile_scope import profile_scope
from services.filter_csv import read_csv, write_csv
from services.mode3_auto import DEFAULTS as AUTO_DEFAULTS
from services.phasor_math import fundamental_rms, normalize_angle
from services.phasor_sine_fit import analyze_three_phase
from services.phasor_diagnostics import format_phasor_diagnostics
from services.filter_settings import (
    HARMONICS as FILTER_HARMONICS, MODE_OFFSETS, MODES as FILTER_MODES,
    decode_mode_mask, encode_float32, encode_mode_mask, mode_register,
    phase_angle_register, select_harmonics, ct_mode_allowed,
)

from services.phasor_sources import (
    GRID_FREQUENCY_REGISTERS, LOAD_CURRENT_PHASE_WAVEFORM_ADDRESSES, LOAD_CURRENT_RMS_REGISTERS,
    VOLTAGE_PHASE_WAVEFORM_ADDRESSES, VOLTAGE_RMS_REGISTERS, VOLTAGE_THD_REGISTERS,
    phasor_config,
)
from ui.waveform_widget import SignalWaveformPanel, MultiSignalWaveformCanvas
from services.waveform_analysis import decode_phase_waveform_block
from ui.phasor_widget import PhasorWidget
from ui.histogram_widget import HistogramChart
from services.histogram_codec import decode_float32_be
from services.comp_rate_batch import encode_comp_rate_values, verify_comp_rate_readback


STYLE = """
QWidget { background:#111a29; color:#e8eef7; font-family:'Segoe UI',Arial; font-size:13px; }
QWidget#header { background:#0b1422; border-bottom:1px solid #26364b; }
QWidget#sidebar { background:#152235; border-right:1px solid #29394f; }
QFrame#panel { background:#202d40; border:1px solid #35475e; border-radius:9px; }
QFrame#subpanel { background:#192638; border:0; border-radius:7px; }
QLabel#muted { color:#9fb0c5; font-size:11px; }
QLabel#section { color:#d6e1ee; font-size:12px; font-weight:600; }
QLabel#value { color:#42a5f5; font-size:25px; font-weight:700; }
QLabel#adaptiveValue { color:#42a5f5; font-weight:700; }
QLabel#adaptiveSmall { color:#9fb0c5; }
QLabel#bigstatus { color:#50d69a; font-size:18px; font-weight:700; }
QLabel#brand { font-size:15px; font-weight:700; letter-spacing:1px; }
QPushButton, QToolButton { background:#233e59; color:#e5edf6; border:1px solid #416b90; border-radius:6px; padding:5px 9px; }
QPushButton:hover, QToolButton:hover { background:#305575; border-color:#6599c2; }
QPushButton:pressed, QToolButton:pressed { background:#172d43; border-color:#82b6dc; }
QPushButton:checked, QToolButton:checked { background:#245077; border-color:#6599c2; color:white; }
QPushButton:disabled, QToolButton:disabled { background:#202b39; border-color:#35475e; color:#71859f; }
QPushButton#nav { text-align:left; padding:11px 10px; color:#b9c7d8; }
QPushButton#nav[active="true"] { background:#245077; border-color:#6599c2; color:white; }
QLineEdit,QSpinBox,QDoubleSpinBox,QComboBox { background:#142134; color:white; border:1px solid #465a73; border-radius:5px; padding:8px; min-height:18px; }
QSpinBox::up-button,QDoubleSpinBox::up-button { subcontrol-origin:border; subcontrol-position:top right; width:18px; background:#233e59; border:1px solid #416b90; border-top-right-radius:6px; }
QSpinBox::down-button,QDoubleSpinBox::down-button { subcontrol-origin:border; subcontrol-position:bottom right; width:18px; background:#233e59; border:1px solid #416b90; border-bottom-right-radius:6px; }
QSpinBox::up-button:hover,QDoubleSpinBox::up-button:hover,QSpinBox::down-button:hover,QDoubleSpinBox::down-button:hover { background:#305575; }
QSpinBox::up-button:pressed,QDoubleSpinBox::up-button:pressed,QSpinBox::down-button:pressed,QDoubleSpinBox::down-button:pressed { background:#172d43; }
QComboBox::drop-down { subcontrol-origin:border; subcontrol-position:top right; width:20px; background:#233e59; border:1px solid #416b90; border-top-right-radius:6px; border-bottom-right-radius:6px; }
QComboBox::drop-down:hover { background:#305575; }
QPushButton#primary, QPushButton#disconnect { padding:10px 16px; font-weight:600; }
QPushButton#toggle { padding:6px 9px; font-size:10px; }
QTableWidget { background:#192638; alternate-background-color:#202d40; border:0; gridline-color:#35475e; }
QTreeWidget { background:#182638; alternate-background-color:#202d40; color:#e8eef7; border:0; gridline-color:#35475e; }
QTreeWidget::item { color:#e8eef7; padding:4px 2px; }
QTreeWidget::item:selected { background:#28527a; color:#ffffff; }
QTreeWidget::branch { background:#182638; }
QHeaderView::section { background:#152235; color:#9fb0c5; padding:8px; border:0; }
QTableCornerButton::section { background:#152235; border:1px solid #35475e; }
"""


# Explicit arrow images keep Qt from dropping native arrows under custom QSS.
_arrow_dir = (Path(__file__).resolve().parent / "assets").as_posix()
STYLE += """
QComboBox { padding-right:24px; }
QSpinBox,QDoubleSpinBox { padding-right:22px; }
QComboBox::down-arrow { image:url("@ARROWS@/arrow_down.svg"); width:10px; height:8px; }
QSpinBox::up-arrow,QDoubleSpinBox::up-arrow { image:url("@ARROWS@/arrow_up.svg"); width:9px; height:7px; }
QSpinBox::down-arrow,QDoubleSpinBox::down-arrow { image:url("@ARROWS@/arrow_down.svg"); width:9px; height:7px; }
QScrollBar:vertical { background:#142134; width:16px; margin:16px 0; }
QScrollBar:horizontal { background:#142134; height:16px; margin:0 16px; }
QScrollBar::handle { background:#416b90; border-radius:4px; min-height:22px; min-width:22px; }
QScrollBar::handle:hover { background:#6599c2; }
QScrollBar::add-page,QScrollBar::sub-page { background:none; }
QScrollBar::add-line,QScrollBar::sub-line { background:#233e59; border:1px solid #416b90; border-radius:3px; }
QScrollBar::add-line:hover,QScrollBar::sub-line:hover { background:#305575; }
QScrollBar::sub-line:vertical { height:14px; subcontrol-origin:margin; subcontrol-position:top; }
QScrollBar::add-line:vertical { height:14px; subcontrol-origin:margin; subcontrol-position:bottom; }
QScrollBar::sub-line:horizontal { width:14px; subcontrol-origin:margin; subcontrol-position:left; }
QScrollBar::add-line:horizontal { width:14px; subcontrol-origin:margin; subcontrol-position:right; }
QScrollBar::up-arrow:vertical { image:url("@ARROWS@/arrow_up.svg"); width:9px; height:7px; }
QScrollBar::down-arrow:vertical { image:url("@ARROWS@/arrow_down.svg"); width:9px; height:7px; }
QScrollBar::left-arrow:horizontal { image:url("@ARROWS@/arrow_left.svg"); width:7px; height:9px; }
QScrollBar::right-arrow:horizontal { image:url("@ARROWS@/arrow_right.svg"); width:7px; height:9px; }
QTreeWidget::branch:has-children:closed { image:url("@ARROWS@/arrow_right.svg"); }
QTreeWidget::branch:has-children:open { image:url("@ARROWS@/arrow_down.svg"); }
""".replace("@ARROWS@", _arrow_dir)


def panel(title: str) -> tuple[QFrame, QVBoxLayout]:
    box = QFrame(); box.setObjectName("panel")
    layout = QVBoxLayout(box); layout.setContentsMargins(15, 14, 15, 14); layout.setSpacing(10)
    heading = QLabel(title.upper()); heading.setObjectName("section")
    layout.addWidget(heading)
    return box, layout


def label(text: str, name: str = "muted") -> QLabel:
    result = QLabel(text); result.setObjectName(name)
    return result


class BulkRateSpinBox(QDoubleSpinBox):
    confirmed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.lineEdit().installEventFilter(self)

    def eventFilter(self, watched, event):
        if (watched is self.lineEdit()
                and event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick)
                and event.button() == Qt.MouseButton.LeftButton
                and not self.isReadOnly()):
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.selectAll()
            return True
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if not event.isAutoRepeat() and self.hasAcceptableInput():
                self.interpretText()
                self.confirmed.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class AngleSpinBox(QDoubleSpinBox):
    stepped = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.lineEdit().installEventFilter(self)

    def eventFilter(self, watched, event):
        if (watched is self.lineEdit()
                and event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick)
                and event.button() == Qt.MouseButton.LeftButton
                and not self.isReadOnly()):
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.selectAll()
            return True
        return super().eventFilter(watched, event)

    def stepBy(self, steps: int):
        super().stepBy(steps)
        self.stepped.emit()


class CenteredModeCheckDelegate(QStyledItemDelegate):
    """Render only the checkbox, centered, with the normal Qt toggle handling."""
    def _centered_option(self, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        style = opt.widget.style() if opt.widget else self.parent().style()
        indicator = style.subElementRect(QStyle.SubElement.SE_ItemViewItemCheckIndicator, opt, opt.widget)
        opt.rect.translate(option.rect.center().x() - indicator.center().x(), 0)
        return opt, style

    def paint(self, painter, option, index):
        opt, style = self._centered_option(option, index)
        background = QStyleOptionViewItem(option)
        self.initStyleOption(background, index)
        background.text = ""
        background.features &= ~QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, background, painter, background.widget)
        indicator = style.subElementRect(QStyle.SubElement.SE_ItemViewItemCheckIndicator, opt, opt.widget)
        opt.rect = indicator
        opt.state &= ~(QStyle.StateFlag.State_HasFocus | QStyle.StateFlag.State_On | QStyle.StateFlag.State_Off | QStyle.StateFlag.State_NoChange)
        opt.state |= QStyle.StateFlag.State_On if opt.checkState == Qt.CheckState.Checked else QStyle.StateFlag.State_Off
        style.drawPrimitive(QStyle.PrimitiveElement.PE_IndicatorItemViewItemCheck, opt, painter, opt.widget)

    def editorEvent(self, event, model, option, index):
        opt, _ = self._centered_option(option, index)
        return super().editorEvent(event, model, opt, index)


class CompRateAutoDelegate(QStyledItemDelegate):
    """Display passive local selection inside the Comp. Rate cell."""
    def __init__(self, window, parent):
        super().__init__(parent)
        self.window = window

    @staticmethod
    def auto_rect(rect):
        return QRect(rect.right()-20, rect.center().y()-7, 14, 14)

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        opt.rect = option.rect.adjusted(0, 0, -24, 0)
        super().paint(painter, opt, index)
        item = self.parent().item(index.row(), 17)
        check = QStyleOptionButton()
        check.rect = self.auto_rect(option.rect)
        check.state = (QStyle.StateFlag.State_Enabled if self.parent().isEnabled() else QStyle.StateFlag.State_None)
        check.state |= QStyle.StateFlag.State_On if item is not None and item.checkState() == Qt.CheckState.Checked else QStyle.StateFlag.State_Off
        option.widget.style().drawPrimitive(QStyle.PrimitiveElement.PE_IndicatorCheckBox, check, painter, option.widget)

    def editorEvent(self, event, model, option, index):
        if (self.parent().isEnabled()
                and event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonDblClick)
                and event.button() == Qt.MouseButton.LeftButton
                and self.auto_rect(option.rect).adjusted(-3,-3,3,3).contains(event.position().toPoint())):
            if event.type() == QEvent.Type.MouseButtonRelease:
                item = self.parent().item(index.row(), 17)
                if item is not None:
                    table = self.parent()
                    previous = table.blockSignals(True)
                    try:
                        item.setCheckState(Qt.CheckState.Unchecked if item.checkState() == Qt.CheckState.Checked else Qt.CheckState.Checked)
                    finally:
                        table.blockSignals(previous)
                    harmonic = int(table.item(index.row(), 0).text())
                    self.window._comp_points_toggle(harmonic, item)
                    table.viewport().update(option.rect)
            return True
        return super().editorEvent(event, model, option, index)

    def createEditor(self, parent, option, index):
        if getattr(self.window, '_comp_points_active', None) is not None:
            return None
        editor = QLineEdit(parent)
        editor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        editor.setStyleSheet("QLineEdit { padding: 0px; min-height: 0px; }")
        return editor

    def setEditorData(self, editor, index):
        if editor.property("comp_input_initialized"):
            return
        editor.setProperty("comp_input_initialized", True)
        editor.setText(str(index.data(Qt.ItemDataRole.EditRole) or ""))
        editor.selectAll()

    def setModelData(self, editor, model, index):
        if getattr(self.window, '_comp_points_active', None) is None:
            model.setData(index, editor.text().strip().replace(',', '.'), Qt.ItemDataRole.EditRole)

    def updateEditorGeometry(self, editor, option, index):
        rect = option.rect.adjusted(0, 0, -24, 0)
        editor.setGeometry(rect)


class HarmonicAngleDelegate(QStyledItemDelegate):
    """Paint compact arrows without creating a widget for every table row."""
    def __init__(self, window, parent):
        super().__init__(parent)
        self.window = window
        self.auto_selected = set()
        self.auto_confirmed = False

    @staticmethod
    def arrow_rects(rect):
        height = rect.height() // 2
        return (QRect(rect.right()-19, rect.top(), 20, height),
                QRect(rect.right()-19, rect.top()+height, 20, rect.height()-height))

    @staticmethod
    def auto_rect(rect):
        return QRect(rect.right()-40, rect.center().y()-7, 14, 14)

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.rect = option.rect.adjusted(0, 0, -42, 0)
        super().paint(painter, opt, index)
        check = QStyleOptionButton()
        check.rect = self.auto_rect(option.rect)
        check.state = QStyle.StateFlag.State_Enabled | (QStyle.StateFlag.State_On if int(self.window.filter_harmonic_table.item(index.row(), 0).text()) in self.window._angle_selected else QStyle.StateFlag.State_Off)
        option.widget.style().drawPrimitive(QStyle.PrimitiveElement.PE_IndicatorCheckBox, check, painter, option.widget)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for rect, up in zip(self.arrow_rects(option.rect), (True, False)):
            button = QRectF(rect.adjusted(1, 0, -1, -1))
            gradient = QLinearGradient(button.topLeft(), button.bottomLeft())
            gradient.setColorAt(0, QColor("#294763"))
            gradient.setColorAt(1, QColor("#233e59"))
            painter.setPen(QPen(QColor("#416b90"), 1))
            painter.setBrush(gradient)
            painter.drawRoundedRect(button, 4, 4)
            x, y = button.center().x(), button.center().y()
            d = -1 if up else 1
            points = QPolygonF([QPointF(x-5.5, y-d*2.5),
                                QPointF(x+5.5, y-d*2.5),
                                QPointF(x, y+d*3.0)])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#080f19"))
            painter.drawPolygon(points.translated(0, 1))
            painter.setBrush(QColor("#f0f5fc"))
            painter.drawPolygon(points)
        painter.restore()

    def editorEvent(self, event, model, option, index):
        if event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonDblClick) and event.button() == Qt.MouseButton.LeftButton:
            if self.auto_rect(option.rect).adjusted(-3, -3, 3, 3).contains(event.position().toPoint()):
                if event.type() == QEvent.Type.MouseButtonRelease:
                    h = int(self.window.filter_harmonic_table.item(index.row(), 0).text())
                    self.window._angle_points_toggle(h)
                    option.widget.update()
                return True
            for rect, step in zip(self.arrow_rects(option.rect), (0.1, -0.1)):
                if rect.contains(event.position().toPoint()):
                    if event.type() == QEvent.Type.MouseButtonRelease:
                        w = self.window
                        if not w._register_connection_ready() or w.register_bulk_active or w.register_write_pending:
                            return True
                        try:
                            old = float(str(index.data()).replace(",", "."))
                        except (ValueError, TypeError):
                            return True
                        if not math.isfinite(old):
                            return True
                        value = max(-180.0, min(180.0, round(old + step, 1)))
                        if abs(value-old) > 1e-6:
                            model.setData(index, f"{value:.1f}", Qt.ItemDataRole.EditRole)
                    return True
        return super().editorEvent(event, model, option, index)


class FitTextLabel(QLabel):
    """Shrink text to its current layout width while preserving its design size."""

    def __init__(self, text: str, max_px: int, min_px: int = 8, object_name: str = "adaptiveSmall",
                 color: str = "#9fb0c5", weight: int = 400):
        self._source_text = text
        super().__init__(text)
        self._max_px = max_px
        self._min_px = min_px
        self._text_color = color
        self._weight = weight
        self.setObjectName(object_name)
        self.setMinimumWidth(0)
        horizontal_policy = (QSizePolicy.Policy.Ignored if object_name == "adaptiveValue"
                            else QSizePolicy.Policy.Minimum)
        self.setSizePolicy(horizontal_policy, QSizePolicy.Policy.Preferred)
        self._fit_font()

    def setText(self, text: str) -> None:
        self._source_text = text
        super().setText(text)
        self._fit_font()

    def set_text_color(self, color: str, weight: int | None = None) -> None:
        self._text_color = color
        if weight is not None:
            self._weight = weight
        self._fit_font()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit_font()

    def _fit_font(self) -> None:
        if not hasattr(self, "_max_px"):
            return
        available = max(1, self.contentsRect().width() - 2)
        text = self._source_text or " "
        font = self.font()
        for size in range(self._max_px, self._min_px - 1, -1):
            font.setPixelSize(size)
            if QFontMetricsF(font).horizontalAdvance(text) <= available:
                self._show_text(text)
                self.setFont(font)
                self.setStyleSheet(f"font-size:{size}px;color:{self._text_color};font-weight:{self._weight}")
                return
        if " / " in text:
            parts = text.split(" / ", 1)
            wrapped = f"{parts[0]}\n{parts[1]}"
            for size in range(self._max_px, self._min_px - 1, -1):
                font.setPixelSize(size)
                if max(QFontMetricsF(font).horizontalAdvance(part) for part in parts) <= available:
                    self._show_text(wrapped)
                    self.setFont(font)
                    self.setStyleSheet(f"font-size:{size}px;color:{self._text_color};font-weight:{self._weight}")
                    return
        self._show_text(text)
        font.setPixelSize(self._min_px)
        self.setFont(font)
        self.setStyleSheet(f"font-size:{self._min_px}px;color:{self._text_color};font-weight:{self._weight}")

    def _show_text(self, display_text: str) -> None:
        if QLabel.text(self) != display_text:
            QLabel.setText(self, display_text)


class CopyableTableWidget(QTableWidget):
    """Read-only friendly table with spreadsheet-style Ctrl+C copying."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectItems)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._copy_shortcut = QShortcut(QKeySequence.StandardKey.Copy, self)
        self._copy_shortcut.activated.connect(self.copy_selection)

    def copy_selection(self) -> None:
        indexes = self.selectedIndexes()
        if not indexes:
            return
        min_row = min(index.row() for index in indexes)
        max_row = max(index.row() for index in indexes)
        min_column = min(index.column() for index in indexes)
        max_column = max(index.column() for index in indexes)
        selected = {(index.row(), index.column()) for index in indexes}
        lines = []
        for row in range(min_row, max_row + 1):
            values = []
            for column in range(min_column, max_column + 1):
                item = self.item(row, column)
                values.append(item.text() if (row, column) in selected and item is not None else "")
            lines.append("\t".join(values))
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText("\n".join(lines))


class CopyableTreeWidget(QTreeWidget):
    """Copy selected catalog cells as tab-separated text with Ctrl+C."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.setSelectionBehavior(QTreeWidget.SelectionBehavior.SelectItems)
        self._copy_shortcut = QShortcut(QKeySequence.StandardKey.Copy, self)
        self._copy_shortcut.activated.connect(self.copy_selection)

    def copy_selection(self) -> None:
        indexes = self.selectedIndexes()
        if not indexes:
            return
        min_column = min(index.column() for index in indexes)
        max_column = max(index.column() for index in indexes)
        selected: dict[QTreeWidgetItem, set[int]] = {}
        for index in indexes:
            selected.setdefault(self.itemFromIndex(index), set()).add(index.column())
        rows = []
        items = sorted(selected, key=lambda item: self.visualItemRect(item).top())
        for item in items:
            values = []
            for column in range(min_column, max_column + 1):
                values.append(item.text(column) if column in selected[item] else "")
            rows.append("\t".join(values))
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText("\n".join(rows))


class PhasorDataTable(CopyableTableWidget):
    """Compact voltage/current matrix for the six-channel phasor."""

    METRICS = (
        "U RMS, В",
        "U угол: абс. / относит.",
        "U межфазный угол",
        "I RMS, А",
        "I угол: абс. / относит.",
        "Угол I относительно U",
        "Достоверность / синхронность",
    )
    STATUS_ROW = len(METRICS) - 1

    def __init__(self, parent=None):
        super().__init__(len(self.METRICS), 4, parent)
        self._last_font_size: int | None = None
        self.setHorizontalHeaderLabels(["Показатель", "L1", "L2", "L3"])
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(18)
        self.horizontalHeader().setFixedHeight(30)
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        for column in range(1, 4):
            self.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        self.setColumnWidth(0, 185)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for column, color in enumerate(PhasorCanvas.COLORS, start=1):
            self.horizontalHeaderItem(column).setForeground(color)
        for row, metric in enumerate(self.METRICS):
            for column, text in enumerate((metric, "—", "—", "—")):
                cell = QTableWidgetItem(text)
                if column == 0:
                    cell.setForeground(QColor("#9fb0c5"))
                self.setItem(row, column, cell)
            self.setRowHeight(row, 22)
        table_height = (self.horizontalHeader().height()
                        + sum(self.rowHeight(row) for row in range(self.rowCount()))
                        + 2 * self.frameWidth() + 4)
        self.setFixedHeight(table_height)
        self.fit_fonts()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.fit_fonts()

    def fit_fonts(self) -> None:
        if self.columnCount() == 0:
            return
        for size in range(11, 7, -1):
            font = self.font()
            font.setPixelSize(size)
            metrics = QFontMetricsF(font)
            fits = True
            for column in range(self.columnCount()):
                available = max(1, self.columnWidth(column) - 12)
                candidates = [line for line in self.horizontalHeaderItem(column).text().splitlines()]
                candidates.extend(line for row in range(self.rowCount()) if not self.isRowHidden(row)
                                  if self.item(row, column) is not None
                                  for line in self.item(row, column).text().splitlines())
                if any(metrics.horizontalAdvance(text) > available for text in candidates):
                    fits = False
                    break
            if fits:
                break
        self.setFont(font)
        self.horizontalHeader().setFont(font)
        self.verticalHeader().setFont(font)
        for row in range(self.rowCount()):
            for column in range(self.columnCount()):
                item = self.item(row, column)
                if item is not None:
                    item.setFont(font)
        if self._last_font_size != size:
            self.setStyleSheet(f"QTableWidget{{font-size:{size}px;}} "
                               f"QTableWidget::item{{padding:0px;margin:0px;}} "
                               f"QHeaderView::section{{font-size:{size}px;padding:4px;}}")
            self._last_font_size = size


class PhasorCanvas(QWidget):
    COLORS = (QColor("#f0a93a"), QColor("#43c27a"), QColor("#ec6a68"))
    PHASE_LABELS = ("L1", "L2", "L3")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(285, 255)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.voltage_angles: list[float | None] = [None, None, None]
        self.current_angles = [None, None, None]
        self.voltage_values = [None, None, None]
        self.current_values = [None, None, None]
        self.visible_vectors = [True] * 6
        self.absolute_mode = False

    def set_vectors(self, current_angles: list[float | None], voltage_angles: list[float | None],
                    voltage_values: list[float | None], current_values: list[float | None],
                    absolute_mode: bool | None = None):
        self.current_angles = current_angles
        self.voltage_angles = voltage_angles
        self.voltage_values = voltage_values
        self.current_values = current_values
        if absolute_mode is not None:
            self.absolute_mode = absolute_mode
        self.update()

    def set_vector_visible(self, index: int, visible: bool):
        if 0 <= index < len(self.visible_vectors):
            self.visible_vectors[index] = bool(visible)
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        painter.fillRect(rect, QColor("#202d40"))
        center_x = rect.width() / 2
        center_y = rect.height() / 2
        radius = min(rect.width() * 0.47, rect.height() * 0.47)
        sector_centers = (0.0, -120.0, 120.0)
        for center_angle, color in zip(sector_centers, self.COLORS):
            points = [QPointF(center_x, center_y)]
            for angle in range(int(center_angle - 60), int(center_angle + 61), 3):
                radians = math.radians(angle)
                points.append(QPointF(center_x + radius * math.cos(radians),
                                      center_y - radius * math.sin(radians)))
            points.append(QPointF(center_x, center_y))
            sector_color = QColor(color); sector_color.setAlpha(22)
            painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(sector_color)
            painter.drawPolygon(QPolygonF(points))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        grid_color = QColor("#9fb0c5"); grid_color.setAlpha(70)
        grid_pen = QPen(grid_color, 1)
        painter.setPen(grid_pen)
        for fraction in (0.34, 0.67, 1.0):
            r = radius * fraction
            painter.drawEllipse(int(center_x - r), int(center_y - r), int(2 * r), int(2 * r))
        for angle in range(0, 360, 30):
            radians = math.radians(angle)
            painter.drawLine(int(center_x), int(center_y),
                             int(center_x + radius * math.cos(radians)),
                             int(center_y - radius * math.sin(radians)))
        for center_angle, color in zip(sector_centers, self.COLORS):
            painter.setPen(QPen(color, 4))
            last_point = None
            for angle in range(int(center_angle - 60), int(center_angle + 61), 2):
                radians = math.radians(angle)
                point = QPointF(center_x + radius * math.cos(radians),
                                center_y - radius * math.sin(radians))
                if last_point is not None:
                    painter.drawLine(last_point, point)
                last_point = point
        # Keep cardinal axes in the same translucent neutral grid as the
        # internal spokes; don't inherit the last phase-sector color.
        painter.setPen(grid_pen)
        painter.drawLine(int(center_x - radius), int(center_y), int(center_x + radius), int(center_y))
        painter.drawLine(int(center_x), int(center_y - radius), int(center_x), int(center_y + radius))
        painter.setPen(QPen(QColor("#8fa2ba"), 1))
        angle_labels = ((0, "0°"), (90, "90°"), (180, "180°"), (270, "270°")) if self.absolute_mode else (
            (0, "0°"), (90, "+90°"), (120, "+120°"), (-90, "−90°"), (-120, "−120°"))
        for angle, text in angle_labels:
            radians = math.radians(angle)
            x = center_x + (radius + 8) * math.cos(radians)
            y = center_y - (radius + 8) * math.sin(radians)
            painter.drawText(QRectF(x - 24, y - 8, 48, 16), Qt.AlignmentFlag.AlignCenter, text)
        # The two signed endpoints share the same ray; offset labels vertically.
        if not self.absolute_mode:
            painter.drawText(QRectF(center_x - radius - 31, center_y - 17, 54, 16),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "+180°")
            painter.drawText(QRectF(center_x - radius - 31, center_y + 1, 54, 16),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "−180°")

        def draw_vector(angle: float, length: float, color: QColor, label_text: str, dashed=False):
            radians = angle * 3.141592653589793 / 180.0
            end_x = center_x + length * math.cos(radians)
            end_y = center_y - length * math.sin(radians)
            pen = QPen(color, 2 if not dashed else 1.5)
            if dashed:
                pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawLine(int(center_x), int(center_y), int(end_x), int(end_y))
            direction = math.atan2(end_y - center_y, end_x - center_x)
            head_length, wing = 8.0, 4.0
            base_x = end_x - head_length * math.cos(direction)
            base_y = end_y - head_length * math.sin(direction)
            left = QPointF(base_x + wing * math.cos(direction + math.pi / 2),
                           base_y + wing * math.sin(direction + math.pi / 2))
            right = QPointF(base_x + wing * math.cos(direction - math.pi / 2),
                            base_y + wing * math.sin(direction - math.pi / 2))
            painter.setBrush(color)
            painter.drawPolygon(QPolygonF([QPointF(end_x, end_y), left, right]))
            painter.drawText(int(end_x + 4), int(end_y - 4), label_text)

        max_voltage = max((v for v in self.voltage_values if v is not None and v > 0), default=None)
        max_current = max((v for v in self.current_values if v is not None and v > 0), default=None)
        # Keep the compass visible when no approved angle source exists.
        # Missing angles stay None, so no synthetic vectors are drawn; the
        # reason is reported in the status line below the diagram.
        for i, base_angle in enumerate(self.voltage_angles):
            if not self.visible_vectors[i]:
                continue
            if (base_angle is None or max_voltage is None or self.voltage_values[i] is None
                    or self.voltage_values[i] <= 0):
                continue
            voltage = self.voltage_values[i]
            length = radius * 0.78 * voltage / max_voltage
            draw_vector(base_angle, length, self.COLORS[i], f"U {self.PHASE_LABELS[i]}")
        for i, absolute_angle in enumerate(self.current_angles):
            if not self.visible_vectors[i + 3]:
                continue
            if absolute_angle is None:
                continue
            current = self.current_values[i]
            if max_current is None or current is None or current <= 0:
                continue
            length = radius * 0.48 * current / max_current
            draw_vector(absolute_angle, length, self.COLORS[i], f"I {self.PHASE_LABELS[i]}", dashed=True)


class ThdiTrendCanvas(QWidget):
    GRID_COLOR = QColor("#42a5f5")
    LOAD_COLOR = QColor("#f0a93a")
    MAX_POINTS = 60

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("subpanel")
        self.setMinimumHeight(150)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.grid_values: list[float] = []
        self.load_values: list[float] = []

    def add_sample(self, grid_values: list[float | None], load_values: list[float | None]):
        grid = [value for value in grid_values if value is not None and math.isfinite(value)]
        load = [value for value in load_values if value is not None and math.isfinite(value)]
        if not grid or not load:
            return
        self.grid_values.append(sum(grid) / len(grid))
        self.load_values.append(sum(load) / len(load))
        self.grid_values = self.grid_values[-self.MAX_POINTS:]
        self.load_values = self.load_values[-self.MAX_POINTS:]
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        left, right, top, bottom = 42, rect.width() - 14, 16, rect.height() - 24
        if len(self.grid_values) < 2:
            painter.setPen(QColor("#9fb0c5"))
            message = "Ожидание данных Modbus TCP" if not self.grid_values else "Сбор данных для тренда…"
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, message)
            return

        combined = self.grid_values + self.load_values
        low, high = min(combined), max(combined)
        span = max(1.0, high - low)
        low = max(0.0, low - span * 0.12)
        high += span * 0.12
        if high <= low:
            high = low + 1.0
        plot_width = max(1, right - left)
        plot_height = max(1, bottom - top)

        for i in range(4):
            fraction = i / 3
            y = int(top + plot_height * fraction)
            value = high - (high - low) * fraction
            painter.setPen(QPen(QColor("#35475e"), 1))
            painter.drawLine(left, y, right, y)
            painter.setPen(QColor("#9fb0c5"))
            painter.drawText(2, y + 4, f"{value:.0f}%")

        def draw_series(values: list[float], color: QColor):
            painter.setPen(QPen(color, 2))
            for i in range(1, len(values)):
                x0 = left + plot_width * (i - 1) / (len(values) - 1)
                x1 = left + plot_width * i / (len(values) - 1)
                y0 = bottom - (values[i - 1] - low) / (high - low) * plot_height
                y1 = bottom - (values[i] - low) / (high - low) * plot_height
                painter.drawLine(int(x0), int(y0), int(x1), int(y1))

        draw_series(self.grid_values, self.GRID_COLOR)
        draw_series(self.load_values, self.LOAD_COLOR)
        painter.setPen(QColor("#9fb0c5"))
        painter.drawText(left, rect.height() - 4, "Старые данные")
        painter.drawText(right - 52, rect.height() - 4, "Сейчас")


class ConnectionWindow(QMainWindow):
    @staticmethod
    def phasor_canvas_color(index: int) -> QColor:
        return PhasorCanvas.COLORS[index]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Silumin-Vostok · AHF Control")
        self.resource_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
        self.setWindowIcon(QIcon(str(self.resource_root / "ui" / "assets" / "silumin_vostok.ico")))
        self.resize(1380, 880); self.setMinimumSize(1050, 720)
        self.setStyleSheet(STYLE)
        # Keep the existing settings namespace so saved connection details remain available.
        self.settings = QSettings("Sinexcel AHF Control", "Sinexcel AHF Control")
        self._register_language = str(self.settings.value("ui/register_language", "ru"))
        self._poll_intervals_unlocked = False
        self._interval_access_unlocked = False
        self._engineering_widgets = []
        self.worker: ConnectionWorker | None = None
        self._connection_state = "disconnected"
        self._last_analog_sample_time: float | None = None
        self.metrics: dict[str, QLabel] = {}
        self.ct_side: str | None = None
        self.latest_analog_registers: list[int | None] | None = None
        self.event_rows: list[tuple[str, str, str]] = []
        self.last_alarm_states: dict[int, bool] | None = None
        self.active_alarm_bits: set[int] = set()
        self.register_value_items: list[tuple[QTreeWidgetItem, dict]] = []
        self.register_write_pending = False
        self.register_editor_rows: list[tuple[QTreeWidgetItem, dict, QWidget, str]] = []
        self.register_read_keys: set[tuple[str, str]] = set()
        self.register_read_values: dict[tuple[str, str], float] = {}
        self.register_scan_updated_at = 0.0
        self.filter_comp_rate_updated_at = 0.0
        self.register_bulk_queue: list[dict] = []
        self.register_bulk_active = False
        self.register_bulk_total = 0
        self.register_bulk_completed = 0
        self.register_scan_values: dict[str, int | bool] = {}
        self.filter_scan_requested = False
        self.filter_page_auto_loaded = False
        self.filter_table_updating = False
        self.filter_dirty_rates: set[int] = set()
        self.filter_dirty_angles: set[int] = set()
        self.filter_dirty_modes: set[tuple[int, str]] = set()
        self.filter_auto_write_pending = False
        self.filter_auto_write_timer = QTimer(self)
        self.filter_auto_write_timer.setSingleShot(True)
        self.filter_auto_write_timer.setInterval(0)
        self.filter_auto_write_timer.timeout.connect(self._filter_auto_commit_edits)
        self.filter_spectrum_values: dict[tuple[str, str, int], float] = {}
        self.ct_side: str | None = None
        self.latest_analog_registers: list[int | None] | None = None

        root = QWidget(); root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0); root_layout.setSpacing(0)
        root_layout.addWidget(self._header())
        body = QWidget(); body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0); body_layout.setSpacing(0)
        body_layout.addWidget(self._sidebar())
        self.pages = QStackedWidget(); self.pages.addWidget(self._dashboard())
        self.pages.addWidget(self._phasor_page())
        self.pages.addWidget(self._measurements()); self.pages.addWidget(self._harmonics())
        self.pages.addWidget(self._registers()); self.pages.addWidget(self._filter_settings())
        self.pages.addWidget(self._events()); self.pages.addWidget(self._alarm_journal())
        self.pages.addWidget(self._connection())
        self.pages.addWidget(self._diagnostics_page())
        body_layout.addWidget(self.pages, 1)
        root_layout.addWidget(body, 1)
        footer = QHBoxLayout(); footer.setContentsMargins(18, 7, 18, 7)
        footer.addWidget(self._engineering_only(label("Silumin-Vostok · карта регистров V3.0")))
        footer.addStretch(); self.footer_state = label("Данные не подключены"); footer.addWidget(self.footer_state)
        root_layout.addLayout(footer)
        self.setCentralWidget(root)
        self.clock_timer = QTimer(self); self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start(1000); self._update_clock()

    def _engineering_only(self, widget):
        self._engineering_widgets.append(widget)
        widget.setVisible(self._poll_intervals_unlocked)
        return widget

    def _update_register_column_visibility(self):
        for column in range(1, 7):
            self.register_tree.setColumnHidden(column, not self._poll_intervals_unlocked)
        for item, public_name, engineering_name in getattr(self, "_register_category_labels", []):
            item.setText(0, engineering_name if self._poll_intervals_unlocked else public_name)
        for item, record in self.register_value_items:
            if str(record.get("name", "")).strip().casefold() == "reserved":
                item.setHidden(not self._poll_intervals_unlocked)

    def _request_engineering(self):
        if self._poll_intervals_unlocked:
            return
        password, accepted = QInputDialog.getText(
            self, "Режим инженера", "Введите инженерный пароль:",
            QLineEdit.EchoMode.Password)
        if not accepted:
            return
        if password != "654321":
            QMessageBox.warning(self, "Доступ запрещён", "Неверный пароль.")
            return
        self._enable_engineering()

    def _enable_engineering(self):
        self._poll_intervals_unlocked = True
        self.enter_engineering_button.hide()
        self._update_register_column_visibility()
        for widget in self._engineering_widgets:
            widget.show()
        self.filter_harmonic_table.viewport().update()
        self.phasor_widget.set_engineering_mode(True)
        self.waveform_panel.canvas.set_engineering_mode(True)
        self.filter_harmonic_table.setColumnHidden(16, False)
        self._histogram_update_raw_table()
        if self.register_scan_values.get("FC02:0001") is not None and self.filter_state_label.text() in ("Фильтр: РАБОТАЕТ", "Фильтр: ОСТАНОВЛЕН"):
            self.filter_state_label.setText(self.filter_state_label.text() + " (FC02 · 0x0001)")

    def _disable_engineering(self):
        self._poll_intervals_unlocked = False
        self.enter_engineering_button.show()
        self._update_register_column_visibility()
        if self.pages.currentIndex() == 6:
            self._show_page(8)
        for widget in self._engineering_widgets:
            widget.hide()
        self.filter_harmonic_table.viewport().update()
        self.phasor_widget.set_engineering_mode(False)
        self.waveform_panel.canvas.set_engineering_mode(False)
        # MODE3 Auto is a public control, not an engineering-only column.
        self.filter_harmonic_table.setColumnHidden(16, False)
        self.filter_state_label.setText(
            self.filter_state_label.text().replace(" (FC02 · 0x0001)", ""))

    def _header(self) -> QWidget:
        w = QWidget(); w.setObjectName("header"); w.setFixedHeight(68)
        row = QHBoxLayout(w); row.setContentsMargins(24, 0, 24, 0)
        logo = QLabel(); logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(48, 48)
        logo_path = self.resource_root / "ui" / "assets" / "silumin_vostok_logo.jpg"
        pixmap = QPixmap(str(logo_path))
        if not pixmap.isNull():
            logo.setPixmap(pixmap.scaled(48, 48, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                         Qt.TransformationMode.SmoothTransformation))
            logo.setStyleSheet("border-radius:9px")
        brand = QVBoxLayout(); brand.addWidget(label("SILUMIN-VOSTOK", "brand"))
        brand.addWidget(label("ENGINEERING MONITORING SYSTEM"))
        row.addWidget(logo); row.addSpacing(12); row.addLayout(brand); row.addStretch()
        self._power_actual = None
        self._power_pending = False
        self.power_button = QPushButton("ФИЛЬТР: —")
        self.power_button.setFixedWidth(180)
        self.power_button.clicked.connect(self._toggle_filter_power)
        row.addWidget(self.power_button)
        self._refresh_power_button()
        self.clock_label = label("", "muted"); row.addWidget(self.clock_label); row.addSpacing(18)
        self.connection_badge = QLabel("●  НЕ ПОДКЛЮЧЕНО")
        self.connection_badge.setStyleSheet("border:1px solid #65512d;background:#302a20;color:#f4bd4f;padding:8px 12px;border-radius:16px;font-size:11px;font-weight:bold")
        row.addWidget(self.connection_badge)
        return w

    def _refresh_power_button(self):
        actual = self._power_actual
        ready = actual is not None and not self._power_pending
        self.power_button.setEnabled(ready)
        color = "#a62632" if actual is True else "#16834c" if actual is False else "#485568"
        self.power_button.setText("ОЖИДАНИЕ…" if self._power_pending else "ОТКЛЮЧИТЬ ФИЛЬТР" if actual is True else "ВКЛЮЧИТЬ ФИЛЬТР" if actual is False else "ФИЛЬТР: —")
        self.power_button.setStyleSheet(
            f"QPushButton {{background:{color};color:white;font-weight:bold;padding:8px;border-radius:6px;border:1px solid {QColor(color).lighter(135).name()};}}"
            f"QPushButton:hover {{background:{QColor(color).lighter(115).name()};}}"
            f"QPushButton:pressed {{background:{QColor(color).darker(115).name()};}}"
            "QPushButton:disabled {background:#485568;color:#c7d6e7;border-color:#65758a;}"
        )

    def _power_status_received(self, actual):
        self._power_actual = bool(actual)
        self._refresh_power_button()

    def _power_command_done(self, accepted, message):
        self._power_pending = False
        if not accepted:
            self._power_actual = None
        self._refresh_power_button()
        if not accepted:
            QMessageBox.warning(self, "Управление фильтром", message)

    def _toggle_filter_power(self):
        if self._power_pending or self._power_actual is None or not self.worker or not self.worker.isRunning():
            return
        target = not self._power_actual
        if QMessageBox.question(self, "Управление фильтром", "Включить фильтр?" if target else "Отключить фильтр?") != QMessageBox.StandardButton.Yes:
            return
        if self._power_actual is None or self._power_actual == target or not self.worker.isRunning():
            return
        self._comp_clear_queue()
        active = getattr(self, "_comp_points_active", None)
        if active is not None:
            active[1].set()
        self._power_pending = True
        self._refresh_power_button()
        self.worker.request_register_write({"power_command": target})

    def _sidebar(self) -> QWidget:
        w = QWidget(); w.setObjectName("sidebar"); w.setFixedWidth(215)
        layout = QVBoxLayout(w); layout.setContentsMargins(12, 18, 12, 14); layout.setSpacing(3)
        menu = label("ГЛАВНОЕ МЕНЮ"); menu.setStyleSheet("color:#71859f;letter-spacing:1px;padding:8px 10px")
        layout.addWidget(menu)
        self.nav_buttons = []
        for i, (icon, title) in enumerate((("▦", "Состояние"), ("◎", "Фазор сети"), ("◉", "Измерения"),
                                           ("∿", "Гармоники"), ("▤", "Параметры"),
                                           ("⚙", "Настройка фильтра"), ("♧", "Журнал событий"),
                                           ("⚠", "Журнал аварий"), ("⌁", "Подключение"), ("✓", "Проверка"))):
            btn = QPushButton(f"{icon}    {title}"); btn.setObjectName("nav")
            btn.setProperty("active", i == 0); btn.clicked.connect(lambda checked=False, n=i: self._show_page(n))
            layout.addWidget(btn); self.nav_buttons.append(btn)
            if i == 6: self._engineering_only(btn)
        # Display order only: preserve page indices and worker routing.
        layout.removeWidget(self.nav_buttons[5])
        layout.insertWidget(layout.indexOf(self.nav_buttons[4]), self.nav_buttons[5])
        layout.addStretch()
        info = QLabel("Устройство: Silumin-Vostok\nПротокол: Modbus TCP\nРежим: реальные данные / без симуляции")
        info.setWordWrap(True); info.setStyleSheet("border-top:1px solid #2b3b50;color:#9fb0c5;font-size:11px;padding:14px 8px;line-height:1.7")
        layout.addWidget(self._engineering_only(info))
        return w

    def _show_page(self, index: int):
        if index == 6 and not self._poll_intervals_unlocked:
            return
        if self.pages.currentIndex() == 5 and index != 5:
            self.filter_harmonic_table.itemDelegateForColumn(2).auto_confirmed = False
        if self.pages.currentIndex() == 9 and index != 9:
            self.diagnostics_timer.stop()
        self.pages.setCurrentIndex(index)
        if self.worker and self.worker.isRunning():
            # Diagnostics reuses dashboard polling and does not write to the filter.
            self.worker.set_active_page(0 if index == 9 else index)
        if index == 9:
            self._refresh_diagnostics()
            self.diagnostics_timer.start()
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", i == index); btn.style().unpolish(btn); btn.style().polish(btn)
        self.histogram_timer.stop()
        if index == 3:
            self.histogram_timer.start(round(self.interval.value() * 1000))
            if self.worker and self.worker.isRunning():
                self._request_histogram_read()
        # Parameter page polling is scheduled by the worker.

    def _page(self, title: str, subtitle: str) -> tuple[QWidget, QVBoxLayout]:
        w = QWidget(); layout = QVBoxLayout(w); layout.setContentsMargins(24, 20, 24, 18); layout.setSpacing(14)
        head = QHBoxLayout(); titles = QVBoxLayout()
        titles.addWidget(QLabel(title)); titles.itemAt(0).widget().setStyleSheet("font-size:23px;font-weight:600")
        titles.addWidget(self._engineering_only(label(subtitle)) if title in ("Фазор сети", "Гармоники", "Журнал аварий") else label(subtitle))
        head.addLayout(titles); head.addStretch()
        layout.addLayout(head)
        return w, layout

    def _dashboard(self) -> QWidget:
        w, layout = self._page("Состояние фильтра", "Обзор электрических параметров и качества сети")
        layout.addWidget(label("ДАННЫЕ ПОЯВЯТСЯ ПОСЛЕ ПОДКЛЮЧЕНИЯ · СИМУЛЯЦИЯ ОТКЛЮЧЕНА"))
        grid_host = QWidget(); grid = QGridLayout(grid_host); grid.setContentsMargins(0, 0, 0, 0); grid.setSpacing(14)
        for column in range(6):
            grid.setColumnStretch(column, 1)
        grid.setRowStretch(2, 3); grid.setRowStretch(3, 1)
        for i, (title, key, initial) in enumerate((("Состояние AHF", "run", "Нет данных"),
                                                    ("Номинальный ток", "rated", "50 A"),
                                                    ("Активная компенсация", "comp", "— A"),
                                                    ("Состояние связи", "link", "OFFLINE"))):
            box, col = panel(title); value = label(initial, "value")
            if key == "run":
                value.setObjectName("bigstatus")
                self.metrics[key] = value
                value_row = QHBoxLayout(); value_row.addWidget(value)
                ct_location = label("—", "section")
                ct_location.setStyleSheet("font-size:12px;font-weight:700;color:#9fb0c5;padding:4px 8px;border:1px solid #35475e;border-radius:5px")
                ct_location.setToolTip("CT location читается из настроек фильтра")
                self.metrics["ct_location"] = ct_location
                value_row.addStretch(1); value_row.addWidget(ct_location)
                col.addLayout(value_row)
            else:
                self.metrics[key] = value
                col.addWidget(value)
            col.addWidget(label("Silumin-Vostok · AHF 50A" if key == "rated" else "Ожидание подключения" if key == "link" else "Ожидание данных устройства"))
            grid.addWidget(box, 0, i)

        box, col = panel("Токи по фазам")
        col.setSpacing(4)
        current_table = QGridLayout(); current_table.setHorizontalSpacing(8); current_table.setVerticalSpacing(3)
        headers = ("Фаза", "Сеть, A", "Нагрузка, A", "Фильтр, A", "Напряжение, В", "Частота, Hz", "THDU, %")
        current_table.setHorizontalSpacing(4)
        current_table.setColumnMinimumWidth(0, 32)
        for column, min_width in enumerate((32, 46, 58, 48, 68, 55, 48)):
            current_table.setColumnMinimumWidth(column, min_width)
        for column, title in enumerate(headers):
            heading = label(title); heading.setStyleSheet("font-size:9px;color:#9fb0c5;font-weight:600")
            heading.setWordWrap(True)
            heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
            heading.setMinimumHeight(25)
            current_table.addWidget(heading, 0, column)
        for row, phase in enumerate(("L1", "L2", "L3"), start=1):
            phase_label = label(phase); phase_label.setStyleSheet("font-size:11px;font-weight:600")
            current_table.addWidget(phase_label, row, 0)
            for column, key in enumerate(("grid", "load", "comp"), start=1):
                value = label("—")
                value.setStyleSheet("font-size:11px;color:#c7d6e7")
                self.metrics[f"curr_{phase}_{key}"] = value
                current_table.addWidget(value, row, column)
            for column, key in enumerate(("voltage", "frequency", "thdu"), start=4):
                value = label("—")
                value.setStyleSheet("font-size:11px;color:#c7d6e7")
                value.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.metrics[f"grid_{phase}_{key}"] = value
                current_table.addWidget(value, row, column)
        col.addLayout(current_table)
        grid.addWidget(box, 0, 4, 1, 2)

        box, col = panel("THDi · сеть / нагрузка")
        phases = QHBoxLayout()
        for phase in ("L1", "L2", "L3"):
            sub = QFrame(); sub.setObjectName("subpanel"); v = QVBoxLayout(sub); v.setContentsMargins(12, 10, 12, 10)
            v.addWidget(label(f"ФАЗА {phase}")); item = FitTextLabel("— / — %", max_px=20, min_px=8,
                                                                    object_name="adaptiveValue",
                                                                    color="#42a5f5", weight=700)
            self.metrics[f"thdi_{phase}"] = item; v.addWidget(item)
            detail = QVBoxLayout(); detail.setSpacing(1)
            detail_text = FitTextLabel("Сеть / нагрузка", max_px=10, min_px=7)
            detail_text.setWordWrap(True)
            detail.addWidget(detail_text)
            delta = FitTextLabel("D: — %", max_px=10, min_px=7, weight=600)
            delta.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.metrics[f"delta_{phase}"] = delta; detail.addWidget(delta)
            v.addLayout(detail); phases.addWidget(sub)
        # Keep the THDi row aligned with the left edge of the phasor area;
        # the right side remains intentionally empty for the next dashboard item.
        col.addLayout(phases); grid.addWidget(box, 1, 0, 1, 2)

        box, col = panel("Тренд качества электроэнергии")
        self.trend_canvas = ThdiTrendCanvas()
        col.addWidget(self.trend_canvas, 1)
        legend = QLabel("<span style='color:#42a5f5'>● THDi сети</span>　 <span style='color:#f0a93a'>● THDi нагрузки</span>　·　Среднее по L1/L2/L3")
        legend.setTextFormat(Qt.TextFormat.RichText)
        col.addWidget(legend)
        grid.addWidget(box, 2, 0, 1, 2)

        box, col = panel("Фазор сети")
        # Keep room for all diagnostic rows above the circle even at the
        # packaged window's default height and scaled Windows DPI.
        col.setContentsMargins(10, 8, 10, 8); col.setSpacing(5)
        phasor_modes = QHBoxLayout(); phasor_modes.setSpacing(6)
        self.phasor_mode_group = QButtonGroup(self); self.phasor_mode_group.setExclusive(True)
        self.phasor_relative_button = QPushButton("Относительные углы")
        self.phasor_absolute_button = QPushButton("Абсолютные углы")
        for button in (self.phasor_relative_button, self.phasor_absolute_button):
            button.setObjectName("toggle"); button.setCheckable(True); self.phasor_mode_group.addButton(button)
            phasor_modes.addWidget(button)
        self.phasor_warning = label("")
        self.phasor_warning.setStyleSheet("font-size:10px;font-weight:600;color:#ff8585")
        self.phasor_warning.setVisible(False)
        phasor_modes.addStretch(1); phasor_modes.addWidget(self.phasor_warning); col.addLayout(phasor_modes)
        self.phasor_source_label = label("CT Location: UNKNOWN · Фазор не доступен до чтения настройки")
        self.phasor_source_label.setStyleSheet("font-size:10px;color:#9fb0c5")
        self.phasor_source_label.setWordWrap(True)
        self.phasor_source_label.setVisible(False)
        col.addWidget(self.phasor_source_label)
        fit_settings = QHBoxLayout()
        fit_settings.addWidget(label("Допуск согласования окон по 64 отсчёта, °:"))
        self.phasor_window_tolerance = QDoubleSpinBox()
        self.phasor_window_tolerance.setRange(0.1, 90.0)
        self.phasor_window_tolerance.setDecimals(1)
        self.phasor_window_tolerance.setSingleStep(1.0)
        self.phasor_window_tolerance.setValue(float(QSettings("SiluminVostok", "AHFControl").value(
            "phasor/window_phase_tolerance_deg", 20.0)))
        self.phasor_window_tolerance.setToolTip(
            "Максимальная разница фаз между первыми и следующими 64 отсчётами. "
            "При превышении общего фазора напряжений нет."
        )
        fit_settings.addWidget(self.phasor_window_tolerance)
        fit_settings.addWidget(label("Допуск между захватами, °:"))
        self.phasor_stability_tolerance = QDoubleSpinBox()
        self.phasor_stability_tolerance.setRange(0.01, 30.0)
        self.phasor_stability_tolerance.setDecimals(2)
        self.phasor_stability_tolerance.setSingleStep(0.05)
        self.phasor_stability_tolerance.setValue(float(QSettings("SiluminVostok", "AHFControl").value(
            "phasor/stability_tolerance_deg", 0.1)))
        self.phasor_stability_tolerance.setToolTip(
            "Допуск углов между тремя последовательными waveform-захватами. "
            "До прохождения этого условия результат остаётся экспериментальным."
        )
        fit_settings.addWidget(self.phasor_stability_tolerance)
        fit_settings.addStretch(1)
        col.addLayout(fit_settings)
        vector_row = QHBoxLayout(); vector_row.setSpacing(8)
        vector_row.addWidget(label("Векторы:"))
        self.phasor_vector_checks = []
        for index, text in enumerate(("U L1", "U L2", "U L3", "I L1", "I L2", "I L3")):
            check = QCheckBox(text); check.setChecked(True)
            check.toggled.connect(lambda checked, i=index: self.phasor_canvas.set_vector_visible(i, checked))
            self.phasor_vector_checks.append(check); vector_row.addWidget(check)
        vector_row.addWidget(label("Сплошная — U · пунктир — I"))
        vector_row.addStretch(1)
        self.phasor_export_button = QPushButton("Сохранить CSV")
        self.phasor_import_button = QPushButton("Открыть CSV")
        self.phasor_diagnostics_button = QPushButton("Диагностика данных")
        self.phasor_export_button.clicked.connect(self._export_phasor_csv)
        self.phasor_import_button.clicked.connect(self._import_phasor_csv)
        self.phasor_diagnostics_button.clicked.connect(self._show_phasor_diagnostics)
        vector_row.addWidget(self.phasor_export_button); vector_row.addWidget(self.phasor_import_button)
        vector_row.addWidget(self.phasor_diagnostics_button)
        col.addLayout(vector_row)
        self.phasor_table = PhasorDataTable()
        self.phasor_table.setToolTip("")
        col.addWidget(self.phasor_table)
        self.phasor_canvas = PhasorCanvas(); self.phasor_canvas.setMinimumSize(140, 160)
        self.phasor_canvas.setMaximumHeight(250)
        col.addWidget(self.phasor_canvas, 1)
        self.phasor_sequence_label = label("Последовательность: недостаточно данных об осциллограммах")
        col.addWidget(self.phasor_sequence_label)
        self.phasor_sample_label = label("Выборка фазора: нет данных")
        col.addWidget(self.phasor_sample_label)
        self.phasor_relative_button.setChecked(True)
        self.phasor_relative_button.clicked.connect(lambda: self._set_phasor_mode(True))
        self.phasor_absolute_button.clicked.connect(lambda: self._set_phasor_mode(False))
        self.phasor_window_tolerance.valueChanged.connect(self._on_phasor_tolerance_changed)
        self.phasor_stability_tolerance.valueChanged.connect(self._on_phasor_stability_tolerance_changed)
        self.phasor_latest = None
        self.phasor_bundle: dict | None = None
        self.phasor_angle_history = [deque(maxlen=3) for _ in range(3)]
        self.phasor_voltage_angle_history = [deque(maxlen=3) for _ in range(3)]
        self.phasor_channel_angle_history = [deque(maxlen=3) for _ in range(6)]
        self.phasor_sequence_history = deque(maxlen=3)
        self.phasor_last_source: str | None = None
        self.phasor_last_history_cycle = None
        self.phasor_panel_widget = box
        wave_host = QWidget(); wave_grid = QGridLayout(wave_host)
        wave_grid.setContentsMargins(0, 0, 0, 0); wave_grid.setSpacing(8)
        self.dashboard_waveforms = {}
        self.dashboard_waveform_labels = {}
        for i, (key, title) in enumerate((("harmonics", "Гармоники · Grid THDI"),
                ("load_current", "Ток нагрузки · Load I"),
                ("compensation_current", "Ток компенсации · Comp. I"),
                ("grid_current", "Ток сети · Grid I"))):
            card, column = panel(title)
            column.setContentsMargins(8, 6, 8, 6); column.setSpacing(3)
            if key == "harmonics":
                self.dashboard_harmonic_heading = column.itemAt(0).widget()
                canvas = HistogramChart(compact=True)
                canvas.set_data({}, list(range(3, 50, 2)))
            else:
                canvas = MultiSignalWaveformCanvas(); canvas.compact = True
                canvas.setMinimumSize(150, 110)
                canvas.set_selection([f"{key}_{phase}" for phase in ("l1", "l2", "l3")])
            column.addWidget(canvas, 1)
            status = label("Ожидание данных"); column.addWidget(status)
            self.dashboard_waveforms[key] = canvas
            self.dashboard_waveform_labels[key] = status
            wave_grid.addWidget(card, i // 2, i % 2)
        for i in range(2):
            wave_grid.setRowStretch(i, 1); wave_grid.setColumnStretch(i, 1)
        grid.addWidget(wave_host, 1, 2, 3, 4)

        extras_box, extras_col = panel("Дополнительные параметры")
        minis = QHBoxLayout(); minis.setContentsMargins(0, 0, 0, 0); minis.setSpacing(6)
        for title, key in (("ТЕМПЕРАТУРА 1", "temp1"), ("ТЕМПЕРАТУРА 2", "temp2"),
                           ("ТЕМПЕРАТУРА 3", "temp3"), ("COS φ · L1", "pf_l1"),
                           ("COS φ · L2", "pf_l2"), ("COS φ · L3", "pf_l3")):
            sub = QFrame(); sub.setObjectName("subpanel"); sub.setMaximumWidth(118)
            v = QVBoxLayout(sub); v.setContentsMargins(9, 6, 9, 6); v.setSpacing(3)
            heading = label(title); heading.setStyleSheet("font-size:10px")
            v.addWidget(heading)
            item = label("—", "value"); item.setStyleSheet("font-size:16px"); self.metrics[key] = item
            v.addWidget(item); minis.addWidget(sub, 0, Qt.AlignmentFlag.AlignLeft)
        minis.addStretch(1)
        extras_col.addLayout(minis); extras_col.addStretch(1)
        grid.addWidget(extras_box, 3, 0, 1, 2)
        layout.addWidget(grid_host, 1)
        return w

    def _phasor_page(self) -> QWidget:
        w, layout = self._page("Фазор сети", "Экспериментальное измерение фазовых соотношений по waveform Sinexcel")
        self.phasor_widget = PhasorWidget(self.settings, w)
        self.phasor_widget.set_engineering_mode(False)
        self.phasor_widget.compensation_capture_changed.connect(self._set_phasor_compensation_capture)
        self.phasor_widget.global_angles_requested.connect(self._open_global_angle_settings)
        layout.addWidget(self.phasor_widget, 1)
        return w

    def _measurements(self) -> QWidget:
        w, layout = self._page("Измерения", "Текущие электрические параметры по фазам")
        layout.setContentsMargins(24, 12, 24, 10); layout.setSpacing(7)
        box, col = panel("Таблица измерений")
        col.setContentsMargins(15, 7, 15, 7); col.setSpacing(4)
        self.measure_table = CopyableTableWidget(0, 5); self.measure_table.setHorizontalHeaderLabels(["Параметр", "L1", "L2", "L3", "Ед."])
        self.measure_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        rows = [("Ток нагрузки", "load_current", "A"), ("THDi нагрузки", "load_thdi", "%"),
                ("Ток фильтра", "comp_current", "A"), ("Ток сети", "grid_current", "A"),
                ("THDi сети", "grid_thdi", "%"), ("Активная мощность нагрузки", "load_kw", "kW"),
                ("Реактивная мощность сети", "grid_kvar", "kVar"), ("COSPHI сети", "grid_pf", "")]
        self.measure_table.setStyleSheet("QHeaderView::section { background:#152235; color:#9fb0c5; padding:1px 3px; border:0; }")
        self.measure_table.horizontalHeader().setFixedHeight(26)
        self.measure_table.verticalHeader().setVisible(False)
        self.measure_table.verticalHeader().setMinimumSectionSize(18)
        self.measure_table.verticalHeader().setDefaultSectionSize(19)
        self.measure_table.setFixedHeight(26 + len(rows) * 19 + 4)
        self.measure_keys = []
        for name, key, unit in rows:
            r = self.measure_table.rowCount(); self.measure_table.insertRow(r)
            self.measure_table.setRowHeight(r, 19)
            for c, text in enumerate((name, "—", "—", "—", unit)):
                self.measure_table.setItem(r, c, QTableWidgetItem(text))
            self.measure_keys.append(key)
        col.addWidget(self.measure_table); layout.addWidget(box)
        self.waveform_panel = SignalWaveformPanel()
        self.waveform_panel.selection_changed.connect(self._set_waveform_selection)
        self.waveform_panel.interval_changed.connect(self._set_waveform_interval)
        self.waveform_panel.capture_changed.connect(self._set_waveform_capture)
        self.waveform_panel.axis_combo.currentIndexChanged.connect(self._sync_dashboard_axis)
        layout.addWidget(self.waveform_panel, 1)
        return w

    def _harmonics(self) -> QWidget:
        w, layout = self._page("Гармоники", "Histogram-регистры Sinexcel Ultra AHF · диагностическое отображение до подтверждения структуры точек")
        controls_box, controls = panel("Параметры отображения")
        row = QHBoxLayout()
        self.histogram_kind = QComboBox()
        self.histogram_kind.addItem("Напряжение сети · Grid THDU", "grid_thdu")
        self.histogram_kind.addItem("Ток нагрузки · Load THDI", "load_thdi")
        self.histogram_kind.addItem("Ток сети · Grid THDI", "grid_thdi")
        self.histogram_kind.setCurrentIndex(2)
        self.histogram_kind.currentIndexChanged.connect(self._histogram_selection_changed)
        row.addWidget(label("Измерение:")); row.addWidget(self.histogram_kind)
        self.histogram_parity = QComboBox()
        self.histogram_parity.addItem("Все точки", "all")
        self.histogram_parity.addItem("Чётные", "even")
        self.histogram_parity.addItem("Нечётные", "odd")
        self.histogram_parity.setCurrentIndex(2)
        self.histogram_parity.currentIndexChanged.connect(self._histogram_update_chart)
        row.addWidget(label("Отображать:")); row.addWidget(self.histogram_parity)
        row.addWidget(label("Макс. точек:"))
        self.histogram_max_points = QSpinBox(); self.histogram_max_points.setRange(1, 50); self.histogram_max_points.setValue(50)
        self.histogram_max_points.valueChanged.connect(self._histogram_update_chart)
        row.addWidget(self.histogram_max_points)
        # Histogram is read only on explicit user request via the Refresh button.
        self.histogram_refresh_button = QPushButton("Обновить")
        self.histogram_refresh_button.setObjectName("primary")
        self.histogram_refresh_button.clicked.connect(self._request_histogram_read)
        row.addWidget(self.histogram_refresh_button)
        self.pdf_report_button = QPushButton("Отчёт PDF")
        self.pdf_report_button.clicked.connect(self._pdf_report_dialog)
        row.addWidget(self.pdf_report_button)
        scale_row = QWidget()
        scale_layout = QHBoxLayout(scale_row); scale_layout.setContentsMargins(0, 0, 0, 0)
        scale_layout.addWidget(label("Период автомасштаба:"))
        self.histogram_scale_period = QDoubleSpinBox()
        self.histogram_scale_period.setRange(0.5, 300.0)
        self.histogram_scale_period.setDecimals(1)
        self.histogram_scale_period.setSuffix(" с")
        self.histogram_scale_period.setValue(float(self.settings.value("histogram/scale_period", 5.0)))
        self.histogram_scale_period.valueChanged.connect(self._histogram_scale_period_changed)
        scale_layout.addWidget(self.histogram_scale_period); scale_layout.addStretch(1)
        row.addStretch(1)
        controls.addLayout(row)
        controls.addWidget(self._engineering_only(scale_row))
        layout.addWidget(controls_box)

        summary_box, summary = panel("THDI / THDU")
        summary_row = QHBoxLayout()
        self.histogram_thd_labels = {}
        for phase in ("L1", "L2", "L3"):
            item = label(f"{phase}: —")
            item.setStyleSheet("font-weight:700;padding:5px;color:" + {"L1":"#f2cf36","L2":"#35c96b","L3":"#ef4545"}[phase])
            self.histogram_thd_labels[phase] = item
            summary_row.addWidget(item)
        summary_row.addStretch(1)
        summary.addLayout(summary_row)
        self.histogram_status = label("Ожидание чтения Histogram.")
        self._engineering_only(self.histogram_status)
        self.histogram_status.setWordWrap(True)
        summary.addWidget(self.histogram_status)
        layout.addWidget(summary_box)

        chart_box, chart_col = panel("Сравнение трёх фаз · L1 жёлтый / L2 зелёный / L3 красный")
        chart_nav = QHBoxLayout()
        self.histogram_left_button = QPushButton("◀")
        self.histogram_right_button = QPushButton("▶")
        self.histogram_left_button.clicked.connect(lambda: self.histogram_scroll.horizontalScrollBar().setValue(
            self.histogram_scroll.horizontalScrollBar().value() - 500))
        self.histogram_right_button.clicked.connect(lambda: self.histogram_scroll.horizontalScrollBar().setValue(
            self.histogram_scroll.horizontalScrollBar().value() + 500))
        chart_nav.addWidget(self.histogram_left_button); chart_nav.addWidget(self.histogram_right_button)
        self.histogram_scroll_hint = label("Прокрутка по горизонтали — полный диапазон точек")
        chart_nav.addWidget(self.histogram_scroll_hint)
        chart_nav.addStretch(1)
        self.histogram_export_button = QPushButton("Сохранить диаграмму PNG")
        self.histogram_export_button.clicked.connect(self._export_histogram_image)
        harmonic_angles_button = QPushButton("Углы и CompRate…")
        harmonic_angles_button.clicked.connect(self._open_harmonic_angles)
        global_angles_button = QPushButton("Общие смещения углов…")
        global_angles_button.clicked.connect(self._open_global_angle_settings)
        chart_nav.addWidget(global_angles_button)
        chart_nav.addWidget(harmonic_angles_button)
        chart_nav.addWidget(self.histogram_export_button)
        chart_col.addLayout(chart_nav)
        self.histogram_scroll = QScrollArea()
        self.histogram_scroll.setWidgetResizable(True)
        self.histogram_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.histogram_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.histogram_chart = HistogramChart()
        self.histogram_chart.set_scale_period(self.histogram_scale_period.value())
        self.histogram_scroll.setWidget(self.histogram_chart)
        def update_navigation(*_args):
            needed = self.histogram_scroll.horizontalScrollBar().maximum() > 0
            for widget in (self.histogram_left_button, self.histogram_right_button, self.histogram_scroll_hint):
                widget.setVisible(needed)
        self.histogram_scroll.horizontalScrollBar().rangeChanged.connect(update_navigation)
        update_navigation()
        chart_col.addWidget(self.histogram_scroll, 1)
        layout.addWidget(chart_box, 1)

        diag_box, diag_col = panel("Диагностика сырых данных · 80 байт на фазу")
        diag_header = QHBoxLayout()
        diag_header.addWidget(label("HEX / DEC по двум байтам каждого Modbus-регистра"))
        diag_header.addStretch(1)
        self.histogram_csv_button = QPushButton("Выгрузить CSV")
        self.histogram_csv_button.clicked.connect(self._export_histogram_csv)
        diag_header.addWidget(self.histogram_csv_button)
        diag_col.addLayout(diag_header)
        self.histogram_raw_table = QTableWidget(40, 7)
        self.histogram_raw_table.setHorizontalHeaderLabels(["Смещение", "L1 HEX", "L1 DEC", "L2 HEX", "L2 DEC", "L3 HEX", "L3 DEC"])
        self.histogram_raw_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.histogram_raw_table.verticalHeader().setVisible(False)
        self.histogram_raw_table.setMaximumHeight(190)
        diag_col.addWidget(self.histogram_raw_table)
        layout.addWidget(self._engineering_only(diag_box))
        self.histogram_timer = QTimer(self)
        self.histogram_timer.timeout.connect(self._request_histogram_read)
        self.histogram_data = None
        self.histogram_last_success = None
        return w

    def _histogram_scale_period_changed(self, value):
        self.settings.setValue("histogram/scale_period", float(value))
        self.settings.sync()
        self.histogram_chart.set_scale_period(value)

    def _histogram_selection_changed(self, *_args):
        kind = self.histogram_kind.currentData()
        self.dashboard_harmonic_heading.setText("ГАРМОНИКИ · " + self.histogram_kind.currentText().split(" · ")[-1])
        self.dashboard_waveforms["harmonics"].set_data({}, list(range(3, 50, 2)))
        self.dashboard_waveform_labels["harmonics"].setText("Ожидание данных")
        if self.worker and self.worker.isRunning():
            self.worker.set_dashboard_histogram_kind(kind)
        if hasattr(self, "histogram_data") and self.histogram_data:
            self.histogram_status.setText("Измерение изменено. Нажмите «Обновить» для чтения выбранных регистров.")

    def _histogram_auto_changed(self, enabled: bool):
        # Automatic Histogram polling is intentionally disabled.
        self.histogram_timer.stop()

    def _request_histogram_read(self):
        if self.pages.currentIndex() != 3:
            return
        if not self.worker or not self.worker.isRunning():
            self.histogram_status.setText("Нет подключения. Histogram не прочитан; старые данные не считаются актуальными.")
            return
        if getattr(self, "histogram_read_pending", False):
            return
        self.histogram_read_pending = True
        self.histogram_refresh_button.setEnabled(False)
        self.histogram_status.setText("Чтение трёх фаз Histogram и соответствующих Float32 THD…")
        self.worker.request_histogram({"kind": self.histogram_kind.currentData()})

    def on_histogram_completed(self, result: dict):
        self.histogram_read_pending = False
        self.histogram_refresh_button.setEnabled(True)
        if not result.get("success"):
            self._log("ERROR", "Вкладка «Гармоники»: ошибка чтения")
        if not result.get("success"):
            self.histogram_status.setText("Ошибка чтения Histogram: " + "; ".join(
                f"{key}: {value}" for key, value in result.get("errors", {}).items()
            ) + ". Данные не обновлены.")
            return
        self.histogram_data = result
        self.histogram_last_success = datetime.fromtimestamp(result["received_at"])
        kind = result["kind"]
        thd_names = {"grid_thdu": "Grid THDU", "load_thdi": "Load THDI", "grid_thdi": "Grid THDI"}
        for phase in ("L1", "L2", "L3"):
            words = result.get("thd", {}).get(phase)
            if words and len(words) == 2:
                value = decode_float32_be([int(words[0]), int(words[1])])
                self.histogram_thd_labels[phase].setText(f"{phase}: {value:.3f}%")
            else:
                self.histogram_thd_labels[phase].setText(f"{phase}: нет данных")
        self._histogram_update_chart()
        self._histogram_update_raw_table()
        self.histogram_status.setText(
            f"Чтение успешно · {thd_names[kind]} · {self.histogram_last_success:%d.%m.%Y %H:%M:%S}. "
            "ВНИМАНИЕ: структура 80 байт ещё не подтверждена. График показывает первые 60 сырых байтовых позиций "
            "без назначения номера гармоники, единиц и коэффициента масштаба."
        )

    def _histogram_update_chart(self, *_args):
        if not getattr(self, "histogram_data", None):
            return
        parity = self.histogram_parity.currentData()
        indices = list(range(1, self.histogram_max_points.value() + 1))
        if parity == "even":
            indices = [i for i in indices if i % 2 == 0]
        elif parity == "odd":
            indices = [i for i in indices if i % 2 == 1]
        phase_values = {}
        for phase in ("L1", "L2", "L3"):
            raw = self.histogram_data["phases"].get(phase, {}).get("bytes", [])
            phase_values[phase] = raw[:60]
        if self.histogram_chart.visible_indices != indices:
            self.histogram_chart.scale_updated = None
        self.histogram_chart.set_data(phase_values, indices, show_values=parity != "all")

    def _histogram_update_raw_table(self):
        if not self._poll_intervals_unlocked:
            return
        if not getattr(self, "histogram_data", None):
            return
        base = {"grid_thdu":0x0B00,"load_thdi":0x0B78,"grid_thdi":0x0BF0}[self.histogram_data["kind"]]
        for row in range(40):
            self.histogram_raw_table.setItem(row, 0, QTableWidgetItem(f"+0x{row:02X}"))
            for phase_index, phase in enumerate(("L1", "L2", "L3")):
                words = self.histogram_data["phases"][phase]["words"]
                word = int(words[row])
                high, low = (word >> 8) & 0xFF, word & 0xFF
                for col, value in ((1+phase_index*2, f"{high:02X} {low:02X}"),
                                   (2+phase_index*2, f"{high} {low}")):
                    self.histogram_raw_table.setItem(row, col, QTableWidgetItem(value))

    def _export_histogram_csv(self):
        if not self._poll_intervals_unlocked:
            return
        data = getattr(self, "histogram_data", None)
        if not data:
            QMessageBox.information(self, "Экспорт CSV", "Сначала успешно прочитайте Histogram.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить диагностические данные", "sinexcel_histogram.csv", "CSV (*.csv)")
        if not path:
            return
        import csv
        kind = data["kind"]
        base = {"grid_thdu":0x0B00,"load_thdi":0x0B78,"grid_thdi":0x0BF0}[kind]
        with open(path, "w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream, delimiter=";")
            writer.writerow(["Timestamp", datetime.fromtimestamp(data["received_at"]).isoformat()])
            writer.writerow(["Measurement", kind])
            writer.writerow(["Phase", "StartAddress", "RegisterCount", "RegisterAddress", "RawWord", "Byte1_HEX", "Byte1_DEC", "Byte2_HEX", "Byte2_DEC"])
            for phase in ("L1","L2","L3"):
                for index, word in enumerate(data["phases"][phase]["words"]):
                    high, low = (int(word)>>8)&255, int(word)&255
                    writer.writerow([phase, f"0x{base+('L1','L2','L3').index(phase)*0x28:04X}", 40,
                                     f"0x{base+('L1','L2','L3').index(phase)*0x28+index:04X}",
                                     f"0x{int(word):04X}", f"{high:02X}", high, f"{low:02X}", low])
        self.histogram_status.setText(f"CSV сохранён: {path}")

    def _pdf_report_dialog(self):
        from services.pdf_report import OPTIONS, HARMONIC_SELECTION
        if not self.worker or not self.worker.isRunning():
            QMessageBox.warning(self, 'Отчёт PDF', 'Подключите фильтр.'); return
        dialog = QDialog(self); dialog.setWindowTitle('Отчёт PDF'); layout = QVBoxLayout(dialog)
        org = QLineEdit(str(self.settings.value('report/org',''))); layout.addWidget(QLabel('Организация')); layout.addWidget(org)
        mode = QComboBox(); mode.addItems(['Текущие измерения','Зафиксировать ДО','Сравнительный отчёт (ДО и ПОСЛЕ)']); layout.addWidget(mode)
        parity = QComboBox()
        for key, label in HARMONIC_SELECTION.items():
            parity.addItem(label, key)
        parity.setCurrentIndex(max(0, parity.findData(str(self.settings.value('report/parity', 'odd')))))
        layout.addWidget(QLabel('Гармоники для отчёта')); layout.addWidget(parity)
        checks = {}
        saved = self.settings.value('report/sections',list(OPTIONS)[:8])
        for key,name in OPTIONS.items():
            c=QCheckBox(name); c.setChecked(key in saved); checks[key]=c; layout.addWidget(c)
        ok=QPushButton('Продолжить'); ok.clicked.connect(dialog.accept); layout.addWidget(ok)
        cancel=QPushButton('Отмена'); cancel.clicked.connect(dialog.reject); layout.addWidget(cancel)
        if not dialog.exec():return
        selected=[k for k,c in checks.items() if c.isChecked()]
        if not selected:return
        if 'tables' in selected and not any(k in selected for k in ('load_thdi','grid_thdi','grid_thdu')):
            QMessageBox.warning(self,'Отчёт PDF','Для таблиц выберите спектр.');return
        self.settings.setValue('report/parity',parity.currentData());self.settings.setValue('report/org',org.text());self.settings.setValue('report/sections',selected);self.settings.sync()
        before=None
        if mode.currentIndex()==2:
            try:before=json.loads(str(self.settings.value('report/before','')))
            except Exception:before=None
            if not before or not set(selected).issubset(before['selected']):
                QMessageBox.warning(self,'Отчёт PDF','Сначала зафиксируйте ДО с выбранными разделами.');return
        path=''
        if mode.currentIndex()!=1:
            safe=re.sub(r'[^\w.-]+','_',org.text())
            path,_=QFileDialog.getSaveFileName(self,'Сохранить PDF',f'AHF_Report_{safe}_{datetime.now():%Y-%m-%d_%H-%M-%S}.pdf','PDF (*.pdf)')
            if not path:return
            if not path.lower().endswith('.pdf'):path+='.pdf'
        self.pdf_report_button.setEnabled(False);self.pdf_report_button.setText('Сбор данных…')
        self.worker.request_report(dict(selected=selected,org=org.text(),mode=mode.currentIndex(),path=path,before=before,parity=parity.currentData()))

    def _pdf_report_received(self,result):
        from services.pdf_report import render
        from PySide6.QtCore import QThread
        self.pdf_report_button.setEnabled(True);self.pdf_report_button.setText('Отчёт PDF')
        if 'error' in result:
            QMessageBox.warning(self,'Отчёт PDF',result['error']);return
        d=result['snapshot'];r=result['request']
        if d['errors'] and QMessageBox.question(self,'Отчёт PDF','Часть данных недоступна. Продолжить?') != QMessageBox.StandardButton.Yes:return
        if r['mode']==1:
            self.settings.setValue('report/before',json.dumps(d));self.settings.sync();QMessageBox.information(self,'Отчёт PDF','Измерения ДО сохранены.');return
        before=r['before']
        if before and before['identity']!=d['identity']:
            QMessageBox.warning(self,'Отчёт PDF','Измерения относятся к разным подключениям.');return
        logo=self.resource_root / 'ui' / 'assets' / 'silumin_vostok_logo.jpg'
        class Writer(QThread):
            done=Signal(str)
            def run(self):
                try:render(r['path'],r['org'],[before,d] if before else [d],r['selected'],logo,r.get('parity','all'));self.done.emit('')
                except Exception as exc:self.done.emit(str(exc))
        self._pdf_writer=Writer(self);self.pdf_report_button.setEnabled(False)
        def finished(error):
            self.pdf_report_button.setEnabled(True)
            if error:QMessageBox.warning(self,'Отчёт PDF',error);return
            from PySide6.QtGui import QDesktopServices
            from PySide6.QtCore import QUrl
            msg=QMessageBox(self);msg.setWindowTitle('Отчёт PDF');msg.setText('Отчёт успешно сохранён')
            a=msg.addButton('Открыть отчёт',QMessageBox.ButtonRole.ActionRole);b=msg.addButton('Открыть папку',QMessageBox.ButtonRole.ActionRole);msg.addButton('Закрыть',QMessageBox.ButtonRole.RejectRole);msg.exec()
            if msg.clickedButton()==a:QDesktopServices.openUrl(QUrl.fromLocalFile(r['path']))
            if msg.clickedButton()==b:QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(r['path']).parent)))
        self._pdf_writer.done.connect(finished);self._pdf_writer.start()

    def _export_histogram_image(self):
        if not getattr(self, "histogram_data", None):
            QMessageBox.information(self, "Экспорт диаграммы", "Сначала успешно прочитайте Histogram.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить диаграмму", "sinexcel_histogram.png", "PNG (*.png)")
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        self.histogram_chart.exporting = True
        try: saved = self.histogram_chart.grab().save(path, "PNG")
        finally: self.histogram_chart.exporting = False
        if saved:
            self.histogram_status.setText(f"Диаграмма сохранена: {path}")
        else:
            QMessageBox.warning(self, "Экспорт диаграммы", "Не удалось сохранить изображение.")

    def _registers(self) -> QWidget:
        w, layout = self._page("Параметры", "Полный список параметров карты Silumin-Vostok V3.0")
        profile_actions = QVBoxLayout()
        profile_buttons = QHBoxLayout()
        self.profile_save_button = QPushButton("Сохранить параметры")
        self.profile_save_button.setObjectName("primary")
        self.profile_save_button.clicked.connect(self.save_parameter_profile)
        self.profile_load_button = QPushButton("Загрузить параметры")
        self.profile_load_button.clicked.connect(self.load_parameter_profile)
        profile_buttons.addWidget(self.profile_save_button)
        profile_buttons.addWidget(self.profile_load_button)
        profile_buttons.addStretch(1)
        self.register_language_button = QPushButton("RU / EN")
        self.register_language_button.setMinimumWidth(100)
        self.register_language_button.clicked.connect(lambda: self._change_register_language("en" if self._register_language == "ru" else "ru"))
        profile_buttons.addWidget(self.register_language_button)
        from PySide6.QtWidgets import QApplication
        language_manager = QApplication.instance().interface_language
        self.interface_language_combo = QComboBox()
        self.interface_language_combo.addItem("Русский", "ru")
        self.interface_language_combo.addItem("English", "en")
        self.interface_language_combo.setCurrentIndex(1 if language_manager.language == "en" else 0)
        def change_interface_language(index):
            language = self.interface_language_combo.itemData(index)
            language_manager.change(language)
            self._change_register_language(language)
        self.interface_language_combo.currentIndexChanged.connect(change_interface_language)
        profile_buttons.addWidget(label("Язык интерфейса / Interface language"))
        profile_buttons.addWidget(self.interface_language_combo)

        profile_actions.addLayout(profile_buttons)
        self.profile_status = label("")
        self._engineering_only(self.profile_status)
        self.profile_status.setWordWrap(True)
        profile_actions.addWidget(self.profile_status)
        layout.addLayout(profile_actions)
        box, col = panel("Каталог регистров по категориям")
        self.register_tree = CopyableTreeWidget()
        self._register_headers = ["Параметр / категория", "Функция", "Адрес HEX", "Байт", "Тип данных", "Текущее значение", "Доступ", "Новое значение", "Диапазон и примечание"]
        self.register_tree.setHeaderLabels(self._register_headers)
        self.register_tree.setAlternatingRowColors(True)
        # Embedded editors can be taller than plain text rows. Let Qt calculate
        # each row from its widget size so combo boxes never spill into neighbors.
        self.register_tree.setUniformRowHeights(False)
        tree_palette = self.register_tree.palette()
        tree_palette.setColor(QPalette.ColorRole.Base, QColor("#182638"))
        tree_palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#202d40"))
        tree_palette.setColor(QPalette.ColorRole.Text, QColor("#e8eef7"))
        tree_palette.setColor(QPalette.ColorRole.Highlight, QColor("#28527a"))
        tree_palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
        self.register_tree.setPalette(tree_palette)
        self.register_tree.setColumnWidth(0, 270); self.register_tree.setColumnWidth(1, 145)
        self.register_tree.setColumnWidth(2, 85); self.register_tree.setColumnWidth(3, 48)
        self.register_tree.setColumnWidth(4, 155); self.register_tree.setColumnWidth(5, 135)
        self.register_tree.setColumnWidth(6, 55); self.register_tree.setColumnWidth(7, 190); self.register_tree.setColumnWidth(8, 290)
        self.register_tree.header().setStretchLastSection(True)
        self._update_register_column_visibility()

        self._register_category_labels = []
        categories = {
            "Status_FC02": "Статус и аварии (FC02)",
            "Analog_FC03_FC04": "Аналоговые измерения (FC03/FC04)",
            "Wave_Histogram": "Осциллограммы и гистограмма",
            "Info": "Информация о приборе и мониторе",
            "Settings_0x2000": "Основные настройки · 0x2000",
            "Phase_Offsets": "Фазовые углы · 0x2800",
            "Comp_Degree": "Степень компенсации гармоник · 0x2A00",
            "No_Init_0x2C00": "Команды и калибровки · 0x2C00",
            "Harmonic_Modes": "Режимы компенсации гармоник",
            "Other": "Прочие области",
        }
        map_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])) / "registers" / "register_map.json"
        with map_path.open("r", encoding="utf-8") as stream:
            records = json.load(stream)
        self.register_records = records

        self._register_roots = [
            (QTreeWidgetItem(self.register_tree, ["РЕГИСТРЫ ДЛЯ ЧТЕНИЯ", "", "", "", "", "", "", "", ""]), "РЕГИСТРЫ ДЛЯ ЧТЕНИЯ"),
            (QTreeWidgetItem(self.register_tree, ["РЕГИСТРЫ ДЛЯ ЗАПИСИ", "", "", "", "", "", "", "", ""]), "РЕГИСТРЫ ДЛЯ ЗАПИСИ"),
        ]
        read_root, write_root = (entry[0] for entry in self._register_roots)
        read_root.setExpanded(False); write_root.setExpanded(False)
        category_order = list(categories)
        for access_group, root_item, access_letter in (("read", read_root, "R"), ("write", write_root, "W")):
            for sheet in category_order:
                items = [r for r in records if r["sheet"] == sheet and access_letter in r["access"].upper()]
                if not items:
                    continue
                engineering_name = f"{categories[sheet]} · {len(items)} записей"
                public_name = categories[sheet].split(" · ", 1)[0].split(" (FC", 1)[0]
                category = QTreeWidgetItem(root_item, [engineering_name if self._poll_intervals_unlocked else public_name, "", "", "", "", "", "", "", ""])
                self._register_category_labels.append((category, public_name, engineering_name))
                for record in items:
                    detail = " · ".join(x for x in (record["unit"], record["range"], record["note"]) if x)
                    function = record["function"]
                    if access_group == "write" and "FC16" not in function:
                        function = f"{function}; FC16 write"
                    entry = QTreeWidgetItem(category, [record["name"], function, record["address"],
                                                      record["bytes"], record["data_type"], "Ожидание чтения",
                                                      record["access"], "", detail])
                    entry.setData(0, Qt.ItemDataRole.UserRole, record)
                    entry.setToolTip(8, detail or record["name"])
                    self.register_value_items.append((entry, record))
                    if access_group == "write":
                        self._install_register_editor(entry, record)
        self._update_register_column_visibility()
        self._apply_register_language()
        scan_controls = QHBoxLayout()
        self.register_scan_button = QPushButton("Прочитать доступные регистры")
        self.register_scan_button.setObjectName("primary")
        self.register_scan_button.setEnabled(False)
        self.register_scan_button.clicked.connect(self.request_register_scan)
        self.register_scan_status = label("Подключитесь к фильтру: чтение при открытии и каждые 5 с.")
        self._engineering_only(self.register_scan_status)
        self.register_scan_status.setWordWrap(True)
        scan_controls.addWidget(self.register_scan_button); scan_controls.addWidget(self.register_scan_status, 1)
        col.addLayout(scan_controls)
        self.register_edit_status = label("Запись доступна после чтения параметров с прибора.")
        self._engineering_only(self.register_edit_status)
        self.register_edit_status.setWordWrap(True)
        col.addWidget(self.register_edit_status)
        col.addWidget(self.register_tree, 1)
        self.register_tree.currentItemChanged.connect(lambda *_args: self._commit_pending_register_input())
        col.addWidget(self._engineering_only(label(f"Загружено записей карты: {sum(1 for r in records if 'R' in r['access'].upper())} на чтение; {sum(1 for r in records if 'W' in r['access'].upper())} на запись. HEX адреса приведены как Modbus PDU offsets. В карте есть резервные и не полностью описанные области.")))
        layout.addWidget(box, 1); return w

    @staticmethod
    def _register_write_editor_kind(record: dict) -> tuple[str | None, object, str]:
        name = str(record.get("name", ""))
        dtype = str(record.get("data_type", ""))
        access = str(record.get("access", "")).upper()
        range_text = str(record.get("range", "")).strip()
        if "W" not in access:
            return None, None, "У этого регистра нет права записи по карте."
        if "reserved" in name.casefold():
            return None, None, "Резервные адреса заблокированы."
        if record.get("sheet") == "Harmonic_Modes" and "bit field" in dtype.casefold():
            return "mode_mask", (0, 0xFFFFFFFF), "Маской Mode управляйте на вкладке «Настройка фильтра»."
        if "command" in dtype.casefold() or record.get("sheet") == "No_Init_0x2C00":
            return None, None, "Команды и калибровочные регистры не включены в редактор параметров."
        if str(record.get("bytes", "")) != "4" or "float32" not in dtype.casefold():
            return None, None, "Поддерживаются только значения Float32, явно описанные в карте."
        enum_pairs = []
        if range_text and "=" in range_text:
            for part in range_text.split(";"):
                match = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*=\s*(.+?)\s*", part)
                if not match:
                    enum_pairs = []
                    break
                enum_pairs.append((float(match.group(1)), match.group(2)))
        if enum_pairs:
            return "choice", enum_pairs, ""
        numeric = re.fullmatch(r"\[\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\]", range_text)
        if numeric:
            minimum, maximum = float(numeric.group(1)), float(numeric.group(2))
            if math.isfinite(minimum) and math.isfinite(maximum) and minimum <= maximum:
                return "number", (minimum, maximum), ""
        return None, None, "В карте нет точного списка вариантов или допустимого числового диапазона."

    def _install_register_editor(self, item: QTreeWidgetItem, record: dict):
        kind, spec, reason = self._register_write_editor_kind(record)
        if kind == "choice":
            editor = QComboBox()
            editor.addItem("— выбрать —", None)
            for code, caption in spec:
                editor.addItem(f"{code:g} — {caption}", code)
            editor.activated.connect(lambda _index, widget=editor: self._write_register_editor(widget))
        elif kind == "number":
            minimum, maximum = spec
            editor = QLineEdit()
            accuracy = re.search(r"accuracy\s+([0-9]+(?:\.[0-9]+)?)", str(record.get("note", "")), re.IGNORECASE)
            decimals = max(0, min(6, len(accuracy.group(1).partition(".")[2]) if accuracy and "." in accuracy.group(1) else (1 if accuracy else 2)))
            validator = QDoubleValidator(minimum, maximum, decimals, editor)
            validator.setNotation(QDoubleValidator.Notation.StandardNotation)
            editor.setValidator(validator)
            editor.setPlaceholderText(f"{minimum:g} … {maximum:g}")
            editor._register_decimals = decimals
            editor._register_dirty = False
            editor.textEdited.connect(lambda _text, widget=editor: setattr(widget, "_register_dirty", True))
            editor.editingFinished.connect(lambda widget=editor: self._write_register_editor(widget))
        elif kind == "mode_mask":
            editor = QLabel("см. вкладку фильтра")
            editor.setToolTip(reason)
            editor.setStyleSheet("color:#9fb0c5;padding-left:8px")
            editor.setEnabled(False)
        else:
            editor = QLabel("—")
            editor.setToolTip(reason)
            editor.setStyleSheet("color:#71859f;padding-left:8px")
            editor.setEnabled(False)
        editor._register_item = item
        editor._register_record = record
        editor._register_kind = kind
        if kind in ("number", "choice"):
            editor.setEnabled(True)
            # Global controls have generous padding; compact embedded editors
            # so their bounds stay inside their own table row.
            editor.setFixedHeight(26)
            editor.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            editor.setStyleSheet("QComboBox,QLineEdit { padding: 1px 5px; min-height: 18px; max-height: 20px; }")
            editor.setToolTip("Сначала прочитайте параметры; выбор отправится сразу" if kind == "choice" else
                              f"Сначала прочитайте параметры; диапазон {spec[0]:g} … {spec[1]:g}; Enter или переход к другой строке отправит запись")
            self.register_editor_rows.append((item, record, editor, kind))
        self.register_tree.setItemWidget(item, 7, editor)
        item.setSizeHint(7, editor.sizeHint())

    def _register_connection_ready(self) -> bool:
        return bool(self.worker and self.worker.isRunning()
                    and getattr(self, "_connection_state", None) == "connected")

    def _set_register_editors_enabled(self):
        # Let users inspect and edit values while offline; only transmission
        # is gated by _register_connection_ready().
        ready = not self.register_write_pending and not self.register_bulk_active
        tree = self.register_tree
        vertical = tree.verticalScrollBar().value()
        horizontal = tree.horizontalScrollBar().value()
        # Disabling a focused embedded editor lets Qt advance focus through
        # the remaining editors, scrolling the tree to the last one.
        focused = tree.focusWidget()
        if not ready and focused is not None and tree.isAncestorOf(focused):
            tree.setFocus(Qt.FocusReason.OtherFocusReason)
        for _item, _record, editor, kind in self.register_editor_rows:
            enabled = ready and kind in ("number", "choice")
            if editor.isEnabled() != enabled:
                editor.setEnabled(enabled)
        tree.verticalScrollBar().setValue(vertical)
        tree.horizontalScrollBar().setValue(horizontal)
        if hasattr(self, "profile_save_button"):
            profile_busy = self.register_bulk_active or self.register_write_pending
            self.profile_save_button.setEnabled(not profile_busy)
            self.profile_load_button.setEnabled(not profile_busy)
            if hasattr(self, "filter_csv_button"):
                self.filter_csv_button.setEnabled(not profile_busy and not getattr(self, "_csv_export_pending", False))
        if hasattr(self, "register_scan_button"):
            self.register_scan_button.setEnabled(
                bool(self.worker and self.worker.isRunning())
                and not self.register_bulk_active and not self.register_write_pending
            )
        if hasattr(self, "filter_refresh_button"):
            self.filter_refresh_button.setEnabled(
                bool(self.worker and self.worker.isRunning())
                and not self.register_bulk_active and not self.register_write_pending
            )
        for name in ("filter_bulk_rate", "filter_bulk_angle", "filter_load_step", "filter_reset_angles_button", "filter_reset_mode3_button"):
            button = getattr(self, name, None)
            if button is not None:
                button.setEnabled(self._register_connection_ready()
                                  and not self.register_bulk_active and not self.register_write_pending)

    def _commit_pending_register_input(self):
        if self.register_write_pending:
            return
        for _item, _record, editor, kind in self.register_editor_rows:
            if kind == "number" and getattr(editor, "_register_dirty", False):
                self._write_register_editor(editor)
                return

    def _write_register_editor(self, editor: QWidget):
        kind = getattr(editor, "_register_kind", None)
        record = getattr(editor, "_register_record", None)
        item = getattr(editor, "_register_item", None)
        if not kind or not isinstance(record, dict) or item is None or self.register_write_pending:
            return
        if kind == "mode_mask":
            self.register_edit_status.setText("Маски Mode записывайте на вкладке «Настройка фильтра», где проверяются схема и исходные биты.")
            return
        if kind == "number" and not getattr(editor, "_register_dirty", False):
            return
        if self.register_bulk_active:
            return
        if not self._register_connection_ready():
            self.register_edit_status.setText("Нет подключения; запись не отправлена.")
            return
        register_key = (str(record.get("sheet", "")), str(record.get("address", "")))
        if register_key not in self.register_read_keys:
            self.register_edit_status.setText(
                f"{record.get('name')}: сначала прочитайте параметры с прибора; запись не отправлена."
            )
            if kind == "number":
                editor._register_dirty = False
                editor.clear()
            elif isinstance(editor, QComboBox):
                editor.setCurrentIndex(0)
            return
        if kind == "choice":
            selected = editor.currentData()
            if selected is None:
                return
            value = float(selected)
        else:
            raw_value = editor.text().strip().replace(",", ".")
            try:
                value = float(raw_value)
            except ValueError:
                self.register_edit_status.setText("Введите число из указанного диапазона.")
                return
            _kind, bounds, _reason = self._register_write_editor_kind(record)
            if not math.isfinite(value) or not bounds[0] <= value <= bounds[1]:
                self.register_edit_status.setText(f"Допустимый диапазон: {bounds[0]:g} … {bounds[1]:g}; запись не отправлена.")
                return
        if not math.isfinite(value):
            self.register_edit_status.setText("Некорректное число; запись не отправлена.")
            return
        current_match = re.match(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?", item.text(5).strip())
        if current_match and abs(float(current_match.group(0)) - value) < 1e-5:
            if kind == "number":
                editor._register_dirty = False
            self.register_edit_status.setText(f"{record.get('name')}: значение не изменилось.")
            return
        address = int(str(record["address"]), 16)
        words = list(struct.unpack(">HH", struct.pack(">f", value)))
        request = {"address": address, "words": words, "record": dict(record), "value": value}
        self._parameter_write_view = (self.register_tree.verticalScrollBar().value(), self.register_tree.horizontalScrollBar().value(), item)
        if address == 0x2022 and value in (0.0, 1.0):
            request["auto_ct_mode"] = "mode1" if value == 1.0 else "mode2"
        self.register_write_pending = True
        if kind == "number":
            editor._register_dirty = False
        self._set_register_editors_enabled()
        self.register_edit_status.setText(f"Запись {record.get('name')} · {value:g} поставлена в очередь FC16.")
        self.worker.request_register_write(request)

    def _handle_comp_rate_block_completed(self, request: dict, accepted: bool, message: str):
        expected = list(request.get("expected_values", []))
        originals = list(request.get("original_values", []))
        raw = request.get("readback")
        discrepancies = []
        confirmed = 0
        actual_values = []
        if accepted and raw is not None and len(raw) == 98 and len(expected) == 49:
            try:
                actual_values, mismatch_rows = verify_comp_rate_readback(expected, raw)
                confirmed = 49 - len(mismatch_rows)
                discrepancies = [
                    f"H{harmonic}: задано {target:.5f}%, прочитано {actual:.5f}%"
                    if math.isfinite(actual) else
                    f"H{harmonic}: задано {target:.5f}%, прочитано некорректное значение"
                    for harmonic, target, actual in mismatch_rows
                ]
            except (ValueError, TypeError, OverflowError, struct.error) as exc:
                discrepancies = [f"Ошибка декодирования обратного чтения: {exc}"]
        else:
            if accepted:
                discrepancies.append(
                    f"FC16 принят, но обратное чтение неполное: получено "
                    f"{len(raw) if raw is not None else 0}/98 регистров."
                )
            else:
                discrepancies.append(message or "Устройство не подтвердило FC16.")

        elapsed = max(0.0, time.perf_counter() - float(request.get("started_at", time.perf_counter())))
        fc16_durations = list(request.get("fc16_durations") or [])
        fc16_total = sum(float(v) for v in fc16_durations)
        pre_read = float(request.get("pre_read_seconds", 0.0))
        fc03_read = float(request.get("fc03_seconds", 0.0))
        wait_total = float(request.get("inter_request_wait_seconds", 0.0))
        success = accepted and raw is not None and len(raw) == 98 and confirmed == 49
        self.register_bulk_active = False
        self.register_bulk_queue = []
        self.register_bulk_completed = confirmed
        self.register_bulk_total = 49
        self._set_register_editors_enabled()

        if accepted and raw is not None and len(raw) == 98 and len(actual_values) == 49:
            for index, harmonic in enumerate(FILTER_HARMONICS):
                actual = actual_values[index]
                record = self._filter_record_for("Comp_Degree", harmonic)
                if record and math.isfinite(actual):
                    key = self._filter_record_key(record)
                    self.register_read_keys.add(key)
                    self.register_read_values[key] = actual
                    address = 0x2A00 + index * 2
                    for family in ("FC03", "FC04"):
                        self.register_scan_values[f"{family}:{address:04X}"] = int(raw[index * 2])
                        self.register_scan_values[f"{family}:{address + 1:04X}"] = int(raw[index * 2 + 1])
                    self.filter_rows[harmonic][1].setText(f"{actual:.2f}")
                    self.filter_rows[harmonic][1].setBackground(
                        QColor("#245b43") if abs(actual - expected[index]) <= max(0.001, abs(expected[index]) * 1e-6)
                        else QColor("#65512d")
                    )
                    if abs(actual - expected[index]) <= max(0.001, abs(expected[index]) * 1e-6):
                        self.filter_dirty_rates.discard(harmonic)
                    else:
                        self.filter_dirty_rates.add(harmonic)

        if accepted and raw is not None and len(raw) == 98 and len(actual_values) == 49:
            self.filter_comp_rate_updated_at = time.monotonic()
            self._filter_refresh_from_registers()

        changed_count = len(request.get("changed_harmonics", []))
        if success:
            self.filter_status_label.setText(
                f"Пакетная запись Comp.Rate завершена: 49 FC16-блоков (по 2 регистра) · "
                f"FC03 подтвердил 49/49 · изменено {changed_count} · всего {elapsed:.2f} с "
                f"(предчтение {pre_read:.3f} с, FC16 {fc16_total:.3f} с / {len(fc16_durations)} запросов, "
                f"ожидание {wait_total:.3f} с, FC03 {fc03_read:.3f} с)."
            )
            title = "Comp.Rate записан"
            body = (
                "Статус: УСПЕШНО\n"
                "FC16: 49 последовательных запросов, по 2 регистра каждый\n"
                "Диапазон: 0x2A00–0x2A61; контрольное чтение FC03: 98 регистров\n"
                "Записано гармоник: 49\n"
                "Подтверждено обратным чтением: 49\n"
                f"Расхождений: 0\nВремя: {elapsed:.2f} с"
            )
            QMessageBox.information(self, title, body)
        else:
            self.filter_status_label.setText(
                f"Пакетная запись Comp.Rate не подтверждена: FC16 принят={accepted}, "
                f"совпало {confirmed}/49, расхождений {len(discrepancies)}, время {elapsed:.2f} с. "
                "Автоматического перехода на отдельные записи не выполнялось."
            )
            details = "\n".join(discrepancies[:20])
            if len(discrepancies) > 20:
                details += f"\n… ещё {len(discrepancies) - 20}"
            body = (
                f"Статус: НЕ ПОДТВЕРЖДЕНО\n"
                f"FC16-блоков подтверждено: {request.get('chunks_completed', 0)}/{request.get('chunks_total', 49)} "
                f"(по 2 регистра на запрос)\n"
                f"Контрольное чтение FC03: 98 регистров\n"
                f"Подтверждено: {confirmed}/49\nРасхождений: {len(discrepancies)}\n"
                f"Время: {elapsed:.2f} с\n\n{details}\n\n"
                "Исходные значения сохранены в данных операции; автоматический повтор не выполнялся."
            )
            QMessageBox.warning(self, "Проверка Comp.Rate", body)
        self._log("INFO" if success else "ERROR",
                  f"Comp.Rate: verified={confirmed}/49, mismatches={len(discrepancies)}, total={elapsed:.3f}s, "
                  f"pre-read={pre_read:.3f}s, FC16_total={fc16_total:.3f}s, "
                  f"FC16_requests={len(fc16_durations)}, wait={wait_total:.3f}s, FC03={fc03_read:.3f}s")

    def _start_deferred_filter_batch(self, requests):
        self.register_bulk_active = True
        self.register_write_pending = True
        self.register_bulk_queue = []
        self.register_bulk_total = len(requests)
        self.register_bulk_completed = 0
        self._set_register_editors_enabled()
        self.filter_harmonic_table.setEnabled(False)
        self.worker.request_register_write({"deferred_batch": True, "requests": requests})

    def _deferred_filter_value(self, request, raw, pending):
        kind, harmonic, _ = request["filter_ref"]
        record = request["record"]
        key = self._filter_record_key(record)
        if kind == "mode_block":
            mode, pairs = harmonic
            base = request["address"] - MODE_OFFSETS[mode]
            col = 3 + FILTER_MODES.index(mode)
            self.filter_table_updating = True
            try:
                mask = decode_mode_mask(raw) if raw is not None else None
                if mask is not None:
                    self.filter_mode_masks[(mode, base)] = mask
                    for i, word in enumerate(raw):
                        self.register_scan_values[f"FC04:{request['address']+i:04X}"] = word
                else:
                    self.filter_mode_masks.pop((mode, base), None)
                for h, _ in pairs:
                    cell = self.filter_rows[h][col]
                    if mask is not None:
                        bit = mode_register(h, mode)[1]
                        cell.setCheckState(Qt.CheckState.Checked if mask & (1 << bit) else Qt.CheckState.Unchecked)
                    if not pending:
                        self.filter_dirty_modes.discard((h, mode))
                        if mode == "mode3" and mask is not None and not mask & (1 << mode_register(h, mode)[1]):
                            self.mode3_auto_passed.discard(h)
                            self._mode3_auto_mark(h, False)
                            self._mode3_auto_feedback(h, "Откл.", "Отключение подтверждено FC04")
                    cell.setBackground(QColor("#65512d" if pending else "#192638" if raw == request["words"] else "#5b3434"))
                    cell.setToolTip("Ожидается проверка FC04" if pending else "Проверено" if raw == request["words"] else "Проверка не совпала или недоступна")
            finally:
                self.filter_table_updating = False
            return
        cells = self.filter_rows[int(harmonic)]
        col = 1 if kind == "rate" else 2
        self.filter_table_updating = True
        try:
            if raw is None:
                self.register_read_keys.discard(key)
                self.register_read_values.pop(key, None)
                cells[col].setText("—")
            else:
                number = struct.unpack(">f", struct.pack(">HH", *raw))[0]
                if not math.isfinite(number):
                    self.register_read_keys.discard(key)
                    self.register_read_values.pop(key, None)
                    cells[col].setText("—")
                else:
                    self.register_read_values[key] = number
                    if not pending:
                        self.register_read_keys.add(key)
                    cells[col].setText(f"{number:.2f}" if col == 1 else f"{number:g}")
                    for i, word in enumerate(raw):
                        for family in ("FC03", "FC04"):
                            self.register_scan_values[f"{family}:{request['address']+i:04X}"] = word
            cells[col].setBackground(QColor("#65512d" if pending else "#192638" if raw == request["words"] else "#5b3434"))
            cells[col].setToolTip("FC16 принят; ожидается контрольное чтение" if pending else "Проверено" if raw == request["words"] else "Контрольное чтение не совпало или недоступно")
        finally:
            self.filter_table_updating = False

    def _on_deferred_filter_event(self, request, accepted, message):
        if request["deferred_event"] == "ack":
            self._deferred_filter_value(request, request["words"], True)
            self.filter_status_label.setText("FC16 принят; ожидается итоговое контрольное чтение")
            return
        results = request.get("results", [])
        confirmed = 0
        for r in results:
            raw = r.get("readback")
            self._deferred_filter_value(r, raw, False)
            if raw == r["words"]:
                confirmed += 1
            else:
                self._log("ERROR", f"Контроль {r['address']:#06x}: задано {r['words']}, получено {raw}; {r.get('error', '')}")
        checked = {r["address"] for r in results}
        for r in request.get("written", []):
            if r["address"] not in checked:
                self._deferred_filter_value(r, None, False)
        self.register_bulk_completed = confirmed
        self.filter_harmonic_table.setEnabled(True)
        self.register_bulk_active = False
        self.register_write_pending = False
        summary = f"Массовая запись: подтверждено {confirmed}/{self.register_bulk_total}; {request.get('failure', '')}"
        self.filter_status_label.setText(summary)
        self.profile_status.setText(summary)
        self._log("INFO" if confirmed == self.register_bulk_total else "ERROR", summary)
        self._set_register_editors_enabled()

    def _restore_parameter_write_view(self):
        view = getattr(self, "_parameter_write_view", None)
        if view is None:
            return
        self._parameter_write_view = None
        vertical, horizontal, item = view
        tree = self.register_tree
        def restore():
            tree.verticalScrollBar().setValue(vertical)
            tree.horizontalScrollBar().setValue(horizontal)
        restore()
        QTimer.singleShot(0, restore)

    def on_register_write_completed(self, request: dict, accepted: bool, message: str):
        if self.worker and self.worker.diagnostic is not None:
            self.worker.diagnostic.row("write_result", decoded={"request": request, "accepted": accepted, "message": message})
        if request.get("bulk_mode_selection"):
            self.register_scan_values.update(request.get("status_values", {}))
            self._on_deferred_filter_event(request, accepted, message)
            self._filter_refresh_from_registers()
            if getattr(self, "_parameter_write_view", None) is not None:
                self.register_edit_status.setText(message)
                self._restore_parameter_write_view()
            if not accepted:
                QMessageBox.warning(self, f"{request['bulk_mode_selection'].upper()} не включён", message)
            return
        if request.get("deferred_event"):
            self._on_deferred_filter_event(request, accepted, message)
            return
        self.register_write_pending = False
        filter_ref = request.get("filter_ref") or (None, None, None)
        if filter_ref[0] == "comp_rate_block":
            self._handle_comp_rate_block_completed(request, accepted, message)
            return
        record = request.get("record") or {}
        address = int(request.get("address", -1))
        key = (str(record.get("sheet", "")), str(record.get("address", "")))
        self.register_read_keys.discard(key)
        self.register_read_values.pop(key, None)
        self.register_edit_status.setText(message)
        timing_note = ""
        if request.get("fc16_seconds") is not None:
            timing_note = (
                f" · FC16 {float(request.get('fc16_seconds', 0)):.3f} с"
                f" · readback {float(request.get('readback_seconds', 0)):.3f} с"
            )
        self._log("INFO" if accepted else "ERROR", f"FC16 {address:#06x}: {message}{timing_note}")
        raw = request.get("readback") if accepted else None
        verified = False
        filter_ref = request.get("filter_ref") or (None, None, None)
        is_filter_mode_mask = filter_ref[0] == "mode_block"
        is_catalog_mode_mask = record.get("sheet") == "Harmonic_Modes"
        if raw and len(raw) >= 2 and ("Float32" in str(record.get("data_type", "")) or is_filter_mode_mask or is_catalog_mode_mask):
            try:
                expected_words = list(request.get("words", []))
                read_words = [int(raw[0]), int(raw[1])]
                if is_filter_mode_mask or is_catalog_mode_mask:
                    number = decode_mode_mask(read_words)
                    verified = (number == int(request.get("value", -1))
                                and read_words == expected_words)
                else:
                    number = struct.unpack(">f", struct.pack(">HH", read_words[0], read_words[1]))[0]
                    verified = math.isfinite(number) and read_words == expected_words
                if verified:
                    self.register_read_keys.add(key)
                    self.register_read_values[key] = number
                for item, candidate in self.register_value_items:
                    if candidate.get("sheet") == record.get("sheet") and candidate.get("address") == record.get("address"):
                        rendered = f"{number:.6g}" + (f" {record['unit']}" if record.get("unit") else "")
                        item.setText(5, rendered)
                        if not (is_filter_mode_mask or is_catalog_mode_mask):
                            self._refresh_register_editor_value(item, record, number)
            except (OverflowError, struct.error, ValueError):
                pass
        if is_filter_mode_mask and accepted and not verified:
            self.filter_status_label.setText(
                f"MODE 0x{address:04X}: FC16 отправлен, но подтверждение FC04 отсутствует или не совпало."
            )
        if self.register_bulk_active:
            if accepted and verified:
                self.register_bulk_completed += 1
                self._filter_record_verified_write(request, number if 'number' in locals() else None)
                if self.register_bulk_queue:
                    self._send_next_profile_write()
                else:
                    self.register_bulk_active = False
                    self.profile_status.setText(
                        f"Загрузка завершена: подтверждено {self.register_bulk_completed} из {self.register_bulk_total} параметров."
                    )
                    if hasattr(self, "filter_status_label"):
                        self.filter_status_label.setText(
                            f"Запись завершена: подтверждено {self.register_bulk_completed} параметров с обратным чтением."
                        )
                    self._set_register_editors_enabled()
            else:
                remaining = len(self.register_bulk_queue)
                self.register_bulk_queue.clear()
                self.register_bulk_active = False
                if (request.get("filter_ref") or (None,))[0] == "global_angle":
                    self.angle_write_in_progress = False
                    if hasattr(self, "angle_write_status"):
                        self.angle_write_status.setText("Запись не подтверждена: " + message)
                self.register_read_keys.clear()
                self.register_read_values.clear()
                self.profile_status.setText(
                    f"Загрузка остановлена после {self.register_bulk_completed} подтверждённых записей; "
                    f"не отправлено оставшихся: {remaining + 1}. Прочитайте параметры заново. {message}"
                )
                if hasattr(self, "filter_status_label"):
                    self.filter_status_label.setText(
                        f"Частичная запись: подтверждено {self.register_bulk_completed}; остановлено до оставшихся {remaining + 1}. {message}"
                    )
                self._set_register_editors_enabled()
        else:
            if request.get("auto_ct_mode") and accepted and verified:
                self._filter_apply_bulk_mode(0 if request["auto_ct_mode"] == "mode1" else 1)
                if self.register_bulk_active:
                    self.register_edit_status.setText("Схема ТТ подтверждена; настройка MODE всех гармоник…")
                    return
            self._set_register_editors_enabled()
            self._restore_parameter_write_view()

    def _refresh_register_editor_value(self, item: QTreeWidgetItem, record: dict, value: float):
        editor = self.register_tree.itemWidget(item, 7)
        if editor is None or getattr(editor, "_register_kind", None) is None:
            return
        if isinstance(editor, QComboBox):
            match_index = next((index for index in range(1, editor.count())
                                if abs(float(editor.itemData(index)) - value) < 1e-5), 0)
            editor.setCurrentIndex(match_index)
        elif isinstance(editor, QLineEdit) and not getattr(editor, "_register_dirty", False):
            editor.setText(f"{value:.{getattr(editor, '_register_decimals', 2)}f}")

    def _events(self) -> QWidget:
        w, layout = self._page("Журнал событий", "История локальных событий связи и чтения")
        box, col = panel("События")
        self.event_table = CopyableTableWidget(0, 3); self.event_table.setHorizontalHeaderLabels(["Время", "Уровень", "Описание"])
        header = self.event_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.event_table.setWordWrap(True)
        self.event_table.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.event_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        col.addWidget(self.event_table); layout.addWidget(box, 1); return w

    def _filter_settings(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(24, 8, 24, 18)
        layout.setSpacing(10)

        overview = QFrame(); overview.setObjectName("panel")
        overview_row = QHBoxLayout(overview)
        overview_row.setContentsMargins(12, 9, 12, 9)
        overview_row.setSpacing(14)
        self.filter_state_label = label("Фильтр: нет актуальных данных")
        self.filter_ct_label = label("CT Location: —")
        self.filter_comp_mode_label = label("Compensation Mode: —")
        self.filter_output_current_label = label("Ток фильтра: L1: — А   L2: — А   L3: — А")
        self.filter_state_label.setWordWrap(True)
        self.filter_thdi_table = QTableWidget(3, 4)
        self.filter_thdi_table.setHorizontalHeaderLabels(["Параметр", "L1, %", "L2, %", "L3, %"])
        phase_colors = tuple(QColor(c) for c in ("#f2cf36", "#35c96b", "#ef4545"))
        # Override the global header text color so Qt uses each item's foreground.
        self.filter_thdi_table.horizontalHeader().setStyleSheet(
            "QHeaderView::section { background:#152235; padding:2px 4px; border:0; }"
        )
        self.filter_thdi_table.horizontalHeader().setFixedHeight(25)
        for column, color in enumerate(phase_colors, 1):
            header = self.filter_thdi_table.horizontalHeaderItem(column)
            header.setForeground(color)
            header.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.filter_thdi_table.setVerticalHeaderLabels(["", "", ""])
        self.filter_thdi_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        for column in range(1, 4):
            self.filter_thdi_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        self.filter_thdi_table.verticalHeader().setVisible(False)
        for row, title in enumerate(("Grid THDI", "Load THDI", "Load − Grid")):
            item = QTableWidgetItem(title); item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.filter_thdi_table.setItem(row, 0, item)
            for col in range(1, 4):
                cell = QTableWidgetItem("—"); cell.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                cell.setForeground(phase_colors[col - 1])
                self.filter_thdi_table.setItem(row, col, cell)
        self.filter_thdi_table.verticalHeader().setMinimumSectionSize(20)
        self.filter_thdi_table.verticalHeader().setDefaultSectionSize(20)
        self.filter_thdi_table.setMinimumWidth(360)
        self.filter_thdi_table.setMaximumWidth(520)
        self.filter_thdi_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.filter_thdi_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.filter_thdi_table.setFixedHeight(self.filter_thdi_table.horizontalHeader().height()
                                              + 3 * self.filter_thdi_table.verticalHeader().defaultSectionSize()
                                              + 2 * self.filter_thdi_table.frameWidth() + 2)
        overview_row.addWidget(self.filter_thdi_table, 0)
        state_column = QVBoxLayout(); state_column.setSpacing(5)
        for status_label in (self.filter_state_label, self.filter_ct_label, self.filter_comp_mode_label, self.filter_output_current_label):
            status_label.setMinimumWidth(0)
            state_column.addWidget(status_label)
        state_column.addStretch(1)
        overview_row.addLayout(state_column, 2)
        layout.addWidget(overview)

        controls_box, controls_col = panel("Настройка гармоник H2–H50")
        controls = QHBoxLayout()
        self.filter_parity = QComboBox(); self.filter_parity.addItems(["Чётные", "Нечётные"])
        saved_parity = str(self.settings.value("filter_settings/parity", "Нечётные"))
        self.filter_parity.setCurrentText(saved_parity if saved_parity in ("Чётные", "Нечётные") else "Нечётные")
        self.filter_parity.currentTextChanged.connect(self._filter_apply_parity)
        controls.addWidget(self.filter_parity)
        self.filter_bulk_mode = QComboBox()
        self.filter_bulk_mode.addItems(["MODE1", "MODE2"])
        self.filter_bulk_mode.setToolTip(
            "Массовое включение выбранного MODE. MODE1: только CT=Load; "
            "MODE2: только CT=Supply."
        )
        self.filter_bulk_mode.activated.connect(self._filter_apply_bulk_mode)
        controls.addWidget(self.filter_bulk_mode)
        self.filter_bulk_rate = BulkRateSpinBox(); self.filter_bulk_rate.setRange(0, 110); self.filter_bulk_rate.setDecimals(2); self.filter_bulk_rate.setValue(20)
        controls.addWidget(label("Comp. Rate, %:")); controls.addWidget(self.filter_bulk_rate)
        self.filter_bulk_rate.setToolTip("Введите CompRate и нажмите Enter для подтверждения массовой записи.")
        self.filter_bulk_rate.confirmed.connect(self._filter_set_bulk_rate)
        self.filter_load_step = BulkRateSpinBox(); self.filter_load_step.setRange(2, 800); self.filter_load_step.setDecimals(1); self.filter_load_step.setValue(10)
        controls.addWidget(label("Прибавка от MAX Grid/Load, %:")); controls.addWidget(self.filter_load_step)
        self.filter_load_step.setToolTip("Введите процент увеличения от MAX Grid/Load и нажмите Enter для расчёта и подтверждения записи.")
        self.filter_load_step.confirmed.connect(self._filter_prepare_load_rates)
        self.filter_reset_angles_button = QPushButton("Сбросить углы…")
        self.filter_reset_angles_button.clicked.connect(self._filter_reset_angles)
        controls.addWidget(self.filter_reset_angles_button)
        self.filter_reset_mode3_button = QPushButton("Сбросить MODE3…")
        self.filter_reset_mode3_button.clicked.connect(self._filter_reset_mode3)
        controls.addWidget(self.filter_reset_mode3_button)
        self.filter_global_angles_button = QPushButton("Общие смещения углов…")
        self.filter_global_angles_button.clicked.connect(self._open_global_angle_settings)
        controls.addWidget(self.filter_global_angles_button)
        self.mode3_auto_accepted = False
        self.mode3_auto_busy = None
        self.mode3_auto_passed = set()
        controls.addStretch(1)
        controls_col.addLayout(controls)
        csv_row = QHBoxLayout()
        self.filter_csv_button = QPushButton("Экспорт настроек CSV")
        self.filter_csv_button.clicked.connect(self.export_filter_csv)
        csv_row.addWidget(self.filter_csv_button)
        self.comp_settings_button = QPushButton("Настройка компенсации")
        self.comp_settings_button.clicked.connect(self._open_comp_current_settings)
        self._engineering_only(self.comp_settings_button)
        self.angle_settings_button = QPushButton("Настройка углов")
        self.angle_settings_button.clicked.connect(self._open_angle_points_settings)
        self._engineering_only(self.angle_settings_button)
        self.filter_bulk_angle = BulkRateSpinBox()
        self.filter_bulk_angle.setRange(-180, 180)
        self.filter_bulk_angle.setDecimals(1)
        self.filter_bulk_angle.setSingleStep(0.1)
        self.filter_bulk_angle.setSuffix("°")
        self.filter_bulk_angle.setKeyboardTracking(False)
        self.filter_bulk_angle.setToolTip("Enter: записать Phase Angle всем гармоникам выбранного списка с проверкой FC04.")
        self.filter_bulk_angle.confirmed.connect(self._filter_set_bulk_angle)
        csv_row.addWidget(label("Phase Angle, °:"))
        csv_row.addWidget(self.filter_bulk_angle)
        self.filter_target_grid = BulkRateSpinBox()
        self.filter_target_grid.setRange(0.0, 255.0)
        self.filter_target_grid.setDecimals(1)
        self.filter_target_grid.setSingleStep(0.1)
        self.filter_target_grid.setKeyboardTracking(False)
        self.filter_target_grid.setValue(self.settings.value("compensation/target_grid_mean", 1.0, type=float))
        self.filter_target_grid.confirmed.connect(self._save_filter_target_grid)
        self.filter_target_grid.editingFinished.connect(self._save_filter_target_grid)
        csv_row.addWidget(label("Задание Grid mean"))
        csv_row.addWidget(self.filter_target_grid)
        csv_row.addWidget(self.angle_settings_button)
        csv_row.addWidget(self.comp_settings_button)
        csv_row.addStretch(1)
        controls_col.addLayout(csv_row)
        self.filter_status_label = label("Comp.Rate, Phase Angle и MODE1/2/3 записываются автоматически после изменения.")
        self._engineering_only(self.filter_status_label)
        self.filter_status_label.setWordWrap(True); controls_col.addWidget(self.filter_status_label)

        headers = ["H", "Comp. Rate, %", "Phase Angle, °", "MODE1", "MODE2", "MODE3",
                   "Grid mean", "Load mean", "Grid L1", "Grid L2", "Grid L3", "Load L1", "Load L2", "Load L3",
                   "Comp.Rate status", "MODE status", "MODE3 Auto", "Comp. Auto"]
        self.filter_harmonic_table = QTableWidget(len(FILTER_HARMONICS), len(headers))
        self.filter_harmonic_table.setHorizontalHeaderLabels(headers)
        phase_colors = tuple(QColor(c) for c in ("#f2cf36", "#35c96b", "#ef4545"))
        for col in range(8, 14):
            self.filter_harmonic_table.horizontalHeaderItem(col).setForeground(phase_colors[(col - 8) % 3])
        self.filter_harmonic_table.setItemDelegateForColumn(1, CompRateAutoDelegate(self, self.filter_harmonic_table))
        self.filter_harmonic_table.setItemDelegateForColumn(2, HarmonicAngleDelegate(self, self.filter_harmonic_table))
        for col in (3, 4, 5, 17):
            self.filter_harmonic_table.setItemDelegateForColumn(col, CenteredModeCheckDelegate(self.filter_harmonic_table))
        # Hide the two rightmost diagnostic/status columns from the operator UI.
        # Keep their backing cells and indices intact for existing internal logic.
        self.filter_harmonic_table.setColumnHidden(14, True)  # Comp.Rate status
        self.filter_harmonic_table.setColumnHidden(15, True)  # MODE status
        self.filter_harmonic_table.setColumnHidden(16, False)
        self.filter_harmonic_table.horizontalHeader().moveSection(16, 6)
        self.filter_harmonic_table.setColumnHidden(17, True)  # Internal selection storage only.
        self.filter_harmonic_table.setAlternatingRowColors(True)
        self.filter_harmonic_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectItems)
        self.filter_harmonic_table.setEditTriggers(QTableWidget.EditTrigger.DoubleClicked | QTableWidget.EditTrigger.EditKeyPressed)
        self.filter_harmonic_table.verticalHeader().setVisible(False)
        self.filter_harmonic_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for col, width in enumerate((40, 112, 112, 72, 72, 72, 88, 88, 72, 72, 72, 72, 72, 72, 100, 100, 100)):
            self.filter_harmonic_table.setColumnWidth(col, width)
        self.filter_harmonic_table.horizontalHeader().setStretchLastSection(False)
        self.filter_harmonic_table.setMinimumHeight(300)
        self.filter_rows: dict[int, list[QTableWidgetItem]] = {}
        self._comp_row_colors = {}
        self._comp_queue = []
        self._angle_queue = []
        self._angle_selected = set()
        self._angle_colors = {}
        self.filter_table_updating = True
        try:
            for row, harmonic in enumerate(FILTER_HARMONICS):
                cells = []
                for col, value in enumerate((str(harmonic), "—", "—", "—", "—", "—",
                                             "—", "—", "—", "—", "—", "—", "—", "—", "—", "—")):
                    item = QTableWidgetItem(value); item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    if 8 <= col <= 13:
                        item.setForeground(phase_colors[(col - 8) % 3])
                    if col in (3, 4, 5): item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
                    elif col in (1, 2): item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable)
                    else: item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                    if col in (3, 4, 5):
                        item.setCheckState(Qt.CheckState.Unchecked)
                    self.filter_harmonic_table.setItem(row, col, item); cells.append(item)
                mirror = QTableWidgetItem("—")
                mirror.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                mirror.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
                mirror.setCheckState(Qt.CheckState.Unchecked)
                self.filter_harmonic_table.setItem(row, 16, mirror)
                auto = QTableWidgetItem()
                auto.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
                auto.setCheckState(Qt.CheckState.Unchecked)
                auto.setToolTip("Harmonic selection / Выбор гармоники")
                self.filter_harmonic_table.setItem(row, 17, auto)
                self.filter_rows[harmonic] = cells + [mirror, auto]
        finally:
            self.filter_table_updating = False
        self.filter_harmonic_table.itemChanged.connect(self._filter_sync_mode3_copy)
        self.filter_harmonic_table.itemChanged.connect(self._filter_cell_changed)
        controls_col.addWidget(self.filter_harmonic_table, 1)
        controls_col.addWidget(self._engineering_only(label("Спектры читаются как Uint8, High Byte First. MODE1/2/3 — целочисленные маски Float32 Big-Endian (2 регистра); чтение FC04, запись FC16 и проверка FC04.")))
        layout.addWidget(controls_box, 1)

        self._filter_apply_parity()
        self._filter_update_mode_access(None)
        return w

    @staticmethod
    def _filter_harmonic_from_record(record: dict) -> int | None:
        match = re.search(r"\b(\d+)(?:st|nd|rd|th)\s+Harmonic", str(record.get("name", "")), re.IGNORECASE)
        if not match:
            return None
        harmonic = int(match.group(1))
        return harmonic if harmonic in FILTER_HARMONICS else None

    def _filter_record_for(self, sheet: str, harmonic: int) -> dict | None:
        return next((record for record in self.register_records
                     if record.get("sheet") == sheet
                     and self._filter_harmonic_from_record(record) == int(harmonic)), None)

    @staticmethod
    def _filter_record_key(record: dict) -> tuple[str, str]:
        return str(record.get("sheet", "")), str(record.get("address", ""))

    def _filter_update_mode_access(self, ct_value):
        previous = self.filter_table_updating
        self.filter_table_updating = True
        try:
            for index, mode in enumerate(("mode1", "mode2")):
                allowed = ct_mode_allowed(mode, ct_value)
                self.filter_bulk_mode.model().item(index).setEnabled(True)  # Allow attempts so the operator sees the rejection reason.
                for h, cells in self.filter_rows.items():
                    item = cells[3 + index]
                    flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable if allowed else Qt.ItemFlag.NoItemFlags
                    if item.flags() != flags:
                        item.setFlags(flags)
                    if not allowed:
                        self.filter_dirty_modes.discard((h, mode))
            # Programmatic selection does not emit activated (no writes).
            index = 0 if ct_mode_allowed("mode1", ct_value) else 1 if ct_mode_allowed("mode2", ct_value) else -1
            self.filter_bulk_mode.setCurrentIndex(index)
        finally:
            self.filter_table_updating = previous

    def _open_process_optimization(self):
        dialog = QDialog(self); dialog.setWindowTitle("Оптимизация процессов")
        layout = QVBoxLayout(dialog)
        angles = QPushButton("Оптимизация углов")
        angles.setEnabled(False); angles.setToolTip("Алгоритм будет добавлен позже")
        comp = QPushButton("Оптимизация компенсации")
        comp.clicked.connect(lambda: self._open_comp_experiment(dialog))
        layout.addWidget(angles); layout.addWidget(comp)
        dialog.exec()

    def _open_comp_experiment(self, parent):
        from services.comp_adaptive import DEFAULTS
        dialog=QDialog(parent); dialog.setWindowTitle('Оптимизация компенсации')
        layout=QVBoxLayout(dialog); form=QFormLayout(); layout.addLayout(form)
        names=dict(target='Задание Grid mean',start='Начальный Comp. Rate, %',low='Минимум, %',high='Максимум, %',coarse='Макс. шаг, п.п.',settle='Стабилизация, с',samples='Контрольные измерения',confirm='Подтверждение, с',capacity='Предел загрузки, %',load='Изменение нагрузки, %',thdi='Рост THDI, п.п.',thdu='Рост THDU, п.п.',phase='Рост спектра фазы, ед.',max_attempts='Макс. проб')
        fields={}
        for k,name in names.items():
            f=QDoubleSpinBox(); f.setDecimals(2 if k in ('target','load','thdi','thdu','phase','spectrum_tolerance') else 0)
            lo=10 if k=='settle' else 5 if k in ('samples','confirm') else 1 if k in ('capacity','coarse','max_attempts') else 0
            hi=110 if k in ('start','low','high','coarse') else 100 if k=='capacity' else 120
            f.setRange(lo,hi); f.setValue(float(self.settings.value('comp_adaptive/'+k,DEFAULTS[k]))); fields[k]=f; form.addRow(name,f)
        layout.addWidget(QLabel('Запуск — галочкой Comp. Rate. CSV: ~/AHF_comp_logs'))
        save=QPushButton('Сохранить'); layout.addWidget(save)
        def apply():
            v={k:f.value() for k,f in fields.items()}
            if not v['low']<=v['start']<=v['high']:
                QMessageBox.warning(dialog,'Настройки','Начальное значение вне диапазона'); return
            for k,x in v.items(): self.settings.setValue('comp_adaptive/'+k,x)
            self.settings.sync(); dialog.accept()
        save.clicked.connect(apply); dialog.exec()

    def _mode3_auto_config(self):
        result = {}
        for k, default in AUTO_DEFAULTS.items():
            try: v = float(self.settings.value("mode3_auto/"+k, default))
            except (ValueError, TypeError): v = default
            result[k] = v if math.isfinite(v) and v > 0 else default
        return result

    def _mode3_auto_settings(self):
        if not self._poll_intervals_unlocked: return
        dialog = QDialog(self); dialog.setWindowTitle("Настройка MODE3 Auto")
        form = QFormLayout(dialog); fields = {}
        names = ("Сбор исходных данных, с", "Анализ, с", "Интервал чтения, с", "Последовательных измерений", "Рост GRID, %", "Рост GRID, п.п.", "Рост THDI, %", "Рост THDI, п.п.", "Изменение LOAD, %", "Изменение LOAD, А", "Быстрое отключение: рост GRID / THDI (ед. / п.п.)")
        for (k,v), name in zip(self._mode3_auto_config().items(), names):
            field = QDoubleSpinBox(); field.setDecimals(0 if k == "consecutive" else 2); field.setRange(1 if k == "consecutive" else .05, 1000); field.setValue(v); fields[k]=field; form.addRow(name,field)
        reset=QPushButton("По умолчанию"); reset.clicked.connect(lambda: [fields[k].setValue(v) for k,v in AUTO_DEFAULTS.items()]); form.addRow(reset)
        save=QPushButton("Сохранить"); form.addRow(save)
        def commit():
            cfg={k:f.value() for k,f in fields.items()}
            if min(cfg['baseline'],cfg['duration']) < cfg['interval']*cfg['consecutive']:
                QMessageBox.warning(dialog,"Настройки","Увеличьте время анализа или уменьшите интервал / число измерений."); return
            for k,v in cfg.items(): self.settings.setValue("mode3_auto/"+k,v)
            self.settings.sync(); dialog.accept()
        save.clicked.connect(commit); dialog.exec()

    def _filter_sync_mode3_copy(self, item):
        if self.filter_table_updating or item is None or item.column()!=5: return
        h=int(self.filter_harmonic_table.item(item.row(),0).text())
        if item.checkState()==Qt.CheckState.Unchecked and h in self.mode3_auto_passed:
            self.mode3_auto_passed.discard(h)
            self._mode3_auto_mark(h,False)

    def _mode3_auto_mark(self,h,on):
        table=self.filter_harmonic_table
        previous=table.blockSignals(True)
        try: table.item(FILTER_HARMONICS.index(h),16).setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        finally: table.blockSignals(previous)

    def _mode3_auto_feedback(self,h,text,message):
        table=self.filter_harmonic_table
        previous=table.blockSignals(True)
        try:
            item=table.item(FILTER_HARMONICS.index(h),16)
            item.setText(text); item.setToolTip(message)
        finally: table.blockSignals(previous)

    def _mode3_auto_start(self,h,on):
        if self.mode3_auto_busy is not None or self.register_bulk_active or self.register_write_pending or not self._register_connection_ready():
            self._mode3_auto_mark(h,h in self.mode3_auto_passed)
            QMessageBox.warning(self,f"MODE3 Auto H{h}","Проверка не запущена: нет связи или выполняется другая операция. Повторите после её завершения.")
            return
        if on and not self.mode3_auto_accepted:
            if QMessageBox.question(self,"MODE3 Auto","Поведение сети непредсказуемо. MODE3 может временно ухудшить показатели сети. Автоматическая проверка не гарантирует безопасность. Продолжить?",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                self._mode3_auto_mark(h,False); return
            self.mode3_auto_accepted=True
        self.mode3_auto_busy=h
        self._mode3_auto_feedback(h, "Проверка…", f"H{h}: выполняется проверка")
        self.filter_harmonic_table.setEnabled(False)
        self.worker.request_register_write(dict(mode3_auto=True,harmonic=h,enable=on,config=self._mode3_auto_config()))

    def _mode3_auto_done(self,h,on,mask,message,warning):
        self.mode3_auto_busy=None; self.filter_harmonic_table.setEnabled(True)
        if on: self.mode3_auto_passed.add(h)
        else: self.mode3_auto_passed.discard(h)
        self._mode3_auto_mark(h,on)
        if mask is not None:
            address,bit=mode_register(h,"mode3")
            words=encode_mode_mask(mask)
            self.on_register_scan_completed({f"FC04:{address+i:04X}":w for i,w in enumerate(words)},"Данные вкладки «Настройка фильтра» MODE3 Auto: "+message)
        self._mode3_auto_feedback(h, "Вкл." if on else "Ошибка" if mask is None else "Откл." if not mask & (1 << mode_register(h,"mode3")[1]) else "Ручной", message)
        self._log("WARNING" if warning else "INFO",f"MODE3 Auto H{h}: {message}")
        if warning: QMessageBox.warning(self,f"MODE3 Auto H{h}",message)

    def _filter_cell_changed(self, item: QTableWidgetItem):
        if self.filter_table_updating or item is None:
            return
        try:
            harmonic = int(self.filter_harmonic_table.item(item.row(), 0).text())
        except (AttributeError, TypeError, ValueError):
            return
        column = item.column()
        if column == 17:
            self._comp_points_toggle(harmonic, item)
            return
        if column == 16:
            self._mode3_auto_start(harmonic,item.checkState()==Qt.CheckState.Checked); return
        if column in (1, 2):
            try:
                value = float(item.text().strip().replace(",", "."))
            except ValueError:
                self._filter_edit_color(item, QColor("#5b3434"))
                self.filter_status_label.setText(f"H{harmonic}: введите числовое значение.")
                return
            low, high = (0.0, 110.0) if column == 1 else (-180.0, 180.0)
            if not math.isfinite(value) or not low <= value <= high:
                self._filter_edit_color(item, QColor("#5b3434"))
                self.filter_status_label.setText(f"H{harmonic}: допустимо {low:g}…{high:g}.")
                return
            self._filter_edit_color(item, QColor("#65512d"))
            if column == 1:
                self.filter_dirty_rates.add(harmonic)
            else:
                self.filter_dirty_angles.add(harmonic)
            self.filter_status_label.setText(f"H{harmonic}: значение изменено; автоматическая запись после завершения ввода…")
            self.filter_auto_write_timer.start(0)
            return
        if column in (3, 4, 5):
            mode = FILTER_MODES[column - 3]
            if not ct_mode_allowed(mode, self._filter_get_float(0x2022)):
                return
            self.filter_dirty_modes.add((harmonic, mode))
            self._filter_edit_color(item, QColor("#65512d"))
            self.filter_status_label.setText(f"H{harmonic} {mode.upper()}: автоматическая запись…")
            # MODE1, MODE2 and MODE3 all commit automatically after the checkbox change.
            self.filter_auto_write_timer.start(150 if mode == "mode3" else 250)
            

    def _filter_edit_color(self, item, color):
        previous = self.filter_harmonic_table.blockSignals(True)
        try:
            item.setBackground(color)
        finally:
            self.filter_harmonic_table.blockSignals(previous)

    def _comp_color_row(self, h, color):
        self._comp_row_colors[h] = color
        previous = self.filter_harmonic_table.blockSignals(True)
        try:
            for cell in self.filter_rows[h]:
                if cell.column() not in (14, 15, 17) and not (cell.column() == 2 and h in self._angle_colors):
                    cell.setBackground(QColor(color))
        finally:
            self.filter_harmonic_table.blockSignals(previous)
        self.filter_harmonic_table.viewport().update()

    def _open_angle_points_settings(self):
        if not self._poll_intervals_unlocked: return
        dialog = QDialog(self); dialog.setWindowTitle("Настройка углов")
        layout = QFormLayout(dialog); fields = {}
        for key, title, default, low, high in (("low","Начальный угол / Start angle",-2.,-180,180),("high","Конечный угол / End angle",2.,-180,180),("points","Точки / Points",4,4,101),("settle","Стабилизация / Settling (s)",5,1,600),("step","Шаг точной настройки / Fine step",.2,.1,10.)):
            e = QDoubleSpinBox(dialog) if key in ("low","high","step") else QSpinBox(dialog)
            if key in ("low","high","step"): e.setDecimals(1); e.setSingleStep(.1)
            e.setRange(low,high); e.setValue(self.settings.value("angle_points/"+key,default,type=type(default))); fields[key]=e; layout.addRow(title,e)
        save=QPushButton("Сохранить / Save"); layout.addRow(save)
        def commit():
            if round((fields['high'].value()-fields['low'].value())*10)+1 < fields['points'].value():
                QMessageBox.warning(dialog,"Angle settings","Invalid range / Некорректный диапазон"); return
            for key,e in fields.items(): self.settings.setValue("angle_points/"+key,e.value())
            dialog.accept()
        save.clicked.connect(commit); dialog.exec()

    def _angle_color(self,h,color):
        self._angle_colors[h]=color
        self._filter_edit_color(self.filter_rows[h][2],QColor(color))
        self.filter_harmonic_table.viewport().update()

    def _angle_points_toggle(self,h):
        active=getattr(self,'_comp_points_active',None)
        if h in self._angle_selected:
            self._angle_selected.discard(h)
            if h in self._angle_queue: self._angle_queue.remove(h); self._angle_color(h,"#192638")
            elif active and len(active)>2 and active[0]==h: active[1].set()
            return
        if not self._register_connection_ready() or self._power_pending or (not active and (self.register_bulk_active or self.register_write_pending or self.mode3_auto_busy is not None or self.filter_dirty_rates or self.filter_dirty_angles or self.filter_dirty_modes)): return
        self._angle_selected.add(h); self._angle_queue.append(h); self._angle_color(h,"#304b70")
        self._comp_start_next()

    def _comp_points_toggle(self, h, item):
        active = getattr(self, '_comp_points_active', None)
        if active is not None and len(active)==2 and active[0] == h and item.checkState() == Qt.CheckState.Unchecked:
            active[1].set()
            return
        if item.checkState() != Qt.CheckState.Checked:
            if h in self._comp_queue:
                self._comp_queue.remove(h)
                self._comp_color_row(h, "#192638")
                self._comp_queue_status()
            return
        if not self._register_connection_ready() or self._power_pending:
            previous = self.filter_harmonic_table.blockSignals(True)
            try:
                item.setCheckState(Qt.CheckState.Unchecked)
            finally:
                self.filter_harmonic_table.blockSignals(previous)
            self.filter_status_label.setText('Подбор недоступен: завершите текущую операцию или проверьте связь.')
            return
        if h not in self._comp_queue and (active is None or len(active)>2 or active[0] != h):
            self._comp_queue.append(h)
            self._comp_color_row(h, "#304b70")
        self._comp_queue_status()
        if active is None:
            self._comp_start_next()

    def _comp_queue_status(self):
        previous = self.filter_harmonic_table.blockSignals(True)
        try:
            for i, h in enumerate(self._comp_queue, 1):
                self.filter_rows[h][1].setToolTip(QApplication.instance().interface_language.translate(f"Очередь: {i}"))
        finally:
            self.filter_harmonic_table.blockSignals(previous)

    def _comp_clear_queue(self):
        pending, self._comp_queue = self._comp_queue, []
        for h in self._angle_queue:
            self._angle_selected.discard(h); self._angle_color(h,"#192638")
        self._angle_queue.clear()
        previous = self.filter_harmonic_table.blockSignals(True)
        try:
            for h in pending:
                self.filter_rows[h][17].setCheckState(Qt.CheckState.Unchecked)
                self.filter_rows[h][1].setToolTip(QApplication.instance().interface_language.translate("Очередь отменена"))
                self._comp_color_row(h, "#192638")
        finally:
            self.filter_harmonic_table.blockSignals(previous)

    def _tune_retry(self):
        self._tune_retry_pending = False
        self._comp_start_next()

    def _comp_start_next(self):
        if getattr(self, '_comp_points_active', None) is not None or not (self._comp_queue or self._angle_queue):
            return
        if not self._register_connection_ready() or self._power_pending:
            self._comp_clear_queue()
            return
        if self.register_bulk_active or self.register_write_pending or self.mode3_auto_busy is not None or self.filter_dirty_rates or self.filter_dirty_angles or self.filter_dirty_modes:
            self.filter_status_label.setText('Автонастройка ожидает завершения записи / Auto tuning waiting for write completion')
            if not getattr(self, '_tune_retry_pending', False):
                self._tune_retry_pending = True
                QTimer.singleShot(500, self._tune_retry)
            return
        if not self._comp_queue:
            h=self._angle_queue.pop(0); cancel=Event()
            cfg=dict(harmonics=[h], **{k:self.settings.value('angle_points/'+k,d,type=type(d)) for k,d in (('low',-2.),('high',2.),('points',4),('settle',5),('step',.2))})
            self._comp_points_active=(h,cancel,'angle'); self._angle_color(h,"#65512d")
            self.register_bulk_active=True; self._set_register_editors_enabled()
            self.filter_harmonic_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            self.worker.request_register_write(dict(comp_live=True,angle_points=True,config=cfg,cancel=cancel)); return
        h = self._comp_queue.pop(0)
        self._comp_queue_status()
        cfg = dict(harmonics=[h], low=self.settings.value('compensation/initial_rate',50,type=int), high=self.settings.value('compensation/final_rate',110,type=int), points=self.settings.value('compensation/measurement_points',4,type=int), target=self.settings.value('compensation/target_grid_mean',1.0,type=float), settle=self.settings.value('compensation/signal_filter_time',5,type=int))
        cancel = Event()
        self._comp_points_active = (h,cancel)
        self._comp_color_row(h, "#65512d")
        self.register_bulk_active = True
        self._set_register_editors_enabled()
        self.filter_harmonic_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.worker.request_register_write(dict(comp_live=True,config=cfg,cancel=cancel))
        self.filter_status_label.setText(f'H{h}: начало измерений; в очереди {len(self._comp_queue)}')

    def _comp_points_progress(self, message):
        if message.startswith('ANGLEBACK '):
            _, harmonic, value=message.split(); h=int(harmonic[1:]); actual=float(value)
            record=self._filter_record_for('Phase_Offsets',h)
            if record:
                key=self._filter_record_key(record); self.register_read_values[key]=actual; self.register_read_keys.add(key)
            self._filter_record_verified_write(dict(filter_ref=('angle',h,None)),actual); self._angle_color(h,"#65512d")
        if message.startswith('READBACK '):
            _, harmonic, value = message.split()
            h = int(harmonic[1:]); actual = float(value)
            record = self._filter_record_for('Comp_Degree',h)
            if record:
                key = self._filter_record_key(record)
                self.register_read_values[key] = actual
                self.register_read_keys.add(key)
            self._filter_record_verified_write(dict(filter_ref=('rate',h,None)),actual)
            self._comp_color_row(h, "#65512d")
        self.filter_status_label.setText(message)
        self._log("Phase Angle" if len(getattr(self, "_comp_points_active", ()) or ()) > 2 else "Comp. Rate", message)

    def _comp_points_finished(self, message):
        active = getattr(self,'_comp_points_active',None)
        if active is None: return
        self._comp_points_active = None
        self.register_bulk_active = False
        if len(active)>2:
            h=active[0]; self._angle_selected.discard(h)
            self._filter_edit_color(self.filter_rows[h][2],QColor("#192638"))
            previous=self.filter_harmonic_table.blockSignals(True)
            try: self.filter_rows[h][2].setToolTip(message)
            finally: self.filter_harmonic_table.blockSignals(previous)
            self._angle_color(h,"#24543b" if message.startswith('ANGLE_OK') else "#80502c" if message.startswith('ANGLE_NO') else "#5b3434")
            self.filter_harmonic_table.setEditTriggers(QTableWidget.EditTrigger.DoubleClicked | QTableWidget.EditTrigger.EditKeyPressed)
            self._set_register_editors_enabled(); self.filter_status_label.setText(message); self._log('Phase Angle',message)
            if message.startswith(('ANGLE_OK','ANGLE_NO')): self._comp_start_next()
            else: self._comp_clear_queue()
            return
        self.filter_table_updating = True
        try:
            cells = self.filter_rows[active[0]]
            cells[17].setCheckState(Qt.CheckState.Unchecked)
            cells[1].setToolTip(QApplication.instance().interface_language.translate(message))
        finally: self.filter_table_updating = False
        result = re.fullmatch(r'H(\d+): \d+% \| GRID ([\d.]+) \| задание ([\d.]+) \| ошибка [+-][\d.]+ \| точки .*', message)
        color = "#5b3434"
        if result and int(result[1]) == active[0]:
            color = "#24543b" if float(result[2]) <= float(result[3]) else "#80502c"
        self._comp_color_row(active[0], color)
        self.filter_harmonic_table.setEditTriggers(QTableWidget.EditTrigger.DoubleClicked | QTableWidget.EditTrigger.EditKeyPressed)
        self._set_register_editors_enabled()
        self.filter_status_label.setText(message)
        self._log('Comp. Rate',message)
        if result and int(result[1]) == active[0]:
            self._comp_start_next()
        else:
            self._comp_clear_queue()

    def _filter_auto_commit_edits(self):
        if not (self.filter_dirty_rates or self.filter_dirty_angles or self.filter_dirty_modes):
            return
        if not self._register_connection_ready():
            self.filter_status_label.setText("Автозапись не выполнена: нет подключения к фильтру.")
            return
        if self.register_bulk_active or self.register_write_pending:
            self.filter_auto_write_timer.start(500)
            return
        self.filter_auto_write_pending = True
        self._filter_apply_changes()

    def _filter_apply_bulk_mode(self, index: int):
        """Apply MODE1 or MODE2 to all harmonics."""
        if not self._register_connection_ready():
            self._filter_update_mode_access(self._filter_get_float(0x2022))
            QMessageBox.warning(self, "MODE не включён", "Нет подключения к фильтру. Запись не выполнена.")
            return
        if self.register_bulk_active or self.register_write_pending:
            self._filter_update_mode_access(self._filter_get_float(0x2022))
            QMessageBox.warning(self, "MODE не включён", "Сначала завершите текущую запись.")
            return
        if int(index) not in (0, 1):
            return
        mode = ("mode1", "mode2")[int(index)]
        self.register_bulk_active = True
        self.register_write_pending = True
        self.register_bulk_total = 6
        self.register_bulk_completed = 0
        self.filter_harmonic_table.setEnabled(False)
        self._set_register_editors_enabled()
        self.worker.request_register_write({"bulk_mode_selection": mode})
        self.filter_status_label.setText("Проверка актуальной схемы ТТ перед записью…")

    def _filter_apply_parity(self, *_args):
        if not hasattr(self, "filter_harmonic_table"):
            return
        scope = self.filter_parity.currentText()
        self.settings.setValue("filter_settings/parity", scope)
        for row, harmonic in enumerate(FILTER_HARMONICS):
            visible = ((scope == "Чётные" and harmonic % 2 == 0)
                       or (scope == "Нечётные" and harmonic % 2 == 1))
            self.filter_harmonic_table.setRowHidden(row, not visible)

    def _filter_raw_words(self, address: int, quantity: int = 2) -> list[int] | None:
        words = []
        for offset in range(quantity):
            value = None
            for family in ("FC04", "FC03"):
                value = self.register_scan_values.get(f"{family}:{address + offset:04X}")
                if value is not None:
                    break
            if value is None or isinstance(value, bool):
                return None
            words.append(int(value))
        return words

    def _filter_get_float(self, address: int) -> float | None:
        words = self._filter_raw_words(address, 2)
        if words is None:
            return None
        try:
            value = struct.unpack(">f", struct.pack(">HH", words[0], words[1]))[0]
            return value if math.isfinite(value) else None
        except (OverflowError, struct.error):
            return None

    def _filter_refresh_spectra(self, source, rows):
        # Worker supplies a complete three-phase group; never recompute the other group.
        mean_col, first_col = (6, 8) if source == "grid" else (7, 11)
        self.filter_table_updating = True
        try:
            for harmonic, values in rows.items():
                cells = self.filter_rows[harmonic]
                for index, value in enumerate(values[:3]):
                    self.filter_spectrum_values[(source, f"l{index+1}", harmonic)] = value
                    cell = cells[first_col + index]
                    text = f"{value:.0f}"
                    if cell.text() != text:
                        cell.setText(text)
                text = f"{values[3]:.1f}"
                if cells[mean_col].text() != text:
                    cells[mean_col].setText(text)
        finally:
            self.filter_table_updating = False

    def _filter_refresh_from_registers(self):
        if not hasattr(self, "filter_harmonic_table"):
            return
        # MODE masks are numeric Float32 values. Accept a new set only when all nine blocks validate.
        mode_values: dict[tuple[str, int], int] = {}
        mode_error = None
        for mode in FILTER_MODES:
            for base in (0x3200, 0x3202, 0x3204):
                address = base + MODE_OFFSETS[mode]
                words = self._filter_raw_words(address, 2)
                if words is None:
                    mode_error = "Маски MODE ещё не прочитаны полностью."
                    continue
                try:
                    mode_values[(mode, base)] = decode_mode_mask(words)
                except ValueError as exc:
                    mode_error = str(exc)
        if len(mode_values) == 9 and mode_error is None:
            self.filter_mode_masks = mode_values
            self.filter_modes_read_complete = True
        else:
            self.filter_modes_read_complete = False
            mode_error = mode_error or "Не все девять блоков MODE прочитаны; сохранены последние достоверные значения."
            # Keep the previous complete set; never replace failed/missing blocks with zeroes.

        table = self.filter_harmonic_table
        editing = table.currentItem() if table.state() == table.State.EditingState else None
        self.filter_table_updating = True
        try:
            for harmonic, cells in self.filter_rows.items():
                rate_record = self._filter_record_for("Comp_Degree", harmonic)
                angle_record = self._filter_record_for("Phase_Offsets", harmonic)
                if rate_record:
                    key = self._filter_record_key(rate_record)
                    if cells[1] is not editing and harmonic not in self.filter_dirty_rates and key in self.register_read_values:
                        cells[1].setText(f"{self.register_read_values[key]:.2f}")
                        cells[1].setBackground(QColor("#192638"))
                if angle_record:
                    key = self._filter_record_key(angle_record)
                    if cells[2] is not editing and harmonic not in self.filter_dirty_angles and key in self.register_read_values:
                        cells[2].setText(f"{self.register_read_values[key]:.1f}")
                        cells[2].setBackground(QColor("#192638"))
                for col, mode in zip((3, 4, 5), FILTER_MODES):
                    address, bit = mode_register(harmonic, mode)
                    base = address - MODE_OFFSETS[mode]
                    mask = mode_values.get((mode, base))
                    if mask is not None and (harmonic, mode) not in self.filter_dirty_modes:
                        cells[col].setCheckState(Qt.CheckState.Checked if mask & (1 << bit) else Qt.CheckState.Unchecked)
                        cells[col].setBackground(QColor("#192638"))
                        if mode == "mode3" and not mask & (1 << bit) and harmonic in self.mode3_auto_passed and self.mode3_auto_busy != harmonic:
                            self.mode3_auto_passed.discard(harmonic)
                            self._mode3_auto_mark(harmonic,False)
                            self._mode3_auto_feedback(harmonic,"Откл.","MODE3 отключён по контрольному чтению")
                cells[14].setText("Считано" if rate_record and self._filter_record_key(rate_record) in self.register_read_keys else "Нет данных")
                cells[15].setText("Недоступно" if mode_error else "Отключено")
                if harmonic in self._comp_row_colors:
                    self._comp_color_row(harmonic, self._comp_row_colors[harmonic])
                if harmonic in self._angle_colors: self._angle_color(harmonic,self._angle_colors[harmonic])
        finally:
            self.filter_table_updating = False

        status = self.register_scan_values.get("FC02:0001")
        if status is not None:
            self.filter_state_label.setText(f"Фильтр: {'РАБОТАЕТ' if status else 'ОСТАНОВЛЕН'}" + (" (FC02 · 0x0001)" if self._poll_intervals_unlocked else ""))
        ct_value = self._filter_get_float(0x2022)
        cm_value = self._filter_get_float(0x2020)
        self._filter_update_mode_access(ct_value)
        self.filter_ct_label.setText(f"CT Location: {('Grid/Supply' if abs(ct_value) < 0.01 else 'Load') if ct_value is not None and min(abs(ct_value), abs(ct_value-1)) < .01 else 'не определён'}")
        cm_names = {0: "Intelligent", 1: "Sequential", 2: "All"}
        cm_code = int(round(cm_value)) if cm_value is not None and abs(cm_value-round(cm_value)) < .01 else None
        self.filter_comp_mode_label.setText(f"Compensation Mode: {cm_names.get(cm_code, 'не определён')}")

    def _show_filter_output_currents(self, currents):
        if hasattr(self, "filter_output_current_label"):
            parts = [f"L{i}: " + (f"{v:.1f}" if v is not None and math.isfinite(v) and v >= 0 else "—") + " А" for i, v in enumerate(currents, 1)]
            self.filter_output_current_label.setText("Ток фильтра: " + "   ".join(parts))
            QApplication.instance().interface_language.apply(self.filter_output_current_label)

    def _filter_refresh_live_sample(self, sample: dict):
        if not hasattr(self, "filter_thdi_table"):
            return
        rows = sample.get("filter_thdi_rows")
        if rows is None:
            return
        for index, values in enumerate(rows):
            for row, value in enumerate(values):
                cell = self.filter_thdi_table.item(row, index + 1)
                text = "—" if value is None else f"{value:.2f}"
                if cell.text() != text:
                    cell.setText(text)

    def _filter_record_verified_write(self, request: dict, actual: float | None):
        ref = request.get("filter_ref")
        if not ref:
            return
        kind, harmonic, phase = ref
        if kind == "rate":
            h = int(harmonic); self.filter_dirty_rates.discard(h)
            self.filter_table_updating = True
            try:
                self.filter_rows[h][1].setText(f"{actual:.2f}" if actual is not None else f"{request.get('value', 0):.2f}")
                self.filter_rows[h][1].setBackground(QColor("#192638"))
                self.filter_rows[h][14].setText("Записано · проверено")
            finally:
                self.filter_table_updating = False
        elif kind == "angle":
            h = int(harmonic); self.filter_dirty_angles.discard(h)
            self.filter_table_updating = True
            try:
                self.filter_rows[h][2].setText(f"{actual:.1f}" if actual is not None else f"{request.get('value', 0):.1f}")
                self.filter_rows[h][2].setBackground(QColor("#192638"))
            finally:
                self.filter_table_updating = False
        elif kind == "global_angle":
            address = str(harmonic).lower()
            getattr(self, "filter_dirty_global_angles", {}).pop(address, None)
            getattr(self, "filter_dirty_global_angles", {}).pop(address.upper(), None)
            self.angle_write_in_progress = False
            if hasattr(self, "angle_write_status"):
                self.angle_write_status.setText(
                    f"{address.upper()}: значение записано и проверено обратным чтением."
                    if actual is not None else
                    f"{address.upper()}: запись завершена без подтверждённого числового значения."
                )
            self.filter_status_label.setText(f"{address.upper()}: значение записано и проверено.")
        elif kind == "mode_block":
            mode, pairs = harmonic
            for h, _mode in pairs:
                self.filter_dirty_modes.discard((h, mode))
                self.filter_rows[h][3 + FILTER_MODES.index(mode)].setBackground(QColor("#192638"))
            # The write worker returns a numeric verification value; refresh the
            # unsigned mask from the raw Modbus words on the next scan.
            if actual is not None:
                base = int(request.get("address", 0)) - MODE_OFFSETS[mode]
                self.filter_mode_masks[(mode, base)] = int(request.get("value", 0))

    def _filter_set_bulk_rate(self):
        if not self._register_connection_ready() or self.register_bulk_active or self.register_write_pending:
            self.filter_status_label.setText("Для массовой записи подключитесь и завершите текущую операцию.")
            return
        value = float(self.filter_bulk_rate.value())
        parity = self.filter_parity.currentText()
        targets = select_harmonics(parity)
        answer = QMessageBox.question(
            self, "Подтверждение записи CompRate",
            f"Записать CompRate {value:.2f}% для всех гармоник текущей таблицы ({parity.lower()}, {len(targets)} шт.)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.pages.currentIndex() != 5 or not self._register_connection_ready() or self.register_bulk_active or self.register_write_pending or self.filter_parity.currentText() != parity:
            self.filter_status_label.setText("Условия изменились; массовая запись отменена.")
            return
        self._filter_begin_comp_rate_batch(
            {harmonic: value for harmonic in targets},
            f"Массовое значение {value:.2f}% · {parity}",
        )

    def _filter_prepare_load_rates(self):
        if not self._register_connection_ready():
            self.filter_status_label.setText("Для заполнения от MAX Grid/Load требуется подключение к фильтру.")
            return
        if self.register_bulk_active or self.register_write_pending:
            self.filter_status_label.setText("Дождитесь завершения текущей операции.")
            return
        parity = self.filter_parity.currentText()
        targets = select_harmonics(parity)
        increment = float(self.filter_load_step.value())
        proposals = {}
        for harmonic in targets:
            means = []
            for side in ("grid", "load"):
                values = [self.filter_spectrum_values.get((side, phase, harmonic)) for phase in ("l1", "l2", "l3")]
                if not all(value is not None and math.isfinite(value) and 0 <= value <= 100 for value in values):
                    QMessageBox.warning(self, "Нет спектра Grid/Load", f"Для H{harmonic} нет достоверных значений {side.upper()} по всем трём фазам.")
                    return
                means.append(sum(values) / 3)
            new_value = min(110.0, max(means) * (1.0 + increment / 100.0))
            proposals[harmonic] = new_value
        answer = QMessageBox.question(
            self, "Заполнение от MAX Grid/Load",
            f"Для выбранных гармоник ({len(proposals)} шт.) CompRate будет установлен на {increment:g}% выше наибольшего из Grid mean и Load mean для каждой гармоники (не более 110%).\n\nПродолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        # The confirmation freezes the Grid/Load maximum-derived targets; use the same fresh
        # CompRate snapshot and differential FC16 path as «Записать всем».
        if self.pages.currentIndex() != 5 or not self._register_connection_ready() or self.register_bulk_active or self.register_write_pending or self.filter_parity.currentText() != parity:
            self.filter_status_label.setText("Условия изменились; запись от MAX Grid/Load отменена.")
            return
        self._filter_begin_comp_rate_batch(proposals, f"Заполнение от MAX Grid/Load · прибавка {increment:g}%")

    def _filter_begin_comp_rate_batch(self, target_values: dict[int, float], description: str):
        if not target_values:
            self.filter_status_label.setText("Нет гармоник для записи.")
            return
        if any(h not in FILTER_HARMONICS for h in target_values):
            self.filter_status_label.setText("Пакетная запись отменена: недопустимый номер гармоники.")
            return
        if any(not math.isfinite(float(v)) or not 0.0 <= float(v) <= 110.0 for v in target_values.values()):
            self.filter_status_label.setText("Пакетная запись отменена: Comp. Rate должен быть в диапазоне 0–110%.")
            return
        self.filter_pending_comp_rate_batch = {
            "targets": {int(h): float(v) for h, v in target_values.items()},
            "description": description,
            "started_at": time.perf_counter(),
        }
        self.register_bulk_active = True
        self._set_register_editors_enabled()
        self.filter_status_label.setText("Ожидаю ближайший цикл опроса для предварительного чтения CompRate…")
        self.worker.request_register_range_read({
            "address": 0x2A00, "quantity": 98, "purpose": "comp_rate_source_snapshot"
        })

    def _filter_execute_comp_rate_batch(self, batch: dict):
        requests = []
        for harmonic, value in sorted(batch["targets"].items()):
            record = self._filter_record_for("Comp_Degree", harmonic)
            key = self._filter_record_key(record) if record else None
            if not record or key not in self.register_read_values:
                self.register_bulk_active = False
                self._set_register_editors_enabled()
                self.filter_status_label.setText("Нет свежих данных; запись отменена.")
                return
            original = float(self.register_read_values[key])
            if not math.isfinite(original) or not 0 <= original <= 110:
                self.register_bulk_active = False
                self._set_register_editors_enabled()
                return
            words = encode_float32(value)
            if encode_float32(original) == words:
                continue
            requests.append({"address": int(record["address"], 16), "words": words,
                             "record": dict(record), "value": value,
                             "filter_ref": ("rate", harmonic, ""), "priority": "harmonic_table"})
        self._log("INFO", f"{batch['description']} · CompRate: проверено {len(batch['targets'])}, пропущено {len(batch['targets'])-len(requests)}, к записи {len(requests)}")
        self.register_bulk_queue = requests
        self.register_bulk_total = len(requests)
        self.register_bulk_completed = 0
        if not requests:
            self.register_bulk_active = False
            self._set_register_editors_enabled()
            self.filter_status_label.setText("Все значения совпадают; запись не требуется.")
            return
        self.filter_status_label.setText(f"Записываю только изменённые CompRate: {len(requests)}")
        self._start_deferred_filter_batch(requests)

    def _open_harmonic_angles(self):
        if not self._register_connection_ready() or self.register_bulk_active or self.register_write_pending or self.mode3_auto_busy is not None:
            QMessageBox.information(self, "Настройка углов", "Нет связи или выполняется другая операция.")
            return
        worker = self.worker
        dialog = QDialog(self)
        dialog.setWindowTitle("Настройка углов и CompRate гармоник")
        dialog.setMinimumWidth(520)
        form = QVBoxLayout(dialog)
        rows = QGridLayout(); form.addLayout(rows)
        rows.addWidget(QLabel("Гармоника"), 0, 0)
        rows.addWidget(QLabel("Phase Angle, °"), 0, 1)
        rows.addWidget(QLabel("CompRate, %"), 0, 2)
        editors = []
        for i in range(5):
            title = QLabel(); editor = AngleSpinBox()
            editor.setRange(-180, 180); editor.setDecimals(1)
            editor.setSingleStep(0.1); editor.setSuffix(" °")
            editor.setKeyboardTracking(False)
            rate = AngleSpinBox(); rate.setRange(0, 110); rate.setDecimals(2)
            rate.setSingleStep(1); rate.setSuffix(" %"); rate.setKeyboardTracking(False)
            rows.addWidget(title, i+1, 0); rows.addWidget(editor, i+1, 1); rows.addWidget(rate, i+1, 2)
            editors.append((title, editor, rate))
        nav = QHBoxLayout(); prev = QPushButton("◀"); nxt = QPushButton("▶")
        caption = QLabel(); nav.addWidget(prev); nav.addWidget(caption, 1); nav.addWidget(nxt)
        form.addLayout(nav)
        status = QLabel(); status.setWordWrap(True); form.addWidget(status)
        close = QPushButton("Закрыть"); form.addWidget(close)
        page = 0; busy = False; generation = 0; pending = None
        cancelled = Event(); confirmed = {}
        poll_timer = QTimer(dialog)
        poll_timer.setSingleShot(True)
        poll_timer.setInterval(round(self._poll_interval_values()["Harmonic Angles and CompRate"] * 1000))
        parity = self.histogram_parity.currentData()
        harmonics = [h for h in FILTER_HARMONICS
                     if parity == "all" or (parity == "odd" and h % 2 == 1)
                     or (parity == "even" and h % 2 == 0)]

        def controls(enabled):
            prev.setEnabled(enabled and page > 0)
            nxt.setEnabled(enabled and (page+1)*5 < len(harmonics))
            for i, (_, angle, rate) in enumerate(editors):
                for kind, editor in (("angle", angle), ("rate", rate)):
                    editor.setEnabled(enabled and page*5+i < len(harmonics) and (harmonics[page*5+i], kind) in confirmed)

        def load():
            nonlocal busy, generation
            poll_timer.stop()
            busy = True; generation += 1; confirmed.clear(); controls(False)
            group = harmonics[page*5:page*5+5]
            caption.setText(f"H{group[0]} – H{group[-1]}")
            for i, (title, editor, rate) in enumerate(editors):
                visible = i < len(group); title.setVisible(visible); editor.setVisible(visible); rate.setVisible(visible)
                if visible: title.setText(f"H{group[i]}")
            status.setText("Чтение углов и CompRate…")
            if not self._register_connection_ready() or self.worker is not worker:
                busy = False; status.setText("Нет подключения."); controls(True); poll_timer.start(); return
            worker.request_register_range_read({"purpose":"harmonic_angles_open", "dialog_id":id(dialog), "generation":generation, "addresses":[address for h in group for address in (phase_angle_register(h), int(self._filter_record_for("Comp_Degree", h)["address"], 16))], "cancel_event":cancelled})

        def read_done(request, success, message):
            nonlocal busy
            if request.get("purpose") != "harmonic_angles_open" or request.get("dialog_id") != id(dialog) or request.get("generation") != generation or cancelled.is_set(): return
            busy = False
            if success:
                values = request.get("angle_values", {})
                for i, h in enumerate(harmonics[page*5:page*5+5]):
                    for kind, a, editor, low, high in (
                        ("angle", phase_angle_register(h), editors[i][1], -180, 180),
                        ("rate", int(self._filter_record_for("Comp_Degree", h)["address"], 16), editors[i][2], 0, 110)):
                        try: value = struct.unpack(">f", struct.pack(">HH", values[f"FC04:{a:04X}"], values[f"FC04:{a+1:04X}"]))[0]
                        except (KeyError, ValueError, struct.error): continue
                        if not math.isfinite(value) or not low <= value <= high: continue
                        editor.blockSignals(True); editor.setValue(value); editor.blockSignals(False)
                        confirmed[h, kind] = editor.value()
                self.register_scan_values.update(values)
            status.setText("Готово к изменению." if success and len(confirmed)==2*len(harmonics[page*5:page*5+5]) else "Не удалось прочитать все параметры. " + (message if not success else ""))
            controls(True)
            poll_timer.start()

        def refresh_idle():
            if (busy or self.register_bulk_active or self.register_write_pending
                    or self.mode3_auto_busy is not None
                    or any(editor.lineEdit().isModified()
                           for _, angle, rate in editors for editor in (angle, rate)
                           if editor.hasFocus() or editor.lineEdit().hasFocus())):
                poll_timer.start(); return
            load()

        poll_timer.timeout.connect(refresh_idle)

        def write(i, kind):
            nonlocal busy, pending
            if busy or page*5+i >= len(harmonics): return
            h = harmonics[page*5+i]; editor = editors[i][1 if kind == "angle" else 2]; value = editor.value()
            if (h, kind) not in confirmed or value == confirmed[h, kind]: return
            record = self._filter_record_for("Phase_Offsets" if kind == "angle" else "Comp_Degree", h)
            if not record or not self._register_connection_ready() or self.worker is not worker or self.register_bulk_active or self.register_write_pending or self.mode3_auto_busy is not None:
                editor.blockSignals(True); editor.setValue(confirmed[h, kind]); editor.blockSignals(False)
                status.setText("Запись недоступна. Повторите после завершения операции."); return
            poll_timer.stop()
            pending = h; busy = True; controls(False)
            status.setText(f"H{h}: запись и проверка…")
            self.register_bulk_queue = [{"address":int(record["address"], 16), "words":encode_float32(value), "record":dict(record), "value":value, "filter_ref":(kind,h,""), "before":confirmed[h, kind], "priority":"harmonic_table", "harmonic_angle_dialog":id(dialog)}]
            self.register_bulk_active = True; self.register_bulk_total = 1; self.register_bulk_completed = 0
            self._send_next_profile_write()

        def write_done(request, accepted, message):
            nonlocal pending, busy
            if request.get("harmonic_angle_dialog") != id(dialog) or cancelled.is_set(): return
            verified = accepted and list(request.get("readback") or []) == list(request.get("words") or [])
            kind, h, _ = request["filter_ref"]
            i = harmonics.index(h) - page*5
            editor = editors[i][1 if kind == "angle" else 2]
            raw = request.get("readback") if accepted else None
            actual = None
            if raw is not None and len(raw) == 2:
                try:
                    actual = struct.unpack(">f", struct.pack(">HH", *raw))[0]
                except (ValueError, TypeError, struct.error):
                    pass
            if actual is not None and math.isfinite(actual) and editor.minimum() <= actual <= editor.maximum():
                editor.blockSignals(True); editor.setValue(actual); editor.blockSignals(False)
                confirmed[h, kind] = editor.value()
            else:
                editor.blockSignals(True); editor.setValue(confirmed[h, kind]); editor.blockSignals(False)
                confirmed.pop((h, kind), None)
            pending = None; busy = False
            controls(True)
            poll_timer.start()
            if verified:
                status.setText(f"H{h}: {'Phase Angle' if kind == 'angle' else 'CompRate'} записан и проверен.")
            else:
                status.setText(f"H{h}: запись не подтверждена. При отсутствии чтения дождитесь обновления или откройте страницу заново.")
                QMessageBox.warning(dialog, "Настройка углов", "Запись не подтверждена: " + message)

        def turn(delta):
            nonlocal page
            if busy: return
            page += delta; load()
        for i, (_, angle, rate) in enumerate(editors):
            for kind, editor in (("angle", angle), ("rate", rate)):
                editor.stepped.connect(lambda i=i, kind=kind: write(i, kind))
                editor.editingFinished.connect(lambda i=i, kind=kind: write(i, kind))
        prev.clicked.connect(lambda: turn(-1)); nxt.clicked.connect(lambda: turn(1))
        close.clicked.connect(lambda: dialog.accept() if pending is None else None)
        worker.register_range_read_completed.connect(read_done)
        worker.register_write_completed.connect(write_done)
        load()
        try: dialog.exec()
        finally:
            poll_timer.stop()
            cancelled.set()
            worker.register_range_read_completed.disconnect(read_done)
            worker.register_write_completed.disconnect(write_done)

    def _save_filter_target_grid(self):
        self.settings.setValue("compensation/target_grid_mean", self.filter_target_grid.value())
        self.settings.sync()
        if self.settings.status() != QSettings.Status.NoError:
            QMessageBox.warning(self, "Настройка компенсации", "Не удалось сохранить настройки.")

    def _open_comp_current_settings(self):
        if not self._poll_intervals_unlocked:
            return
        if not self._register_connection_ready():
            QMessageBox.information(self, "Настройка компенсации", "Нет подключения к фильтру.")
            return
        worker = self.worker
        dialog = QDialog(self)
        dialog.setWindowTitle("Настройка компенсации")
        dialog.setMinimumWidth(440)
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        layout.addLayout(form)
        fields = [QLabel("—") for _ in range(5)]
        for name, field in zip(("Номинальный ток (Parallel Machine Capacity)",
                                "Фактический ток L1", "Фактический ток L2",
                                "Фактический ток L3", "Максимальный ток фаз"), fields):
            form.addRow(name, field)
        initial_rate = QSpinBox(dialog)
        final_rate = QSpinBox(dialog)
        for editor in (initial_rate, final_rate):
            editor.setRange(0, 110)
            editor.setSuffix(" %")
        initial_rate.setValue(self.settings.value("compensation/initial_rate", 50, type=int))
        final_rate.setValue(self.settings.value("compensation/final_rate", 110, type=int))
        final_rate.setValue(max(initial_rate.value(), final_rate.value()))
        form.addRow("Начальный Comp. Rate", initial_rate)
        form.addRow("Конечный Comp. Rate", final_rate)
        measurement_points = QSpinBox(dialog)
        measurement_points.setRange(2, 111)
        measurement_points.setValue(self.settings.value("compensation/measurement_points", 4, type=int))
        form.addRow("Количество точек измерения", measurement_points)
        target_grid = QDoubleSpinBox(dialog)
        target_grid.setRange(0.0, 255.0)
        target_grid.setDecimals(1)
        target_grid.setSingleStep(0.1)
        target_grid.setValue(self.settings.value("compensation/target_grid_mean", 1.0, type=float))
        form.addRow("Задание Grid mean", target_grid)
        filter_time = QSpinBox(dialog)
        filter_time.setRange(1, 600)
        filter_time.setSingleStep(1)
        filter_time.setSuffix(" сек.")
        filter_time.setValue(self.settings.value("compensation/signal_filter_time", 5, type=int))
        form.addRow("Время фильтрации сигналов", filter_time)

        def save_rates():
            if initial_rate.value() > final_rate.value():
                QMessageBox.warning(dialog, "Настройка компенсации", "Начальный Comp. Rate не должен превышать конечный.")
                return
            self.settings.setValue("compensation/initial_rate", initial_rate.value())
            self.settings.setValue("compensation/final_rate", final_rate.value())
            self.settings.setValue("compensation/measurement_points", measurement_points.value())
            self.settings.setValue("compensation/target_grid_mean", target_grid.value())
            self.settings.setValue("compensation/signal_filter_time", filter_time.value())
            self.settings.sync()
            if self.settings.status() != QSettings.Status.NoError:
                QMessageBox.warning(dialog, "Настройка компенсации", "Не удалось сохранить настройки.")
                return
            self.filter_target_grid.setValue(target_grid.value())
            dialog.accept()

        status = QLabel("Чтение…")
        status.setWordWrap(True)
        layout.addWidget(status)
        close = QPushButton("Сохранить и закрыть")
        close.clicked.connect(save_rates)
        layout.addWidget(close)
        timer = QTimer(dialog)
        timer.setSingleShot(True)
        timer.setInterval(5000)
        cancelled = Event()

        def refresh():
            if not self._register_connection_ready() or self.worker is not worker:
                for field in fields: field.setText("—")
                status.setText("Нет подключения.")
                timer.start()
                return
            worker.request_register_range_read({"purpose": "comp_current_settings", "dialog_id": id(dialog), "cancel_event": cancelled})

        def completed(request, success, message):
            if request.get("purpose") != "comp_current_settings" or request.get("dialog_id") != id(dialog) or cancelled.is_set():
                return
            try:
                if not success: raise ValueError(message)
                values = [struct.unpack(">f", struct.pack(">HH", *words))[0] for words in request["current_words"]]
                if len(values) != 4 or not all(math.isfinite(v) and v >= 0 for v in values) or values[0] <= 0:
                    raise ValueError("Некорректные данные")
                for field, value in zip(fields, values + [max(values[1:])]):
                    field.setText(f"{value:.1f} А")
                status.setText("Обновлено: " + datetime.now().strftime("%H:%M:%S"))
            except (ValueError, KeyError, TypeError, struct.error) as exc:
                for field in fields: field.setText("—")
                status.setText(str(exc))
            timer.start()

        timer.timeout.connect(refresh)
        worker.register_range_read_completed.connect(completed)
        refresh()
        try:
            dialog.exec()
        finally:
            cancelled.set()
            timer.stop()
            worker.register_range_read_completed.disconnect(completed)

    def _open_global_angle_settings(self):
        if self.register_bulk_active or self.register_write_pending:
            QMessageBox.information(self, "Настройка углов", "Дождитесь завершения текущей операции.")
            return
        addresses = [
            ("0x2500", "Fundamental phase angle offset", -40.0, 40.0, 2, "Общее смещение фундаментальной составляющей"),
            ("0x250E", "L1 phase angle offset", -180.0, 180.0, 2, "Индивидуальное смещение L1"),
            ("0x2510", "L2 phase angle offset", -180.0, 180.0, 2, "Индивидуальное смещение L2"),
            ("0x2512", "L3 phase angle offset", -180.0, 180.0, 2, "Индивидуальное смещение L3"),
        ]
        if not self._register_connection_ready():
            QMessageBox.warning(self, "Настройка углов", "Нет подключения к фильтру.")
            return
        worker = self.worker
        self.angle_write_in_progress = False
        dialog = QDialog(self)
        dialog.setWindowTitle("Общие смещения углов")
        dialog.setMinimumWidth(560)
        form = QFormLayout(dialog)
        editors = {}
        auto_checks = {}
        for address, title, low, high, decimals, description in addresses:
            row = QHBoxLayout()
            editor = AngleSpinBox()
            editor.setRange(low, high)
            editor.setDecimals(1)
            editor.setSingleStep(0.1)
            editor.setSuffix(" °")
            record = next((r for r in self.register_records
                           if str(r.get("address", "")).lower() == address.lower()), None)
            # Reuse the most recent values from the application's common register scan.
            # Opening this dialog must not launch a separate Modbus read.
            current = self._filter_get_float(int(address, 16))
            has_common_value = current is not None and low <= current <= high
            if has_common_value:
                editor.setValue(current)
            elif record:
                editor.setValue(float(record.get("default", 0) or 0))
            else:
                editor.setValue(0)
            row.addWidget(editor, 1)
            auto_check = QCheckBox()
            auto_check.setToolTip("Automatic tuning selection" if QApplication.instance().interface_language.language == "en" else "Выбор для автоматической настройки")
            auto_check.setAccessibleName(f"{title}: Auto")
            row.addWidget(auto_check)
            auto_checks[address] = auto_check
            editor.setEnabled(False)
            source_note = "чтение при открытии"
            info = QLabel((f"{address} · Float32 · " if self._poll_intervals_unlocked else "") + f"{low:g}…{high:g}°" + (f" · {source_note}" if self._poll_intervals_unlocked else ""))
            info.setObjectName("muted")
            row.addWidget(info)
            form.addRow(f"{title}:", row)
            editors[address] = (editor, record, low, high)
        note = QLabel("Общая настройка смещения углов.")
        note.setWordWrap(True)
        form.addRow(note)
        buttons = QHBoxLayout()
        self.angle_write_status = QLabel("Готово к изменению.")
        self.angle_write_status.setObjectName("muted")
        cancel_button = QPushButton("Закрыть")
        buttons.addWidget(self.angle_write_status, 1)
        settings_button = QPushButton("Settings" if QApplication.instance().interface_language.language == "en" else "Настройка")
        settings_button.setVisible(self._poll_intervals_unlocked)
        buttons.addWidget(settings_button)
        buttons.addWidget(cancel_button)
        form.addRow(buttons)

        pending_angles = set()
        queue = []
        active = [None, None]
        closing = [False]
        defaults = (("low", "Начальный угол / Start angle", -2.), ("high", "Конечный угол / End angle", 2.), ("points", "Точки / Points", 4), ("settle", "Стабилизация / Settling (s)", 5), ("step", "Шаг / Fine step", .2))
        def config(a):
            return dict(address=a, **{k:self.settings.value("global_angle_points/"+a+"/"+k, ({"low": -5.0, "high": 5.0} if a == "0x2500" else {"low": -2.0, "high": 2.0}).get(k, d), type=type(d)) for k,_,d in defaults})
        balance_defaults = tuple((k, label, {"low": -2.0, "high": 2.0, "points": 5, "settle": 5}.get(k, d)) for k, label, d in defaults) + (("tolerance", "Допуск", .2),)
        def balance_config(a):
            return dict(address=a, **{k:self.settings.value("global_angle_points/balance/"+k,d,type=type(d)) for k,_,d in balance_defaults})
        en = QApplication.instance().interface_language.language == "en"
        balance_button = QPushButton("Equalize Grid" if en else "Выставить среднее значение")
        form.insertRow(form.rowCount()-1, balance_button)
        range_controls = []
        def add_search_range(label, group, limit):
            row = QHBoxLayout()
            lo_box, hi_box = QDoubleSpinBox(dialog), QDoubleSpinBox(dialog)
            for e, key in ((lo_box, "low"), (hi_box, "high")):
                e.setRange(-limit, limit)
                e.setDecimals(1)
                e.setSingleStep(.1)
                e.setSuffix(" °")
                e.setValue(config(group[0])[key])
            row.addWidget(QLabel("From" if en else "От"))
            row.addWidget(lo_box)
            row.addWidget(QLabel("To" if en else "До"))
            row.addWidget(hi_box)
            apply = QPushButton("Apply" if en else "Применить")
            row.addWidget(apply)
            range_controls.extend((lo_box, hi_box, apply))
            form.insertRow(form.rowCount()-1, label, row)
            def save_range():
                if active[0] or queue:
                    return
                lo, hi = lo_box.value(), hi_box.value()
                if lo >= hi or any(round((hi-lo)*10)+1 < config(a)["points"] for a in group):
                    QMessageBox.warning(dialog, label, "Invalid range for measurement points" if en else "Диапазон недостаточен для количества точек измерения")
                    return
                for a in group:
                    self.settings.setValue("global_angle_points/"+a+"/low", lo)
                    self.settings.setValue("global_angle_points/"+a+"/high", hi)
                self.settings.sync()
                self.angle_write_status.setText(label + (": saved" if en else ": сохранён"))
            apply.clicked.connect(save_range)
        add_search_range("Fundamental search range" if en else "Диапазон общего угла", [addresses[0][0]], 40.)
        add_search_range("L1–L3 search range" if en else "Диапазон фаз L1–L3", [a for a,*_ in addresses[1:]], 180.)
        def settings_open():
            if not self._poll_intervals_unlocked or active[0]: return
            en = QApplication.instance().interface_language.language == "en"
            dlg=QDialog(dialog); dlg.setWindowTitle("Settings" if en else "Настройка")
            outer=QVBoxLayout(dlg)
            scroll=QScrollArea(dlg); scroll.setWidgetResizable(True)
            panel=QWidget(); layout=QGridLayout(panel); fields={}
            layout.setHorizontalSpacing(10); layout.setVerticalSpacing(8)
            layout.addWidget(QLabel("Parameter" if en else "Параметр"),0,0)
            labels = (("Начальный угол, °", "Start angle, °"), ("Конечный угол, °", "End angle, °"), ("Точки измерения", "Measurement points"), ("Стабилизация, с", "Settling, s"), ("Шаг поиска, °", "Fine step, °"))
            for r, pair in enumerate(labels,1):
                layout.addWidget(QLabel(pair[int(en)]),r,0)
            for col,(a,title,low,high,*_) in enumerate(addresses,1):
                header=QLabel(("Fundamental" if en else "Общий угол") if col==1 else f"L{col-1}")
                header.setAlignment(Qt.AlignmentFlag.AlignCenter)
                layout.addWidget(header,0,col); layout.setColumnStretch(col,1)
                fields[a]={}; cfg=config(a)
                for r,(k,label,d) in enumerate(defaults,1):
                    e=QDoubleSpinBox(panel) if isinstance(d,float) else QSpinBox(panel)
                    if isinstance(d,float): e.setDecimals(1); e.setSingleStep(.1)
                    e.setRange(*( (low,high) if k in ('low','high') else (4,101) if k=='points' else (1,600) if k=='settle' else (.1,10)))
                    e.setValue(cfg[k]); fields[a][k]=e; layout.addWidget(e,r,col)
            layout.addWidget(QLabel("Equalize Grid" if en else "Выравнивание Grid"),0,5)
            fields['balance']={}; cfg=balance_config('balance')
            for r,(k,label,d) in enumerate(balance_defaults,1):
                e=QDoubleSpinBox(panel) if isinstance(d,float) else QSpinBox(panel)
                if isinstance(d,float): e.setDecimals(1); e.setSingleStep(.1)
                e.setRange(*((-180,180) if k in ('low','high') else (4,101) if k=='points' else (1,600) if k=='settle' else (.1,10)))
                e.setValue(cfg[k]); fields['balance'][k]=e; layout.addWidget(e,r,5)
            layout.addWidget(QLabel("Tolerance, pp" if en else "Допуск, п.п."),6,0)
            scroll.setWidget(panel); outer.addWidget(scroll,1)
            buttons=QHBoxLayout(); buttons.addStretch(1)
            save=QPushButton("Save" if en else "Сохранить")
            close=QPushButton("Close" if en else "Закрыть"); close.clicked.connect(dlg.reject)
            buttons.addWidget(save); buttons.addWidget(close); outer.addLayout(buttons)
            screen=dialog.screen().availableGeometry()
            dlg.resize(min(1000,screen.width()-40),min(420,screen.height()-80))
            def commit():
                for a,f in fields.items():
                    if round((f['high'].value()-f['low'].value())*10)+1<f['points'].value():
                        QMessageBox.warning(dlg,"Settings","Invalid range / Некорректный диапазон"); return
                for a,f in fields.items():
                    for k,e in f.items(): self.settings.setValue("global_angle_points/"+a+"/"+k,e.value())
                dlg.accept()
            save.clicked.connect(commit); dlg.exec()
        settings_button.clicked.connect(settings_open)
        def start_next():
            if closing[0] or active[0] or not queue: return
            if self.register_bulk_active or self.register_write_pending or pending_angles or self.angle_write_in_progress:
                retry.start(300); return
            if not self._register_connection_ready() or self.worker is not worker:
                queue.clear(); balance_button.setEnabled(True); return
            a=queue.pop(0); active[:]=[a,Event()]
            self.register_bulk_active=True; self._set_register_editors_enabled()
            for e,*_ in editors.values(): e.setEnabled(False)
            for key in (list(editors)[1:] if a == 'balance' else [a]):
                editors[key][0].setStyleSheet('background:#65512d')
            settings_button.setEnabled(False)
            balance_button.setEnabled(False)
            for c in auto_checks.values(): c.setEnabled(a != "balance")
            for e in range_controls: e.setEnabled(False)
            worker.request_register_write(dict(comp_live=True,global_angle_points=True,config=({"balance_all": [balance_config(key) for key in list(editors)[1:]]} if a == "balance" else config(a)),cancel=active[1]))
        retry=QTimer(dialog); retry.setSingleShot(True); retry.timeout.connect(start_next)
        def start_balance():
            if active[0] or queue or not self._register_connection_ready(): return
            queue.append("balance"); balance_button.setEnabled(False); start_next()
        balance_button.clicked.connect(start_balance)
        def toggle(a,checked):
            if checked:
                if a not in queue and a!=active[0]: queue.append(a)
                start_next()
            elif a==active[0]: active[1].set()
            elif a in queue: queue.remove(a)
        for a,c in auto_checks.items(): c.toggled.connect(lambda checked,a=a:toggle(a,checked))
        def progress(message):
            if not active[0]: return
            if message.startswith('GLOBALBACK '):
                _,addr,value=message.split(); a='0x'+addr
                e=editors[a][0]; e.blockSignals(True); e.setValue(float(value)); e.blockSignals(False)
                for i,w in enumerate(encode_float32(float(value))): self.register_scan_values[f'FC04:{int(a,16)+i:04X}']=w
            self.angle_write_status.setText(message)
        def finished(message):
            if not active[0]: return
            a=active[0]; active[:]=[None,None]; self.register_bulk_active=False
            for key in (list(editors)[1:] if a == "balance" else [a]):
                c=auto_checks[key]; c.blockSignals(True); c.setChecked(False); c.blockSignals(False)
                editors[key][0].setStyleSheet('background:'+('#24543b' if message.startswith('GLOBAL_OK') else '#80502c' if message.startswith('GLOBAL_NO') else '#5b3434'))
            self.angle_write_status.setText(message); self._log('Global angle',message)
            self._set_register_editors_enabled(); settings_button.setEnabled(True)
            for e,*_ in editors.values(): e.setEnabled(True)
            if closing[0]:
                queue.clear()
                if message.startswith(('GLOBAL_CANCELLED', 'GLOBAL_NO', 'GLOBAL_OK')):
                    dialog.accept()
                    return
                closing[0] = False
                cancel_button.setEnabled(True)
                QMessageBox.warning(dialog, "Настройка углов", "Закрытие отменено: восстановление исходных углов не подтверждено.\n" + message)
            if message.startswith(('GLOBAL_OK','GLOBAL_NO')): start_next()
            else:
                queue.clear()
                for c in auto_checks.values(): c.blockSignals(True); c.setChecked(False); c.blockSignals(False)
            if not active[0]:
                balance_button.setEnabled(True)
                for c in auto_checks.values(): c.setEnabled(True)
                for e in range_controls: e.setEnabled(True)
                poll_timer.start()
        worker.comp_progress.connect(progress); worker.comp_finished.connect(finished)
        def connection_lost():
            finished("Connection lost / Связь прервана")
        worker.finished.connect(connection_lost)


        def write_one(address, editor, record, low, high):
            if address not in pending_angles:
                return
            if getattr(self, "angle_write_in_progress", False) or self.register_bulk_active or self.register_write_pending:
                angle_timers[address].start(50)
                self.angle_write_status.setText("Ожидание завершения предыдущей записи…")
                return
            if not self._register_connection_ready():
                self.angle_write_status.setText("Нет подключения. Значение не отправлено.")
                return
            if record is None:
                self.angle_write_status.setText(f"{address}: регистр отсутствует в карте.")
                return
            value = float(editor.value())
            if not math.isfinite(value) or not low <= value <= high:
                self.angle_write_status.setText(f"{address}: допустимо {low:g}…{high:g}°.")
                return
            before = self._filter_get_float(int(address, 16))
            if before is None:
                self.angle_write_status.setText(
                    f"{address}: нет значения в последнем общем опросе. Обновите общие параметры."
                )
                return
            # A cached scan may predate the previous FC16. Never suppress an
            # explicit edit (especially zero) using that stale snapshot.
            if value == 0.0:
                value = 0.0  # canonical positive IEEE-754 zero
            pending_angles.discard(address)
            request = {
                "address": int(address, 16),
                "words": encode_float32(value),
                "record": dict(record),
                "value": value,
                "filter_ref": ("global_angle", address, ""),
                "before": f"{float(before):.2f}",
                "priority": "harmonic_table",
            }
            self.angle_write_in_progress = True
            self.angle_write_status.setText(f"{address}: отправка {value:.2f}° через FC16…")
            self.register_bulk_queue = [request]
            self.register_bulk_active = True
            self.register_bulk_total = 1
            self.register_bulk_completed = 0
            self._send_next_profile_write()

        # Arrow clicks are debounced briefly so holding an arrow writes the final
        # selected value once, rather than flooding Modbus with every repeat step.
        angle_timers = {}
        for address, (editor, record, low, high) in editors.items():
            timer = QTimer(dialog)
            timer.setSingleShot(True)
            timer.setInterval(300)
            timer.timeout.connect(
                lambda a=address, e=editor, r=record, lo=low, hi=high: write_one(a, e, r, lo, hi)
            )
            angle_timers[address] = timer
            editor.valueChanged.connect(lambda _v, a=address: pending_angles.add(a))
            editor.stepped.connect(lambda a=address, t=timer: (pending_angles.add(a), t.start(300)))
            editor.editingFinished.connect(timer.stop)
            editor.editingFinished.connect(
                lambda a=address, e=editor, r=record, lo=low, hi=high: write_one(a, e, r, lo, hi)
            )

        def close_dialog():
            if closing[0]: return
            queue.clear()
            retry.stop()
            if active[0]:
                closing[0] = True
                cancel_button.setEnabled(False)
                for c in auto_checks.values(): c.setEnabled(False)
                self.angle_write_status.setText("Остановка и восстановление исходных углов…")
                active[1].set()
                return
            if getattr(self, "angle_write_in_progress", False) or pending_angles or any(t.isActive() for t in angle_timers.values()):
                self.angle_write_status.setText("Дождитесь завершения записи перед закрытием.")
                return
            dialog.accept()

        poll_timer = QTimer(dialog)
        poll_timer.setSingleShot(True)
        poll_timer.setInterval(round(self._poll_interval_values()["Global Angles"] * 1000))
        cancelled = Event()
        initialized = False

        def request_angles():
            if cancelled.is_set() or active[0]:
                return
            if self.angle_write_in_progress or self.register_bulk_active or self.register_write_pending or pending_angles:
                poll_timer.start()
                return
            if not self._register_connection_ready() or self.worker is not worker:
                poll_timer.start()
                return
            worker.request_register_range_read({"purpose": "global_angles_open", "dialog_id": id(dialog), "cancel_event": cancelled})

        poll_timer.timeout.connect(request_angles)

        def initial_read(request, success, message):
            nonlocal initialized
            if request.get("purpose") != "global_angles_open" or request.get("dialog_id") != id(dialog):
                return
            if cancelled.is_set() or active[0]:
                return
            poll_timer.start()
            if not success:
                self.angle_write_status.setText(message)
                return
            if self.angle_write_in_progress or self.register_bulk_active or self.register_write_pending or pending_angles:
                return
            values = request.get("angle_values", {})
            decoded = {}
            for address, (editor, record, low, high) in editors.items():
                base = int(address, 16)
                try:
                    value = struct.unpack(">f", struct.pack(">HH", values[f"FC04:{base:04X}"], values[f"FC04:{base+1:04X}"]))[0]
                except (KeyError, ValueError, struct.error):
                    self.angle_write_status.setText("Неполное чтение углов.")
                    return
                if not math.isfinite(value) or not low <= value <= high:
                    self.angle_write_status.setText("Недостоверное значение угла.")
                    return
                decoded[address] = value
            self.register_scan_values.update(values)
            for address, value in decoded.items():
                editor = editors[address][0]
                if initialized and (editor.hasFocus() or editor.lineEdit().hasFocus()):
                    continue
                editor.blockSignals(True)
                editor.setValue(value)
                editor.blockSignals(False)
                editor.setEnabled(True)
            initialized = True
            self.angle_write_status.setText("Чтение завершено. Готово к изменению.")

        # Prevent closing via Escape/window X while a live operation is running.
        original_reject = dialog.reject
        def reject():
            close_dialog()
        dialog.reject = reject
        cancel_button.clicked.connect(close_dialog)
        worker.register_range_read_completed.connect(initial_read)
        self.angle_write_status.setText("Чтение четырёх параметров…")
        request_angles()
        try:
            dialog.exec()
        finally:
            if active[1]: active[1].set()
            retry.stop()
            worker.comp_progress.disconnect(progress)
            worker.comp_finished.disconnect(finished)
            worker.finished.disconnect(connection_lost)
            cancelled.set()
            poll_timer.stop()
            worker.register_range_read_completed.disconnect(initial_read)

    def _filter_reset_mode3(self):
        if (not self._register_connection_ready() or self.register_bulk_active
                or self.register_write_pending or self.mode3_auto_busy is not None
                or self.filter_auto_write_timer.isActive()):
            QMessageBox.warning(self, "Сброс MODE3", "Нет связи или выполняется другая операция.")
            return
        if QMessageBox.question(self, "Сброс MODE3", "Отключить все включённые MODE3 H2–H50 (чётные и нечётные)?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        if (not self._register_connection_ready() or self.register_bulk_active or self.register_write_pending
                or self.mode3_auto_busy is not None or self.filter_auto_write_timer.isActive()):
            return
        self.register_bulk_active = True
        self.filter_harmonic_table.setEnabled(False)
        self._set_register_editors_enabled()
        self.worker.request_register_range_read({"address": 0x320C, "quantity": 6, "purpose": "mode3_reset_snapshot"})

    def _filter_finish_mode3_reset(self, request, success, message):
        self.register_bulk_active = False
        self.filter_harmonic_table.setEnabled(True)
        self._set_register_editors_enabled()
        try:
            if not success or not self._register_connection_ready() or self.pages.currentIndex() != 5:
                raise ValueError(message + " Сброс отменён.")
            values = request.get("values", [])
            if len(values) != 6:
                raise ValueError("Неполное чтение MODE3")
            requests = []
            for address in (0x320C, 0x320E, 0x3210):
                offset = address - 0x320C
                mask = decode_mode_mask(values[offset:offset+2])
                pairs = [(h, "mode3") for h in FILTER_HARMONICS if mode_register(h, "mode3")[0] == address and mask & (1 << mode_register(h, "mode3")[1])]
                if not pairs:
                    continue
                changes = [(mode_register(h, "mode3")[1], False) for h, _ in pairs]
                target = mask & ~sum(1 << bit for bit, _ in changes)
                requests.append(dict(address=address, words=encode_mode_mask(target), value=target,
                    record={"sheet": "Harmonic_Modes", "address": f"0x{address:04X}"},
                    filter_ref=("mode_block", ("mode3", tuple(pairs)), "mode3"),
                    mode_changes=changes, priority="harmonic_table"))
            if requests:
                self._start_deferred_filter_batch(requests)
            else:
                QMessageBox.information(self, "Сброс MODE3", "Все MODE3 уже отключены. Запись не требуется.")
        except (ValueError, TypeError, struct.error) as exc:
            QMessageBox.warning(self, "Сброс MODE3", str(exc))

    def _filter_set_bulk_angle(self):
        if (not self._register_connection_ready() or self.pages.currentIndex() != 5
                or self.register_bulk_active or self.register_write_pending
                or self.mode3_auto_busy is not None or self.filter_auto_write_timer.isActive()
                or self.filter_dirty_angles or self.filter_dirty_rates or self.filter_dirty_modes):
            QMessageBox.warning(self, "Phase Angle", "Нет связи или имеются незавершённые изменения.")
            return
        targets = tuple(select_harmonics(self.filter_parity.currentText()))
        if not targets:
            return
        self.filter_pending_angle_reset = (targets, float(self.filter_bulk_angle.value()))
        self.register_bulk_active = True
        self.filter_harmonic_table.setEnabled(False)
        self._set_register_editors_enabled()
        self.worker.request_register_range_read({"address": 0x2502, "quantity": 104, "purpose": "angle_source_snapshot"})

    def _filter_reset_angles(self):
        if not self._register_connection_ready():
            self.filter_status_label.setText("Для сброса углов требуется подключение.")
            return
        answer = QMessageBox.question(self, "Сброс Phase Angle",
                                      "Записать Phase Angle = 0° для H2–H50? Каждая запись будет проверена обратным чтением.",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.pages.currentIndex() != 5 or not self._register_connection_ready() or self.register_bulk_active or self.register_write_pending:
            self.filter_status_label.setText("Условия изменились; сброс отменён.")
            return
        self.filter_pending_angle_reset = (tuple(FILTER_HARMONICS), 0.0)
        self.register_bulk_active = True
        self._set_register_editors_enabled()
        self.filter_status_label.setText("Ожидаю ближайший опрос для чтения Phase Angle…")
        self.worker.request_register_range_read({"address": 0x2502, "quantity": 104, "purpose": "angle_source_snapshot"})

    def _filter_finish_angle_snapshot(self, request, success, message):
        if not getattr(self, "filter_pending_angle_reset", False):
            return
        targets, target = self.filter_pending_angle_reset
        self.filter_pending_angle_reset = False
        self.filter_harmonic_table.setEnabled(True)
        self.register_bulk_active = False
        self._set_register_editors_enabled()
        if not success or self.pages.currentIndex() != 5 or not self._register_connection_ready():
            self.filter_status_label.setText(message + " Запись углов отменена.")
            return
        try:
            values = request.get("values") or []
            if request.get("address") != 0x2502 or len(values) != 104:
                raise ValueError("Неполное чтение Phase Angle")
            requests = []
            for harmonic in targets:
                record = self._filter_record_for("Phase_Offsets", harmonic)
                address = phase_angle_register(harmonic)
                if not record or int(record["address"], 16) != address:
                    raise ValueError(f"H{harmonic}: неверный адрес")
                offset = address - 0x2502
                actual = struct.unpack(">f", struct.pack(">HH", *values[offset:offset+2]))[0]
                if not math.isfinite(actual) or not -180 <= actual <= 180:
                    raise ValueError(f"H{harmonic}: недостоверный угол")
                if list(values[offset:offset+2]) != list(encode_float32(target)):
                    requests.append({"address": address, "words": encode_float32(target), "record": dict(record), "value": target, "filter_ref": ("angle", harmonic, ""), "priority": "harmonic_table"})
        except (ValueError, TypeError, struct.error) as exc:
            self.filter_status_label.setText(f"Запись углов отменена: {exc}")
            self._log("ERROR", str(exc))
            return
        self._log("INFO", f"Запись углов: проверено {len(targets)}, пропущено {len(targets)-len(requests)}, к записи {len(requests)}")
        if not requests:
            self.filter_status_label.setText("Все выбранные углы уже равны заданному значению; запись не требуется.")
            return
        self.register_bulk_queue = requests
        self.register_bulk_total = len(requests)
        self.register_bulk_completed = 0
        self.register_bulk_active = True
        self._start_deferred_filter_batch(requests)

    def _filter_apply_changes(self):
        if not self._register_connection_ready():
            self.filter_status_label.setText("Нет подключения; запись не отправлена.")
            return
        if self.register_bulk_active or self.register_write_pending:
            self.filter_status_label.setText("Дождитесь завершения текущей операции.")
            return
        proposals = []
        try:
            for harmonic in sorted(self.filter_dirty_rates):
                record = self._filter_record_for("Comp_Degree", harmonic)
                key = self._filter_record_key(record) if record else None
                if not record:
                    raise ValueError(f"H{harmonic}: запись Comp. Rate отсутствует в карте регистров.")
                value = float(self.filter_rows[harmonic][1].text().replace(",", "."))
                if not math.isfinite(value) or not 0 <= value <= 110:
                    raise ValueError(f"H{harmonic}: Comp. Rate должен быть 0–110%.")
                previous = self.register_read_values.get(key)
                if previous is None or abs(value - previous) > 1e-5:
                    proposals.append({"record": record, "value": value, "filter_ref": ("rate", harmonic, ""),
                                      "before": previous})
            for harmonic in sorted(self.filter_dirty_angles):
                record = self._filter_record_for("Phase_Offsets", harmonic)
                key = self._filter_record_key(record) if record else None
                if not record:
                    raise ValueError(f"H{harmonic}: запись Phase Angle отсутствует в карте регистров.")
                value = float(self.filter_rows[harmonic][2].text().replace(",", "."))
                if not math.isfinite(value) or not -180 <= value <= 180:
                    raise ValueError(f"H{harmonic}: Phase Angle должен быть −180…180°.")
                previous = self.register_read_values.get(key)
                if previous is None or abs(value - previous) > 1e-5:
                    proposals.append({"record": record, "value": value, "filter_ref": ("angle", harmonic, ""),
                                      "before": previous})
        except (ValueError, TypeError) as exc:
            self.filter_status_label.setText(str(exc)); return

        for address, value in sorted(getattr(self, "filter_dirty_global_angles", {}).items()):
            record = next((r for r in self.register_records
                           if str(r.get("address", "")).lower() == address.lower()), None)
            key = self._filter_record_key(record) if record else None
            if not record or key not in self.register_read_keys or key not in self.register_read_values:
                self.filter_status_label.setText(f"{address}: сначала прочитайте параметр с прибора.")
                return
            low, high = (-40.0, 40.0) if address.lower() == "0x2500" else (-180.0, 180.0)
            if not math.isfinite(value) or not low <= value <= high:
                self.filter_status_label.setText(f"{address}: значение вне допустимого диапазона.")
                return
            before = self.register_read_values[key]
            if abs(value - before) > 1e-5:
                proposals.append({"record": record, "value": value,
                                  "filter_ref": ("global_angle", address, ""),
                                  "before": before})

        if self.filter_dirty_modes:
            if not getattr(self, "filter_modes_read_complete", False) or len(getattr(self, "filter_mode_masks", {})) != 9:
                self.filter_status_label.setText("MODE: сначала необходимо успешно прочитать все девять блоков FC04.")
                return
            ct_value = self._filter_get_float(0x2022)
            if ct_value is None or abs(ct_value-round(ct_value)) > .01:
                self.filter_status_label.setText("MODE: CT Location должен быть заново прочитан."); return
            ct_code = int(round(ct_value))
            cm_value = self._filter_get_float(0x2020)
            if cm_value is None or abs(cm_value - round(cm_value)) > .01:
                self.filter_status_label.setText("MODE: Compensation Mode не подтверждён; запись заблокирована."); return
            cm_code = int(round(cm_value))
            if ct_code not in (0, 1):
                self.filter_status_label.setText("MODE: неизвестная схема CT Location; запись заблокирована."); return
            mode_blocks: dict[tuple[str, int], dict] = {}
            for h, mode in sorted(self.filter_dirty_modes):
                col = 3 + FILTER_MODES.index(mode)
                checked = self.filter_rows[h][col].checkState() == Qt.CheckState.Checked
                if mode == "mode1" and ct_code != 1:
                    self.filter_status_label.setText("MODE1 разрешён только при CT Location=Load."); return
                if mode == "mode2" and not (ct_code == 0 and cm_code == 1):
                    self.filter_status_label.setText("MODE2 требует CT Location=Supply/Grid и Compensation Mode=Sequential."); return
                if mode in ("mode1", "mode2") and checked:
                    other = "mode2" if mode == "mode1" else "mode1"
                    if self.filter_rows[h][3 + FILTER_MODES.index(other)].checkState() == Qt.CheckState.Checked:
                        self.filter_status_label.setText(f"H{h}: MODE1 и MODE2 нельзя включать одновременно."); return
                address, bit = mode_register(h, mode); base = address - MODE_OFFSETS[mode]
                current_mask = getattr(self, "filter_mode_masks", {}).get((mode, base))
                if current_mask is None:
                    self.filter_status_label.setText(f"Не прочитана маска {mode.upper()} 0x{address:04X}; запись отменена."); return
                group = mode_blocks.setdefault((mode, base), {"mask": current_mask, "pairs": [], "address": address})
                group["pairs"].append((h, mode))
                group["mask"] = (group["mask"] | (1 << bit)) if checked else (group["mask"] & ~(1 << bit))
            for (mode, base), group in mode_blocks.items():
                if group["mask"] == self.filter_mode_masks.get((mode, base)):
                    continue
                address = base + MODE_OFFSETS[mode]
                mask_record = {"sheet": "Harmonic_Modes", "address": f"0x{address:04X}",
                               "name": f"{mode.upper()} bitmap", "bytes": "4",
                               "data_type": "Float32 numeric bit mask", "unit": "", "access": "R/W"}
                proposals.append({"record": mask_record, "value": group["mask"],
                                  "filter_ref": ("mode_block", (mode, tuple(group["pairs"])), mode),
                                  "before": group["mask"]})
        if not proposals:
            self.filter_status_label.setText("Нет изменений для записи."); return

        # Refetch the full map on the same Modbus thread before showing the
        # write confirmation. This refreshes CT/Comp. Mode and every bitmap
        # immediately before writes, then the validated proposals are replayed.
        self.filter_pending_proposals = proposals
        if self._filter_register_cache_fresh() or not self.filter_dirty_modes:
            self.filter_status_label.setText(
                f"Полное сканирование пропущено; готовлю {len(proposals)} адресных записей FC16 с обратной проверкой…"
            )
            self._filter_start_proposals_after_scan()
        else:
            self.filter_status_label.setText(
                "Для MODE требуется актуальная CT Location и маска; обновляю карту перед записью…"
            )
            self.request_register_scan()

    def _filter_start_proposals_after_scan(self):
        proposals = getattr(self, "filter_pending_proposals", None)
        if not proposals:
            return
        self.filter_pending_proposals = None
        auto_write = bool(getattr(self, "filter_auto_write_pending", False))
        self.filter_auto_write_pending = False
        requests = []
        preview_lines = []
        for proposal in proposals:
            record = proposal["record"]; ref = proposal["filter_ref"]
            kind, harmonic, phase = ref
            address = int(str(record["address"]), 16)
            key = self._filter_record_key(record)
            before = self.register_read_values.get(key)
            if kind in ("rate", "angle") and before is None:
                before_text = "неизвестно (без предварительного чтения)"
            else:
                before_text = f"{before:.2f}" if isinstance(before, (int, float)) else str(before)
            if kind == "mode_block":
                ct_value = self._filter_get_float(0x2022)
                if ct_value is None or abs(ct_value - round(ct_value)) > .01 or int(round(ct_value)) not in (0, 1):
                    self.filter_status_label.setText("CT Location не подтверждён или имеет неподдерживаемое значение; запись MODE отменена."); return
                mode, pairs = harmonic
                if mode == "mode1" and abs(ct_value - 1) > .01:
                    self.filter_status_label.setText("CT Location изменился: MODE1 запись отменена."); return
                if mode == "mode2" and abs(ct_value) > .01:
                    self.filter_status_label.setText("CT Location изменился: MODE2 запись отменена."); return
                base = address - MODE_OFFSETS[mode]
                current_mask = getattr(self, "filter_mode_masks", {}).get((mode, base))
                if current_mask is None:
                    self.filter_status_label.setText("Исходную маску MODE повторно прочитать не удалось; запись отменена."); return
                value_mask = current_mask
                for h, _mode in pairs:
                    bit = mode_register(h, mode)[1]
                    checked = self.filter_rows[h][3 + FILTER_MODES.index(mode)].checkState() == Qt.CheckState.Checked
                    value_mask = (value_mask | (1 << bit)) if checked else (value_mask & ~(1 << bit))
                value = int(value_mask)
                if value == current_mask:
                    for h, _ in pairs: self.filter_dirty_modes.discard((h, mode))
                    continue
                before_text = str(current_mask)
            else:
                value = float(proposal["value"])
            words = encode_mode_mask(value) if kind == "mode_block" else encode_float32(value)
            request = {"address": address, "words": words, "record": dict(record), "value": value,
                       "filter_ref": ref, "before": before_text,
                       "priority": "harmonic_table" if kind in ("rate", "angle", "mode_block") else None}
            if kind == "mode_block":
                mode_key, pairs = harmonic
                changes = []
                for changed_h, _changed_mode in pairs:
                    _reg, changed_bit = mode_register(changed_h, mode_key)
                    checked_now = self.filter_rows[changed_h][3 + FILTER_MODES.index(mode_key)].checkState() == Qt.CheckState.Checked
                    changes.append((changed_bit, checked_now))
                request["mode_changes"] = changes
            requests.append(request)
            preview_lines.append(f"{record.get('name', f'H{harmonic} {phase}')}: {before_text} → {value:g}")
        if not requests:
            self.filter_status_label.setText("Значения уже совпадают с устройством."); return
        if len(requests) > 1:
            preview_lines = preview_lines[:25] + ([f"… ещё {len(requests)-25} параметров" ] if len(requests) > 25 else [])
        if not auto_write:
            answer = QMessageBox.question(self, "Подтверждение записи",
                                          f"Будут записаны {len(requests)} параметров. Каждая операция проверяется обратным чтением.\\n\\n"+
                                          "\\n".join(preview_lines)+"\\n\\nПродолжить?",
                                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                          QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                self.filter_status_label.setText("Запись отменена пользователем."); return
        if all((r.get("filter_ref") or (None,))[0] == "mode_block" for r in requests):
            self._start_deferred_filter_batch(requests)
            return
        self.register_bulk_queue = requests
        self.register_bulk_active = True
        self.register_bulk_total = len(requests); self.register_bulk_completed = 0
        self.filter_status_label.setText(f"Запись 0/{len(requests)}…")
        self._set_register_editors_enabled()
        self._send_next_profile_write()

    def _profile_records_by_key(self) -> dict[tuple[str, str], dict]:
        return {(str(record.get("sheet", "")), str(record.get("address", ""))): record
                for record in self.register_records if "W" in str(record.get("access", "")).upper()}

    def _filter_profile_mode_allowed(self, address: int, mask: int, ct_value, cm_value) -> bool:
        if address not in (0x3200, 0x3202, 0x3204, 0x3206, 0x3208, 0x320A):
            return False
        if mask == 0:
            return True
        if ct_value is None or cm_value is None:
            return False
        if address < 0x3206:
            return abs(ct_value - 1) < .01
        return abs(ct_value) < .01 and abs(cm_value - 1) < .01

    def _choose_profile_scope(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Загрузка проекта")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Выберите, какие настройки необходимо загрузить:"))
        parameters = QCheckBox("Параметры")
        filters = QCheckBox("Настройки фильтра")
        layout.addWidget(parameters)
        layout.addWidget(filters)
        layout.addWidget(QLabel("MODE3 и MODE3 Auto не загружаются."))
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("Отмена")
        load = QPushButton("Загрузить")
        load.setEnabled(False)
        for check in (parameters, filters):
            check.toggled.connect(lambda *_: load.setEnabled(parameters.isChecked() or filters.isChecked()))
        cancel.clicked.connect(dialog.reject)
        load.clicked.connect(dialog.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(load)
        layout.addLayout(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return set()
        return {key for key, check in (("parameters", parameters), ("filter", filters)) if check.isChecked()}

    def _csv_filter_records(self):
        return {key: record for key, record in self._profile_records_by_key().items()
                if (key[0] == "Harmonic_Modes" or
                    (key[0] in ("Comp_Degree", "Phase_Offsets") and
                     (self._filter_harmonic_from_record(record) is not None or
                      key[1].lower() in ("0x2500", "0x250e", "0x2510", "0x2512"))))}

    def export_filter_csv(self):
        if not self._register_connection_ready() or self.register_write_pending or self.register_bulk_active:
            QMessageBox.warning(self, "Экспорт CSV", "Подключитесь к фильтру и дождитесь завершения записи.")
            return
        if getattr(self, '_csv_export_pending', False):
            return
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт настроек фильтра", "Sinexcel_AHF_filter.csv", "CSV (*.csv)")
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        self._csv_export_pending = True
        self.filter_csv_button.setEnabled(False)
        self.filter_csv_button.setText("Чтение настроек…")
        self.worker.request_csv_export(dict(path=path, records=list(self._csv_filter_records().values())))

    def _csv_export_received(self, result):
        self._csv_export_pending = False
        self.filter_csv_button.setText("Экспорт настроек CSV")
        self._set_register_editors_enabled()
        if 'error' in result:
            QMessageBox.warning(self, "Экспорт CSV", result['error'])
            return
        parameters, missing = [], []
        values = result['values']
        for record in result['request']['records']:
            address = int(record['address'], 16)
            kind, _, _ = self._register_write_editor_kind(record)
            words = [values.get(f"FC04:{address+i:04X}") for i in range(2)]
            try:
                if not kind or any(w is None for w in words):
                    raise ValueError("Нет данных")
                value = decode_mode_mask(words) if kind == "mode_mask" else struct.unpack(">f", struct.pack(">HH", *words))[0]
                if value is None or not math.isfinite(value):
                    raise ValueError("Недостоверное значение")
                parameters.append(dict(sheet=record['sheet'], address=record['address'], name=record.get('name', ''), value=value))
            except (ValueError, TypeError, struct.error, OverflowError):
                missing.append(record.get('name', record['address']))
        if missing or not parameters:
            QMessageBox.warning(self, "Экспорт CSV", "Не удалось прочитать все настройки. Файл не сохранён.\n" + ", ".join(missing[:5]))
            return
        path = result['request']['path']
        try:
            write_csv(path, dict(parameters=parameters, saved_at=datetime.now().astimezone().isoformat(timespec="seconds")))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Экспорт CSV", str(exc)); return
        QMessageBox.information(self, "Экспорт CSV", f"Сохранено параметров: {len(parameters)}\n{path}")

    def save_parameter_profile(self):
        if not self._register_connection_ready():
            self.profile_status.setText("Подключитесь и прочитайте параметры с прибора перед сохранением.")
            return
        parameters = []
        for key, record in self._profile_records_by_key().items():
            if key not in self.register_read_keys or key not in self.register_read_values:
                continue
            kind, _spec, _reason = self._register_write_editor_kind(record)
            if kind:
                stored_value = self.register_read_values[key]
                if kind == "mode_mask":
                    stored_value = int(stored_value)
                parameters.append({"sheet": key[0], "address": key[1], "name": record.get("name", ""),
                                   "value": stored_value})
        if not parameters:
            self.profile_status.setText("Нет поддерживаемых параметров, успешно прочитанных с прибора.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить настройки фильтра", "Sinexcel_AHF_settings.json", "JSON (*.json)"
        )
        if not path:
            return
        profile = {"format": "sinexcel-ahf-parameter-profile", "schema_version": 1,
                   "saved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                   "parameters": parameters}
        try:
            Path(path).write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            self.profile_status.setText(f"Не удалось сохранить файл: {exc}")
            return
        self.profile_status.setText(f"Сохранено прочитанных параметров: {len(parameters)} · {path}")

    def load_parameter_profile(self):
        if not self._register_connection_ready():
            self.profile_status.setText("Подключитесь и прочитайте параметры с прибора перед загрузкой.")
            return
        if self.register_write_pending or self.register_bulk_active:
            self.profile_status.setText("Дождитесь завершения текущей записи.")
            return
        scopes = self._choose_profile_scope()
        if not scopes:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Загрузить настройки фильтра", "", "Настройки (*.json *.csv);;JSON (*.json);;CSV (*.csv);;Все файлы (*)")
        if not path:
            return
        try:
            if Path(path).stat().st_size > 1_000_000:
                raise ValueError("Файл профиля превышает 1 МБ.")
            is_csv = Path(path).suffix.lower() == ".csv"
            profile = read_csv(path) if is_csv else json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError, csv.Error, OverflowError) as exc:
            self.profile_status.setText(f"Не удалось прочитать профиль: {exc}")
            return
        if (not isinstance(profile, dict) or profile.get("format") != "sinexcel-ahf-parameter-profile"
                or profile.get("schema_version") != 1 or not isinstance(profile.get("parameters"), list)):
            self.profile_status.setText("Формат файла не распознан как профиль настроек Sinexcel AHF.")
            return
        map_records = self._csv_filter_records() if is_csv else self._profile_records_by_key()
        requests: list[dict] = []
        errors: list[str] = []
        seen: set[tuple[str, str]] = set()
        for entry in profile["parameters"]:
            if not isinstance(entry, dict):
                errors.append("Запись параметра имеет неверный формат.")
                continue
            key = (str(entry.get("sheet", "")), str(entry.get("address", "")))
            record = map_records.get(key)
            if record is None:
                errors.append(f"Неизвестный адрес {key[1] or '—'}.")
                continue
            if profile_scope(record) not in scopes:
                continue
            if key in seen:
                errors.append(f"Адрес {key[1]} повторяется в файле.")
                continue
            seen.add(key)
            if key not in self.register_read_keys or key not in self.register_read_values:
                errors.append(f"{record.get('name')}: параметр не был прочитан с прибора.")
                continue
            kind, spec, reason = self._register_write_editor_kind(record)
            if kind is None:
                errors.append(f"{record.get('name')}: {reason}")
                continue
            raw = entry.get("value")
            if isinstance(raw, bool) or not isinstance(raw, (int, float)):
                errors.append(f"{record.get('name')}: значение должно быть конечным числом.")
                continue
            if kind == "mode_mask":
                if isinstance(raw, bool) or not isinstance(raw, int):
                    errors.append(f"{record.get('name')}: маска MODE в профиле должна быть целым UInt32.")
                    continue
                value = int(raw)
                valid = 0 <= value <= 0xFFFFFFFF
            else:
                try:
                    value = float(raw)
                except (OverflowError, ValueError):
                    errors.append(f"{record.get('name')}: значение не представимо как число.")
                    continue
                if not math.isfinite(value):
                    errors.append(f"{record.get('name')}: значение должно быть конечным числом.")
                    continue
                if kind == "choice":
                    valid = any(abs(value - float(code)) < 1e-6 for code, _caption in spec)
                else:
                    valid = spec[0] <= value <= spec[1]
            if not valid:
                errors.append(f"{record.get('name')}: значение {value} вне вариантов/диапазона карты.")
                continue
            try:
                words = encode_mode_mask(value) if kind == "mode_mask" else list(struct.unpack(">HH", struct.pack(">f", value)))
            except (OverflowError, struct.error, ValueError):
                errors.append(f"{record.get('name')}: значение нельзя закодировать в регистры.")
                continue
            if abs(self.register_read_values[key] - value) >= 1e-6:
                requests.append({"address": int(str(record["address"]), 16), "words": words,
                                 "record": dict(record), "value": value, "profile_load": True})
        ct = self._filter_get_float(0x2022)
        cm = self._filter_get_float(0x2020)
        for request in requests:
            if request["address"] == 0x2022:
                ct = request["value"]
            elif request["address"] == 0x2020:
                cm = request["value"]
        for request in requests:
            if request["record"].get("sheet") == "Harmonic_Modes" and not self._filter_profile_mode_allowed(request["address"], request["value"], ct, cm):
                errors.append(f"{request['record'].get('name')}: MODE несовместим с выбранной схемой ТТ / режимом компенсации.")
        # Apply parameters first, then clear opposite masks before enabling modes.
        requests.sort(key=lambda r: (profile_scope(r["record"]) == "filter", r["record"].get("sheet") == "Harmonic_Modes", bool(r["value"]) if r["record"].get("sheet") == "Harmonic_Modes" else False))
        if is_csv and not errors:
            masks = {}
            for key, record in map_records.items():
                if key[0] == "Harmonic_Modes" and profile_scope(record) == "filter":
                    if key not in self.register_read_keys or key not in self.register_read_values:
                        errors.append("Сначала прочитайте все маски MODE."); break
                    masks[int(key[1], 16)] = int(self.register_read_values[key])
            for request in requests:
                address = request["address"]
                if address in masks:
                    if address in (0x3204, 0x320A, 0x3210) and (masks[address] ^ int(request["value"])) & ~7:
                        errors.append("CSV изменяет MODE гармоник выше H50; загрузка запрещена.")
                    masks[address] = int(request["value"])
            if len(masks) == 6 and any(masks[b] & masks[b+6] for b in (0x3200, 0x3202, 0x3204)):
                errors.append("CSV приводит к одновременному MODE1 и MODE2.")
        if errors:
            self.profile_status.setText("Загрузка отменена: " + " · ".join(errors[:4]))
            return
        if not requests:
            self.profile_status.setText("Параметры уже совпадают с файлом; записывать нечего.")
            return
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Question)
        dialog.setWindowTitle("Подтверждение загрузки параметров")
        dialog.setText(f"Будет изменено параметров: {len(requests)}.\n\nПродолжить загрузку?")
        dialog.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        dialog.button(QMessageBox.StandardButton.Yes).setText("Да")
        dialog.button(QMessageBox.StandardButton.No).setText("Нет")
        dialog.setDefaultButton(QMessageBox.StandardButton.No)
        answer = dialog.exec()
        if answer != QMessageBox.StandardButton.Yes:
            self.profile_status.setText("Загрузка отменена; прибор не изменялся.")
            return
        if not self._register_connection_ready() or self.register_write_pending or self.register_bulk_active or self.mode3_auto_busy is not None:
            self.profile_status.setText("Условия изменились; загрузка отменена.")
            return
        self.register_bulk_queue = requests
        self.register_bulk_total = len(requests)
        self.register_bulk_completed = 0
        self.register_bulk_active = True
        self.profile_status.setText(f"Запись профиля: 0 из {self.register_bulk_total} подтверждено.")
        self._set_register_editors_enabled()
        self._send_next_profile_write()

    def _send_next_profile_write(self):
        if not self.register_bulk_queue:
            self.register_bulk_active = False
            self._set_register_editors_enabled()
            return
        if not self._register_connection_ready():
            remaining = len(self.register_bulk_queue)
            self.register_bulk_queue.clear()
            self.register_bulk_active = False
            self.profile_status.setText(f"Соединение потеряно; остановлено, осталось {remaining} параметров.")
            self._set_register_editors_enabled()
            return
        request = self.register_bulk_queue.pop(0)
        self.register_write_pending = True
        index = self.register_bulk_total - len(self.register_bulk_queue)
        self.profile_status.setText(f"Запись {index}/{self.register_bulk_total}: {request['record'].get('name')}…")
        self._set_register_editors_enabled()
        self.worker.request_register_write(request)

    def _alarm_journal(self) -> QWidget:
        w, layout = self._page("Журнал аварий", "Состояние аварийных сигналов и изменения, полученные по FC02")
        self.alarm_summary = QLabel("Нет связи с фильтром · данные аварий не получены")
        self.alarm_summary.setStyleSheet("color:#f4bd4f;background:#302a20;border:1px solid #65512d;padding:10px 12px;border-radius:6px;font-weight:600")
        layout.addWidget(self.alarm_summary)
        box, col = panel("Активные аварии")
        self.active_alarm_table = CopyableTableWidget(0, 2)
        self.active_alarm_table.setHorizontalHeaderLabels(["Сигнал", "Состояние"])
        col.addWidget(self.active_alarm_table)
        layout.addWidget(box)
        history, history_col = panel("История изменений за текущий запуск")
        self.alarm_history_table = CopyableTableWidget(0, 3)
        self.alarm_history_table.setHorizontalHeaderLabels(["Время", "Авария", "Изменение"])
        history_col.addWidget(self.alarm_history_table)
        history_col.addWidget(self._engineering_only(label("История формируется по изменениям аварийных битов FC02; при потере связи сигналы не считаются сброшенными.")))
        layout.addWidget(history); layout.addStretch()
        return w

    def _diagnostics_page(self) -> QWidget:
        w, layout = self._page(
            "Проверка",
            "Самодиагностика связи и измерений AHF · только чтение, без изменения настроек фильтра",
        )

        actions = QHBoxLayout()
        refresh_button = QPushButton("Обновить результаты")
        refresh_button.clicked.connect(self._refresh_diagnostics)
        actions.addWidget(refresh_button)
        update_button = QPushButton("Проверить обновления")
        update_button.clicked.connect(self._program_update)
        actions.addWidget(update_button)
        connection_button = QPushButton("Настройки подключения")
        connection_button.clicked.connect(lambda: self._show_page(8))
        actions.addWidget(connection_button)
        actions.addStretch(1)
        layout.addLayout(actions)

        self.diagnostics_summary = QLabel("Проверка ещё не выполнялась")
        self.diagnostics_summary.setWordWrap(True)
        self.diagnostics_summary.setStyleSheet(
            "color:#8fc7ff;background:#192638;border:1px solid #35475e;"
            "padding:11px 13px;border-radius:7px;font-weight:600"
        )
        layout.addWidget(self.diagnostics_summary)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        self.diagnostics_items = {}
        cards = (
            ("connection", "Modbus TCP"),
            ("analog", "Аналоговые регистры"),
            ("alarms", "Аварийные сигналы FC02"),
            ("electrical", "Напряжение и частота сети"),
            ("cosphi", "COS PHI со стороны сети"),
            ("harmonics", "THDi · Grid / Load"),
        )
        for index, (key, title) in enumerate(cards):
            box, column = panel(title)
            status = QLabel("ОЖИДАНИЕ")
            status.setStyleSheet("font-size:16px;font-weight:700;color:#8fc7ff")
            detail = label("Проверка не выполнялась")
            detail.setWordWrap(True)
            column.addWidget(status)
            column.addWidget(detail)
            grid.addWidget(box, index // 3, index % 3)
            self.diagnostics_items[key] = (status, detail)
        for column in range(3):
            grid.setColumnStretch(column, 1)
        layout.addLayout(grid)

        self.diagnostics_version_label = label(
            f"Версия программы: {APP_VERSION} · обновления доступны через публичный GitHub Releases"
        )
        self.diagnostics_version_label.setWordWrap(True)
        layout.addWidget(self.diagnostics_version_label)
        self.diagnostics_updated_label = label("Последняя проверка: —")
        layout.addWidget(self.diagnostics_updated_label)
        layout.addStretch(1)

        self.diagnostics_timer = QTimer(self)
        self.diagnostics_timer.setInterval(1000)
        self.diagnostics_timer.timeout.connect(self._refresh_diagnostics)
        return w

    def _set_diagnostic_item(self, key: str, status: str, detail: str, level: str = "info"):
        colors = {
            "ok": "#50d69a",
            "warning": "#f4bd4f",
            "error": "#ff8177",
            "info": "#8fc7ff",
        }
        status_label, detail_label = self.diagnostics_items[key]
        status_label.setText(status)
        status_label.setStyleSheet(
            f"font-size:16px;font-weight:700;color:{colors.get(level, colors['info'])}"
        )
        detail_label.setText(detail)

    def _refresh_diagnostics(self):
        if not hasattr(self, "diagnostics_items"):
            return

        results = []
        state = getattr(self, "_connection_state", "disconnected")
        worker_running = bool(self.worker and self.worker.isRunning())
        if state == "connected" and worker_running:
            self._set_diagnostic_item(
                "connection", "ПОДКЛЮЧЕНО",
                f"Фильтр отвечает по Modbus TCP · {self.host.text().strip()}:{self.port.value()} · Unit ID {self.unit.value()}",
                "ok",
            )
            results.append("ok")
        elif state == "connecting":
            self._set_diagnostic_item(
                "connection", "ПОДКЛЮЧЕНИЕ",
                "Ожидание ответа активного фильтра.", "warning"
            )
            results.append("warning")
        else:
            self._set_diagnostic_item(
                "connection", "НЕТ СВЯЗИ",
                "Подключите фильтр на вкладке «Подключение», чтобы выполнить проверку данных.",
                "error",
            )
            results.append("error")

        regs = self.latest_analog_registers
        sample_time = getattr(self, "_last_analog_sample_time", None)
        if regs is None or sample_time is None:
            level = "warning" if worker_running else "info"
            self._set_diagnostic_item(
                "analog", "НЕТ ДАННЫХ",
                "Аналоговые регистры ещё не получены. Проверьте соединение и ответ FC04.",
                level,
            )
            results.append(level)
        else:
            age = max(0.0, time.monotonic() - sample_time)
            interval = self.interval.value() if hasattr(self, "interval") else 2.0
            freshness_limit = max(10.0, float(interval) * 3.0)
            fresh = age <= freshness_limit
            self._set_diagnostic_item(
                "analog", "ДАННЫЕ АКТУАЛЬНЫ" if fresh else "ДАННЫЕ УСТАРЕЛИ",
                f"Получено слов регистров: {len(regs)} · последнее чтение {age:.1f} с назад "
                f"(порог актуальности {freshness_limit:.0f} с).",
                "ok" if fresh else "warning",
            )
            results.append("ok" if fresh else "warning")

        if self.last_alarm_states is None:
            level = "warning" if worker_running else "info"
            self._set_diagnostic_item(
                "alarms", "НЕТ ПОДТВЕРЖДЕНИЯ",
                "Статусные биты FC02 ещё не получены.", level
            )
            results.append(level)
        else:
            active_count = len(getattr(self, "active_alarm_bits", set()))
            if active_count:
                self._set_diagnostic_item(
                    "alarms", f"АКТИВНЫХ АВАРИЙ: {active_count}",
                    "Смотрите вкладку «Журнал аварий» для расшифровки сигналов.",
                    "error",
                )
                results.append("error")
            else:
                self._set_diagnostic_item(
                    "alarms", "АКТИВНЫХ АВАРИЙ НЕТ",
                    "Последнее чтение FC02 получено; активные аварийные биты не обнаружены.",
                    "ok",
                )
                results.append("ok")

        if regs is None:
            for key, status, detail in (
                ("electrical", "НЕТ ДАННЫХ", "Напряжения и частота будут проверены после получения аналоговых регистров."),
                ("cosphi", "НЕТ ДАННЫХ", "COS PHI сети будет проверен после получения регистров 0x0046, 0x0048 и 0x004A."),
                ("harmonics", "НЕТ ДАННЫХ", "THDi Grid и THDi Load будут показаны после получения аналоговых регистров."),
            ):
                self._set_diagnostic_item(key, status, detail, "info")
                results.append("info")
        else:
            voltages = [self._float32(regs, address) for address in VOLTAGE_RMS_REGISTERS]
            frequencies = [self._float32(regs, address) for address in GRID_FREQUENCY_REGISTERS]
            voltage_valid = [value is not None and 0.0 < value <= 1000.0 for value in voltages]
            frequency_valid = [value is not None and 45.0 <= value <= 65.0 for value in frequencies]
            voltage_text = " · ".join(
                f"L{index + 1}: {self._fmt(value, ' V', 1)}" for index, value in enumerate(voltages)
            )
            frequency_text = " · ".join(
                f"L{index + 1}: {self._fmt(value, ' Hz', 2)}" for index, value in enumerate(frequencies)
            )
            electrical_ok = all(voltage_valid) and all(frequency_valid)
            self._set_diagnostic_item(
                "electrical",
                "ЗНАЧЕНИЯ В ДИАПАЗОНЕ" if electrical_ok else "ПРОВЕРЬТЕ ИЗМЕРЕНИЯ",
                f"{voltage_text}\n{frequency_text}\n"
                "Ориентировочный диапазон проверки: U 0–1000 V, f 45–65 Hz. Это не оценка соответствия ГОСТ.",
                "ok" if electrical_ok else "warning",
            )
            results.append("ok" if electrical_ok else "warning")

            power_factors = [self._float32(regs, address) for address in (0x0046, 0x0048, 0x004A)]
            pf_valid = [value is not None and -1.05 <= value <= 1.05 for value in power_factors]
            pf_text = " · ".join(
                f"L{index + 1}: {self._fmt(value, '', 3)}"
                for index, value in enumerate(power_factors)
            )
            self._set_diagnostic_item(
                "cosphi",
                "ДАННЫЕ ПОЛУЧЕНЫ" if all(pf_valid) else "ПРОВЕРЬТЕ РЕГИСТРЫ COS PHI",
                f"{pf_text}\nИсточник: Grid COS PHI, 0x0046 / 0x0048 / 0x004A.",
                "ok" if all(pf_valid) else "warning",
            )
            results.append("ok" if all(pf_valid) else "warning")

            grid_thdi = [self._float32(regs, address) for address in (0x002E, 0x0030, 0x0032)]
            load_thdi = [self._float32(regs, address) for address in (0x0006, 0x0008, 0x000A)]
            thdi_valid = all(value is not None and value >= 0 for value in grid_thdi + load_thdi)
            grid_text = " / ".join(self._fmt(value, " %", 2) for value in grid_thdi)
            load_text = " / ".join(self._fmt(value, " %", 2) for value in load_thdi)
            self._set_diagnostic_item(
                "harmonics",
                "ДАННЫЕ ПОЛУЧЕНЫ" if thdi_valid else "НЕПОЛНЫЕ ДАННЫЕ",
                f"Grid L1/L2/L3: {grid_text}\nLoad L1/L2/L3: {load_text}\n"
                "Показатели приведены для контроля чтения; нормативная оценка здесь не выполняется.",
                "ok" if thdi_valid else "warning",
            )
            results.append("ok" if thdi_valid else "warning")

        errors = results.count("error")
        warnings = results.count("warning")
        if errors:
            summary = f"Проверка завершена: ошибок — {errors}, предупреждений — {warnings}. Проверьте связь и активные аварии."
            summary_color = "#ff8177"
        elif warnings:
            summary = f"Проверка завершена: предупреждений — {warnings}. Некоторые данные отсутствуют или требуют внимания."
            summary_color = "#f4bd4f"
        elif regs is not None:
            summary = "Основные проверки пройдены. Значения получены; это не заменяет проверку защит и соответствия нормативам."
            summary_color = "#50d69a"
        else:
            summary = "Ожидание данных. Подключите активный фильтр для полной проверки."
            summary_color = "#8fc7ff"

        self.diagnostics_summary.setText(summary)
        self.diagnostics_summary.setStyleSheet(
            f"color:{summary_color};background:#192638;border:1px solid #35475e;"
            "padding:11px 13px;border-radius:7px;font-weight:600"
        )
        self.diagnostics_version_label.setText(
            f"Версия программы: {APP_VERSION} · для проверки публичного релиза нажмите «Проверить обновления»."
        )
        self.diagnostics_updated_label.setText(
            "Последняя проверка: " + datetime.now().strftime("%d.%m.%Y %H:%M:%S")
        )

    def _connection(self) -> QWidget:
        w, layout = self._page("Подключение", "Настройки сетевого соединения с активным фильтром")
        box, col = panel("Modbus TCP client"); box.setMaximumWidth(760)
        form = QFormLayout(); form.setVerticalSpacing(13); form.setHorizontalSpacing(22)
        self.host = QLineEdit(self.settings.value("host", "192.168.1.63"))
        self.port = QSpinBox(); self.port.setRange(1, 65535); self.port.setValue(int(self.settings.value("port", 502)))
        self.unit = QSpinBox(); self.unit.setRange(1, 247); self.unit.setValue(int(self.settings.value("unit", 1)))
        self.timeout = QDoubleSpinBox(); self.timeout.setRange(.2, 30); self.timeout.setSingleStep(.2); self.timeout.setValue(float(self.settings.value("timeout", 2.0))); self.timeout.setSuffix(" с")
        self.interval = QDoubleSpinBox(); self.interval.setRange(.5, 60); self.interval.setSingleStep(.5); self.interval.setDecimals(2); self.interval.setValue(float(self.settings.value("interval", 2.0))); self.interval.setSuffix(" с"); self.interval.setKeyboardTracking(False); self.interval.setToolTip("Общий период: Состояние, Фазор сети, Измерения, Гармоники"); self.interval.valueChanged.connect(self._general_interval_changed)
        self.retries = QSpinBox(); self.retries.setRange(0, 10); self.retries.setValue(int(self.settings.value("retries", 2)))
        self.word_order = QComboBox(); self.word_order.addItems(["Big-endian (по карте)"])
        form.addRow("IP-адрес фильтра", self.host); form.addRow("TCP-порт", self.port); form.addRow("Unit ID", self.unit)
        form.addRow("Тайм-аут", self.timeout); form.addRow("Период опроса", self.interval)
        form.addRow("Количество повторов", self.retries); form.addRow("Порядок слов FLOAT32", self.word_order)
        col.addLayout(form)
        actions = QHBoxLayout(); self.connect_button = QPushButton("Проверить подключение")
        self.connect_button.setObjectName("primary"); self.connect_button.clicked.connect(self.toggle_connection)
        self.connection_status = label("Опрос читает FC02 (75 бит), аналоговые регистры 0x0000–0x0087 и CT location 0x2022. Настройки изменяются на вкладке «Параметры».")
        self.connection_status.setWordWrap(True)
        actions.addWidget(self.connect_button); actions.addWidget(self.connection_status, 1); col.addLayout(actions)
        interval_row = QHBoxLayout()
        interval_button = QPushButton("Интервалы обновления…")
        interval_button.clicked.connect(self._show_poll_intervals)
        interval_row.addWidget(interval_button)
        self.enter_engineering_button = QPushButton("Режим инженера")
        self.enter_engineering_button.clicked.connect(self._request_engineering)
        interval_row.addWidget(self.enter_engineering_button)
        exit_engineering_button = QPushButton("Выйти из режима инженера")
        exit_engineering_button.clicked.connect(self._disable_engineering)
        interval_row.addWidget(self._engineering_only(exit_engineering_button))
        reset_button = QPushButton("Сброс настроек программы")
        reset_button.clicked.connect(self._reset_program_settings)
        maintenance_row = QHBoxLayout()
        maintenance_row.addWidget(self._engineering_only(reset_button))
        interval_row.addStretch(1)
        update_button = QPushButton("Проверить обновления")
        update_button.clicked.connect(self._program_update)
        maintenance_row.addWidget(update_button)
        self.update_status = label(f"Версия {APP_VERSION}")
        maintenance_row.addWidget(self.update_status, 1)
        maintenance_row.addStretch(1)
        col.addLayout(interval_row)
        col.addLayout(maintenance_row)
        diagnostic_row = QHBoxLayout()
        self.diagnostic_button = QPushButton("Запись данных для автонастройки / Record tuning data")
        self.diagnostic_button.clicked.connect(self._start_diagnostic_capture)
        diagnostic_row.addWidget(self._engineering_only(self.diagnostic_button))
        self.diagnostic_label = label("")
        diagnostic_row.addWidget(self._engineering_only(self.diagnostic_label), 1)
        col.addLayout(diagnostic_row)
        layout.addWidget(box); layout.addStretch(); return w

    def _reset_program_settings(self):
        if not self._poll_intervals_unlocked:
            return
        if self.worker and self.worker.isRunning():
            QMessageBox.warning(self, "Сброс настроек программы",
                                "Сначала отключите связь с фильтром и дождитесь завершения опроса.")
            return
        answer = QMessageBox.question(
            self, "Сброс настроек программы",
            "Восстановить все локальные настройки программы по умолчанию?\n"
            "Настройки активного фильтра и экспортированные файлы не изменятся.\n"
            "Программа закроется. Запустите её повторно.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        stores = (self.settings, QSettings("SiluminVostok", "AHFControl"))
        for store in stores:
            store.clear()
            store.sync()
        if any(store.status() != QSettings.Status.NoError for store in stores):
            QMessageBox.warning(self, "Сброс настроек программы",
                                "Не удалось полностью сбросить настройки. Проверьте права доступа.")
            return
        self._skip_settings_save = True
        self.close()

    def _start_diagnostic_capture(self):
        if not self._poll_intervals_unlocked or not self.worker or not self.worker.isRunning():
            QMessageBox.warning(self, "Diagnostic capture", "Подключите фильтр / Connect the filter first")
            return
        if self.worker.diagnostic is not None and not self.worker.diagnostic.closed:
            QMessageBox.information(self, "Diagnostic capture", "Запись уже активна / Capture already active")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт записи / Export capture", f"AHF_tuning_{datetime.now():%Y%m%d_%H%M%S}.csv", "CSV (*.csv)")
        if not path: return
        from services.diagnostic_recorder import DiagnosticRecorder
        try:
            self.worker.diagnostic = DiagnosticRecorder(path)
        except OSError as exc:
            QMessageBox.warning(self, "Diagnostic capture", str(exc)); return
        self.diagnostic_label.setText("Ожидание запуска / Waiting for OFF → ON")
        self.worker._work_available.set()

    def _change_register_language(self, language):
        self._register_language = language
        self.settings.setValue("ui/register_language", language)
        self._apply_register_language()

    def _apply_register_language(self):
        ru = self._register_language == "ru"
        self.register_language_button.setText("RU → EN" if ru else "EN → RU")
        self.register_language_button.setToolTip("Текущий язык: Русский. Переключить на English" if ru else "Current language: English. Switch to Русский")
        headers_en = ["Parameter / category", "Function", "HEX address", "Bytes", "Data type", "Current value", "Access", "New value", "Range and notes"]
        for index, title in enumerate(self._register_headers):
            self.register_tree.headerItem().setText(index, title if ru else headers_en[index])
        root_en = {"РЕГИСТРЫ ДЛЯ ЧТЕНИЯ": "READ REGISTERS", "РЕГИСТРЫ ДЛЯ ЗАПИСИ": "WRITE REGISTERS"}
        for item, russian in self._register_roots:
            item.setText(0, russian if ru else root_en[russian])
        category_en = {
            "Статус и аварии": "Status and faults",
            "Аналоговые измерения": "Analog measurements",
            "Осциллограммы и гистограмма": "Waveforms and histogram",
            "Информация о приборе и мониторе": "Device and monitor information",
            "Основные настройки": "Basic settings",
            "Фазовые углы": "Phase angles",
            "Степень компенсации гармоник": "Harmonic compensation degree",
            "Команды и калибровки": "Commands and calibration",
            "Режимы компенсации гармоник": "Harmonic compensation modes",
            "Прочие области": "Other areas",
        }
        for item, public_name, engineering_name in self._register_category_labels:
            source = engineering_name if self._poll_intervals_unlocked else public_name
            if ru:
                rendered = source
            else:
                rendered = source
                for russian, english in category_en.items():
                    rendered = rendered.replace(russian, english)
                rendered = rendered.replace(" записей", " records").replace(" · 0x", " · 0x")
                rendered = rendered.replace(" (FC", " (FC")
            item.setText(0, rendered)
        status_en = {"Ожидание чтения": "Waiting to read", "Нет формата данных": "No data format",
                     "Не прочитано": "Not read", "Ожидание": "Waiting", "Недоступно": "Unavailable"}
        for item, record in self.register_value_items:
            item.setText(0, name_ru(record["name"]) if ru else record["name"])
            detail = " · ".join(x for x in (record["unit"], record["range"], record["note"]) if x)
            item.setText(8, detail_ru(detail) if ru else detail)
            item.setToolTip(8, item.text(8) or item.text(0))
            if not ru:
                current_status = item.text(5)
                item.setText(5, status_en.get(current_status, current_status))
            editor = self.register_tree.itemWidget(item, 7)
            if isinstance(editor, QComboBox):
                kind, spec, _ = self._register_write_editor_kind(record)
                if kind == "choice":
                    editor.setItemText(0, "— выбрать —" if ru else "— select —")
                    for index, (code, caption) in enumerate(spec, 1):
                        editor.setItemText(index, f"{code:g} — {detail_ru(caption) if ru else caption}")

    def _program_update(self):
        if getattr(self, "_updater_thread", None) is not None and self._updater_thread.isRunning():
            return
        # Older versions stored a private-repository PAT. Releases are public now;
        # delete the obsolete encrypted token file and make an anonymous request.
        clear_saved_token()
        self.update_status.setText("Подключение к публичным обновлениям GitHub…")
        self._updater_thread = GithubReleaseWorker(APP_VERSION, self)
        self._updater_thread.progress.connect(self.update_status.setText)
        self._updater_thread.failed.connect(self._github_update_failed)
        self._updater_thread.succeeded.connect(self._github_update_result)
        self._updater_thread.start()

    def _github_update_failed(self, message):
        self.update_status.setText("Не удалось проверить обновления")
        QMessageBox.warning(self, "Обновление программы", message)

    def _github_update_result(self, result):
        if not result.get("update"):
            self.update_status.setText(f"Установлена последняя версия {result.get('current', APP_VERSION)}")
            QMessageBox.information(self, "Обновление программы",
                                    f"Обновлений нет.\nТекущая версия: {result.get('current', APP_VERSION)}\nПоследняя версия GitHub: {result.get('latest', '—')}")
            return
        self.update_status.setText(f"Доступна версия {result['latest']}")
        answer = QMessageBox.question(
            self, "Доступно обновление",
            f"Доступна новая версия {result['latest']} (установлена {APP_VERSION}).\n\n"
            f"Файл: {result.get('name', 'Windows EXE')}\nSHA-256 проверен.\n\n"
            "Скачать и установить обновление сейчас?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes)
        if answer != QMessageBox.StandardButton.Yes:
            self.update_status.setText("Обновление отложено")
            return
        try:
            if getattr(sys, "frozen", False):
                start_self_update(result["path"])
                QMessageBox.information(self, "Обновление программы",
                                        "Обновление проверено. Программа закроется, заменит EXE и запустится снова.")
                QApplication.quit()
            else:
                from PySide6.QtCore import QUrl
                QDesktopServices.openUrl(QUrl.fromLocalFile(result["path"]))
                QMessageBox.information(self, "Обновление загружено",
                                        f"Новая сборка загружена и проверена: \n{result['path']}\n\nПри запуске из исходного кода EXE автоматически не заменяется.")
                self.update_status.setText("Обновление скачано")
        except Exception as exc:
            self.update_status.setText("Ошибка установки обновления")
            QMessageBox.critical(self, "Установка обновления", str(exc))

    def _update_clock(self):
        self.clock_label.setText(datetime.now().astimezone().strftime("%d.%m.%Y  %H:%M:%S"))
        if hasattr(self, "waveform_panel"):
            self.waveform_panel.refresh_freshness()
        if getattr(self, "phasor_bundle", None) is not None:
            self._refresh_phasor_freshness()

    def _general_interval_changed(self, value):
        self.settings.setValue("interval", value)
        self.settings.sync()
        if self.worker and self.worker.isRunning():
            self.worker.set_poll_intervals(self._poll_interval_values())
        if self.pages.currentIndex() == 3:
            self.histogram_timer.start(round(value * 1000))

    def _poll_interval_values(self):
        defaults = {name: period for name, (period, _) in ConnectionWorker.FILTER_SCHEDULE.items()}
        defaults["Parameters"] = 5.0
        defaults["Dashboard Waveforms Synced"] = 5.0
        defaults["Dashboard Analog"] = 1.0
        defaults["Dashboard Status"] = 5.0
        defaults["Global Angles"] = 5.0
        defaults["Harmonic Angles and CompRate"] = 10.0
        defaults["General"] = self.interval.value()
        values = {}
        for name, default in defaults.items():
            try:
                value = float(self.settings.value("poll_intervals/" + name, default)) if name != "General" else default
                values[name] = value if math.isfinite(value) and .5 <= value <= 60 else default
            except (TypeError, ValueError):
                values[name] = default
        return values

    def _show_poll_intervals(self):
        if not self._interval_access_unlocked:
            password, accepted = QInputDialog.getText(
                self, "Доступ к интервалам обновления", "Введите пароль:",
                QLineEdit.EchoMode.Password)
            if not accepted:
                return
            if password != "1234":
                QMessageBox.warning(self, "Доступ запрещён", "Неверный пароль.")
                return
            self._interval_access_unlocked = True
        dialog = QDialog(self); dialog.setWindowTitle("Интервалы обновления Modbus")
        layout = QVBoxLayout(dialog)
        layout.addWidget(label("Периоды чтения в секундах. Первичное чтение и проверка записи не задерживаются."))
        form = QFormLayout(); layout.addLayout(form)
        names = {"Dashboard Analog": "Состояние: аналоговые измерения", "Dashboard Status": "Состояние: статус и CT Location", "Dashboard Waveforms Synced": "Осциллограммы состояния (один график за интервал)", "THDI": "Grid / Load THDI", "Grid": "Спектр Grid L1–L3", "Load": "Спектр Load L1–L3",
                 "CompRate": "CompRate", "Phase Angle": "Phase Angle", "MODE1": "MODE1", "MODE2": "MODE2",
                 "MODE3": "MODE3", "Status": "Статус / CT Location / Compensation Mode",
                 "Global Angles": "Общие смещения углов (только открытое окно)", "Harmonic Angles and CompRate": "Гармоники: углы и CompRate (открытое окно)", "Parameters": "Вкладка Параметры (после кнопки чтения)", "General": "Общий период опроса"}
        editors = {}
        for name, value in self._poll_interval_values().items():
            if name == "General": continue
            editor = QDoubleSpinBox(dialog); editor.setRange(.5, 60); editor.setDecimals(2)
            editor.setSingleStep(.5); editor.setSuffix(" с"); editor.setValue(value)
            form.addRow(names[name], editor); editors[name] = editor
        layout.addWidget(label("Осциллограммы: отдельная настройка на вкладке Измерения. Общий период задаётся без пароля на вкладке Подключение."))
        buttons = QHBoxLayout(); layout.addLayout(buttons)
        reset = QPushButton("По умолчанию"); save = QPushButton("Сохранить и применить"); cancel = QPushButton("Отмена")
        for button in (reset, save, cancel): buttons.addWidget(button)
        def restore():
            for name, editor in editors.items():
                editor.setValue(ConnectionWorker.FILTER_SCHEDULE[name][0] if name in ConnectionWorker.FILTER_SCHEDULE else (10 if name == "Harmonic Angles and CompRate" else 1 if name == "Dashboard Analog" else 5 if name in ("Dashboard Status", "Dashboard Waveforms Synced", "Parameters", "Global Angles") else 2))
        reset.clicked.connect(restore); save.clicked.connect(dialog.accept); cancel.clicked.connect(dialog.reject)
        if dialog.exec() != QDialog.DialogCode.Accepted: return
        values = {name: editor.value() for name, editor in editors.items()}
        for name, value in values.items(): self.settings.setValue("poll_intervals/" + name, value)
        values["General"] = self.interval.value()
        self.settings.sync()
        if self.settings.status() != QSettings.Status.NoError:
            QMessageBox.warning(self, "Ошибка сохранения", "Не удалось сохранить интервалы в постоянном хранилище. Проверьте права доступа.")
            return
        if self.worker and self.worker.isRunning(): self.worker.set_poll_intervals(values)
        QMessageBox.information(self, "Интервалы обновления", "Настройки сохранены и будут использованы при следующем запуске программы.")

    def toggle_connection(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop(); self.connect_button.setEnabled(False); self.connection_status.setText("Остановка опроса…"); return
        host = self.host.text().strip()
        if not host:
            QMessageBox.warning(self, "Нужен IP-адрес", "Введите IP-адрес AHF."); return
        self._save_settings()
        self.worker = ConnectionWorker(host, self.port.value(), self.unit.value(), self.timeout.value(),
                                       self.interval.value(), self.retries.value(), self.register_records)
        self.worker.set_poll_intervals(self._poll_interval_values())
        self.worker.set_dashboard_histogram_kind(self.histogram_kind.currentData())
        self.worker.set_active_page(self.pages.currentIndex())
        self.worker.set_waveform_selection(self.waveform_panel.selected_channels())
        self.worker.set_waveform_interval(2.0 * self.waveform_panel.slave_count.value())
        self.worker.set_waveform_capture_enabled(self.waveform_panel.capture_running)
        self.worker.set_phasor_waveform_capture_enabled(True)
        self.worker.set_phasor_compensation_capture_enabled(
            self.phasor_widget.compensation_checkbox.isChecked()
        )
        self.worker.diagnostic_status.connect(self.diagnostic_label.setText)
        self.worker.power_status.connect(self._power_status_received)
        self.worker.power_result.connect(self._power_command_done)
        self.worker.mode3_auto_completed.connect(self._mode3_auto_done)
        self.worker.comp_progress.connect(self._comp_points_progress)
        self.worker.comp_finished.connect(self._comp_points_finished)
        self.worker.state_changed.connect(self.on_state); self.worker.sample_received.connect(self.on_sample)
        self.worker.status_only_received.connect(self._on_status_only_sample)
        self.worker.journal_read_completed.connect(self._on_journal_read_completed)
        self.worker.register_scan_completed.connect(self.on_register_scan_completed)
        self.worker.register_scan_progress.connect(self.on_register_scan_progress)
        self.worker.phasor_capture_failed.connect(self.on_phasor_capture_failed)
        self.worker.register_write_completed.connect(self.on_register_write_completed)
        self.worker.register_range_read_completed.connect(self.on_register_range_read_completed)
        self.worker.histogram_completed.connect(self.on_histogram_completed)
        self.worker.report_completed.connect(self._pdf_report_received)
        self.worker.csv_export_completed.connect(self._csv_export_received)
        self.worker.connection_failed.connect(self.on_error); self.worker.finished.connect(self.on_finished)
        self.connect_button.setText("Отключиться"); self.connect_button.setObjectName("disconnect"); self.connect_button.setStyleSheet("")
        self.worker.start(); self._log("INFO", f"Начат опрос {host}:{self.port.value()}, Unit ID {self.unit.value()}")

    def on_state(self, state: str, message: str):
        self._connection_state = state
        if state != "connected":
            self._power_actual = None
            self._power_pending = False
            self._refresh_power_button()
        self.connection_status.setText(message); self.footer_state.setText(message)
        if state in ("connecting", "disconnected") and hasattr(self, "histogram_status"):
            self.histogram_read_pending = False
            self.histogram_refresh_button.setEnabled(state == "connected")
            if state == "disconnected":
                self.histogram_status.setText("Связь потеряна. Последние данные устарели и не обновляются.")
        if state in ("connecting", "disconnected") and hasattr(self, "register_read_keys"):
            self.register_scan_updated_at = 0.0
            self.filter_comp_rate_updated_at = 0.0
            self.register_read_keys.clear()
            self.register_read_values.clear()
            self.register_scan_values.clear()
        if hasattr(self, "register_scan_button"):
            self.register_scan_button.setEnabled(
                state == "connected" and not self.register_bulk_active and not self.register_write_pending
            )
            if state == "disconnected" and not (self.worker and self.worker.isRunning()):
                self.register_scan_button.setText("Прочитать доступные регистры")
        if hasattr(self, "register_editor_rows"):
            self._set_register_editors_enabled()
        if hasattr(self, "filter_state_label"):
            if state == "disconnected":
                self.filter_state_label.setText("Фильтр: связь потеряна; показания неактуальны")
                self.filter_ct_label.setText("CT Location: —")
                self._filter_update_mode_access(None)
                self.filter_comp_mode_label.setText("Compensation Mode: —")
                self._show_filter_output_currents([None]*3)
                self.filter_page_auto_loaded = False
                self.filter_scan_requested = False
                self.filter_spectrum_values.clear()
                if hasattr(self, "filter_rows"):
                    self.filter_table_updating = True
                    try:
                        for harmonic, cells in self.filter_rows.items():
                            for col in range(1, 16):
                                if ((col == 1 and harmonic in self.filter_dirty_rates)
                                        or (col == 2 and harmonic in self.filter_dirty_angles)
                                        or (col in (3, 4, 5) and (harmonic, FILTER_MODES[col - 3]) in self.filter_dirty_modes)):
                                    continue
                                cells[col].setText("—")
                                if col in (3, 4, 5):
                                    cells[col].setCheckState(Qt.CheckState.Unchecked)
                            for col in range(1, 4):
                                self.filter_thdi_table.item(0, col).setText("—")
                                self.filter_thdi_table.item(1, col).setText("—")
                                self.filter_thdi_table.item(2, col).setText("—")
                    finally:
                        self.filter_table_updating = False
        badge = {"connected": ("●  ПОДКЛЮЧЕНО", "#50d69a"), "connecting": ("●  ПОДКЛЮЧЕНИЕ", "#f4bd4f"), "disconnected": ("●  НЕТ СВЯЗИ", "#f47c70")}.get(state, ("●  НЕ ПОДКЛЮЧЕНО", "#f4bd4f"))
        self.connection_badge.setText(badge[0]); self.connection_badge.setStyleSheet(f"border:1px solid #35475e;background:#202d40;color:{badge[1]};padding:8px 12px;border-radius:16px;font-size:11px;font-weight:bold")
        if state == "connected":
            self.metrics["link"].setText("ONLINE"); self.metrics["link"].setStyleSheet("color:#50d69a;font-size:25px;font-weight:700")
            self._log("INFO", "Связь установлена; чтение FC02 и FC04 успешно")
            # Do not launch a register-map scan automatically on connection.
        elif state == "disconnected":
            self.metrics["link"].setText("OFFLINE"); self.metrics["link"].setStyleSheet("color:#f4bd4f;font-size:25px;font-weight:700")
            self.phasor_latest = None
            self.phasor_bundle = None
            self.phasor_angle_history = [deque(maxlen=3) for _ in range(3)]
            self.phasor_voltage_angle_history = [deque(maxlen=3) for _ in range(3)]
            self.phasor_last_history_cycle = None
            self.phasor_sequence_history.clear()
            self.phasor_last_source = None
            self.waveform_panel.stop_after_disconnect()
            for key, canvas in self.dashboard_waveforms.items():
                if key == "harmonics":
                    canvas.set_data({}, list(range(3, 50, 2)))
                else:
                    canvas.set_channels({}, {})
                self.dashboard_waveform_labels[key].setText("Нет связи")
            self.phasor_canvas.set_vectors([None] * 3, [None] * 3, [None] * 3, [None] * 3)
            self._update_ct_location(None)
            for row in range(self.phasor_table.rowCount()):
                for column in range(1, self.phasor_table.columnCount()):
                    self.phasor_table.item(row, column).setText("—")
                    self.phasor_table.item(row, column).setToolTip("")
            self.phasor_table.fit_fonts()
            self.phasor_warning.clear()
            self.phasor_warning.setVisible(False)
            self.phasor_sequence_label.setText("Последовательность: нет связи")
            self.phasor_sample_label.setText("Выборка фазора: нет связи")
            if hasattr(self, "phasor_widget"):
                self.phasor_widget.capture_failed("нет связи с AHF")
            for phase in ("L1", "L2", "L3"):
                self.metrics[f"delta_{phase}"].setText("D: — %")
                self.metrics[f"delta_{phase}"].set_text_color("#9fb0c5", 400)
                for quantity in ("voltage", "frequency", "thdu"):
                    self.metrics[f"grid_{phase}_{quantity}"].setText("—")

    @staticmethod
    def _float32(registers: list[int], address: int) -> float | None:
        # Map addresses are Modbus PDU register offsets (not byte offsets).
        offset = address
        if offset + 1 >= len(registers) or registers[offset] is None or registers[offset + 1] is None: return None
        try:
            value = struct.unpack(">f", struct.pack(">HH", registers[offset], registers[offset + 1]))[0]
            return value if abs(value) < 1e9 and value == value else None
        except (OverflowError, struct.error): return None

    @staticmethod
    def _fmt(value: float | None, suffix: str = "", places: int = 1) -> str:
        return "—" if value is None else f"{value:.{places}f}{suffix}"

    def _update_ct_location(self, registers: list[int] | None):
        location = self._float32(registers or [], 0)
        if location is not None and abs(location) < 0.01:
            self.ct_side = "grid"
            self.metrics["ct_location"].setText("Grid")
            self.metrics["ct_location"].setStyleSheet("font-size:12px;font-weight:700;color:#8fc7ff;padding:4px 8px;border:1px solid #35475e;border-radius:5px")
            self.metrics["ct_location"].setToolTip("CT location = 0 (Grid)")
        elif location is not None and abs(location - 1.0) < 0.01:
            self.ct_side = "load"
            self.metrics["ct_location"].setText("Load")
            self.metrics["ct_location"].setStyleSheet("font-size:12px;font-weight:700;color:#8fc7ff;padding:4px 8px;border:1px solid #35475e;border-radius:5px")
            self.metrics["ct_location"].setToolTip("CT location = 1 (Load)")
        else:
            self.ct_side = None
            self.metrics["ct_location"].setText("—")
            self.metrics["ct_location"].setStyleSheet("font-size:12px;font-weight:700;color:#9fb0c5;padding:4px 8px;border:1px solid #35475e;border-radius:5px")
            self.metrics["ct_location"].setToolTip("CT location не получен или имеет неизвестное значение")

    def _update_thdi_deltas(self, regs: list[int | None]):
        grid_thdi = [self._float32(regs, x) for x in (0x002E, 0x0030, 0x0032)]
        load_thdi = [self._float32(regs, x) for x in (0x0006, 0x0008, 0x000A)]
        for phase, grid, load in zip(("L1", "L2", "L3"), grid_thdi, load_thdi):
            value_label = self.metrics[f"delta_{phase}"]
            if grid is None or load is None or self.ct_side is None:
                value_label.setText("D: — %")
                value_label.set_text_color("#9fb0c5", 400)
                continue
            delta = load - grid if self.ct_side == "load" else grid - load
            color = "#50d69a" if delta >= 0 else "#ff6b6b"
            value_label.setText(f"D: {delta:+.1f} %")
            value_label.set_text_color(color, 600)

    def _set_phasor_mode(self, relative: bool):
        self.phasor_table.item(1, 0).setText("U угол: абс. / относительно U L1")
        self.phasor_table.item(4, 0).setText("I угол: абс. / относительно I L1" if not relative else "I угол: абс. / относительно I L1")
        if self.phasor_bundle is not None:
            self._update_phasor(self.phasor_bundle, append_history=False)

    def _on_phasor_tolerance_changed(self, value: float):
        QSettings("SiluminVostok", "AHFControl").setValue("phasor/window_phase_tolerance_deg", value)
        if self.phasor_bundle is not None:
            self._update_phasor(self.phasor_bundle, append_history=False)

    def _on_phasor_stability_tolerance_changed(self, value: float):
        QSettings("SiluminVostok", "AHFControl").setValue("phasor/stability_tolerance_deg", value)
        if self.phasor_bundle is not None:
            self._update_phasor(self.phasor_bundle, append_history=False)

    def _show_phasor_diagnostics(self):
        if hasattr(self, "phasor_widget"):
            self.phasor_widget.show_diagnostics()
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Диагностика источников фазора")
        dialog.resize(980, 700)
        layout = QVBoxLayout(dialog)
        output = QPlainTextEdit()
        output.setReadOnly(True)
        output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        output.setPlainText(format_phasor_diagnostics(self.phasor_bundle, self.ct_side))
        layout.addWidget(output)
        close_button = QPushButton("Закрыть")
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button)
        dialog.exec()

    def on_phasor_capture_failed(self, message: str):
        if hasattr(self, "phasor_widget"):
            self.phasor_widget.capture_failed(message)
            return
        self.phasor_bundle = None
        self.phasor_latest = None
        self.phasor_last_history_cycle = None
        self.phasor_angle_history = [deque(maxlen=3) for _ in range(3)]
        self.phasor_voltage_angle_history = [deque(maxlen=3) for _ in range(3)]
        self.phasor_sequence_history.clear()
        self.phasor_canvas.set_vectors([None] * 3, [None] * 3, [None] * 3, [None] * 3,
                                       absolute_mode=self.phasor_absolute_button.isChecked())
        self.phasor_warning.setText("")
        self.phasor_warning.setVisible(False)
        self.phasor_sequence_label.setText("Последовательность не определена · ошибка чтения фазных осциллограмм")
        self.phasor_sample_label.setText(f"Чтение фазора недостоверно: {message}")
        for column in range(1, 4):
            self.phasor_table.item(self.phasor_table.STATUS_ROW, column).setText("Ошибка чтения")
            self.phasor_table.item(self.phasor_table.STATUS_ROW, column).setForeground(QColor("#ff8585"))
        self.phasor_table.fit_fonts()

    @staticmethod
    def _normalize_angle(angle: float) -> float:
        return normalize_angle(angle)

    @staticmethod
    def _fundamental_rms(total_rms: float | None, thd_percent: float | None) -> float | None:
        return fundamental_rms(total_rms, thd_percent)

    def _update_phasor(self, bundle: dict, append_history: bool = True):
        """Show RMS registers and explicitly experimental sine-fit angles."""
        if hasattr(self, "phasor_widget"):
            self.phasor_widget.update_capture(bundle)
            measured_at = bundle.get("waveform_measured_at") or bundle.get("measured_at")
            if measured_at is not None and time.time() - float(measured_at) > 10:
                self.phasor_widget.mark_stale()
            self.phasor_bundle = bundle
            self.phasor_latest = bundle
            return
        phases = ("L1", "L2", "L3")
        registers = bundle.get("analog_registers") or []
        saved_rms = bundle.get("phasor_rms", {})
        voltage_rms = saved_rms.get("voltage") or [
            self._float32(registers, address) for address in VOLTAGE_RMS_REGISTERS
        ]
        active_config = phasor_config(bundle.get("ct_side", self.ct_side))
        current_addresses = active_config["current"] if active_config else (None, None, None)
        current_rms = saved_rms.get("current") or [
            self._float32(registers, address) if address is not None else None
            for address in current_addresses
        ]
        relative_mode = self.phasor_relative_button.isChecked()

        voltage_waveforms = bundle.get("voltage_waveforms_by_phase") or {}
        current_waveforms = {}
        frequency_by_phase = bundle.get("frequency_by_phase") or {
            phase: self._float32(registers, address)
            for phase, address in zip(phases, GRID_FREQUENCY_REGISTERS)
        }
        voltage_fit = analyze_three_phase(
            voltage_waveforms, frequency_by_phase, synchronization_confirmed=True,
            window_consistency_tolerance_deg=self.phasor_window_tolerance.value(),
        )
        current_fit = {
            "channels": {phase: {"valid": False, "status": "расчёт отложен",
                                 "reason": "текущий этап охватывает только напряжения"}
                         for phase in phases},
            "valid": False, "status": "расчёт отложен",
            "reason": "текущий этап охватывает только напряжения",
            "sample_rate_hz": voltage_fit["sample_rate_hz"],
            "relative_angles": {phase: None for phase in phases},
            "absolute_angles": {phase: None for phase in phases},
        }
        voltage_relative = voltage_fit["relative_angles"]
        voltage_absolute = voltage_fit["absolute_angles"]
        current_relative = current_fit["relative_angles"]
        # No shared voltage/current latch is confirmed; never place I on the
        # voltage absolute reference or report an I/U angle as measured.
        current_absolute = {phase: None for phase in phases}
        voltage_interphase = {
            "L1": 0.0,
            "L2": normalize_angle(voltage_relative["L2"] - voltage_relative["L1"])
            if voltage_relative["L1"] is not None and voltage_relative["L2"] is not None else None,
            "L3": normalize_angle(voltage_relative["L3"] - voltage_relative["L2"])
            if voltage_relative["L2"] is not None and voltage_relative["L3"] is not None else None,
        }
        current_to_voltage = {phase: None for phase in phases}

        capture_cycle = bundle.get("phasor_capture_cycle")
        if append_history and capture_cycle is not None and capture_cycle != self.phasor_last_history_cycle:
            self.phasor_last_history_cycle = capture_cycle
            if voltage_fit["valid"]:
                for index, phase in enumerate(phases):
                    value = voltage_relative[phase]
                    if value is not None:
                        self.phasor_voltage_angle_history[index].append(value)
            else:
                self.phasor_voltage_angle_history = [deque(maxlen=3) for _ in range(3)]
        stable = voltage_fit["valid"] and all(
            len(history) >= 3 and all(
                abs(normalize_angle(left - right)) <= self.phasor_stability_tolerance.value()
                for pos, left in enumerate(history) for right in list(history)[pos + 1:]
            ) for history in self.phasor_voltage_angle_history
        )
        if voltage_fit["valid"]:
            voltage_fit["status"] = "предварительный" if stable else "экспериментальный"
            voltage_fit["stable_between_captures"] = bool(stable)
            voltage_fit["stability_tolerance_deg"] = self.phasor_stability_tolerance.value()

        for fit, waveforms, signal in ((voltage_fit, voltage_waveforms, "U"),):
            for phase, address in zip(phases, VOLTAGE_PHASE_WAVEFORM_ADDRESSES):
                channel = fit["channels"].get(phase, {})
                channel["raw_registers"] = list(waveforms.get(phase) or [])
                channel["register_address"] = address
                channel["register_count"] = len(channel["raw_registers"])
                channel["frequency_hz"] = frequency_by_phase.get(phase)
                channel["read_metadata"] = (bundle.get("phasor_channel_reads") or {}).get(f"{signal}_{phase}", {})
                channel["frequency_read_at"] = list(bundle.get("frequency_read_at") or [])
                channel["sample_interval_us"] = 1_000_000.0 / voltage_fit["sample_rate_hz"]
                frequency_interval = channel["frequency_read_at"]
                waveform_read = channel["read_metadata"]
                if (len(frequency_interval) == 2 and frequency_interval[0] is not None
                        and frequency_interval[1] is not None and waveform_read.get("sent_at") is not None
                        and waveform_read.get("received_at") is not None):
                    frequency_midpoint = (float(frequency_interval[0]) + float(frequency_interval[1])) / 2
                    waveform_midpoint = (float(waveform_read["sent_at"]) + float(waveform_read["received_at"])) / 2
                    channel["frequency_waveform_delta_ms"] = round((waveform_midpoint - frequency_midpoint) * 1000.0, 3)
                else:
                    channel["frequency_waveform_delta_ms"] = None

        def angle_text(value, qualifier="экспериментальный"):
            return f"{value:.2f}° · {qualifier}" if value is not None else "Недостоверен / нет данных"

        for index, phase in enumerate(phases):
            u_abs = voltage_absolute[phase]
            u_rel = voltage_relative[phase]
            i_abs = current_absolute[phase]
            i_rel = current_relative[phase]
            u_fit = voltage_fit["channels"][phase]
            i_fit = current_fit["channels"][phase]
            u_status = u_fit.get("status", "недостоверный")
            i_status = "расчёт отложен до отдельного этапа"
            status_text = f"Источник угла U: {u_status}; I: {i_status}"
            values = (
                self._fmt(voltage_rms[index], "", 1) if index < len(voltage_rms) and voltage_rms[index] is not None else "—",
                f"{angle_text(u_abs)} / {angle_text(u_rel)}" if u_abs is not None and u_rel is not None else "Недостоверен / нет данных",
                "Опора U L1" if phase == "L1" else angle_text(voltage_interphase[phase]),
                self._fmt(current_rms[index], "", 2) if index < len(current_rms) and current_rms[index] is not None else "—",
                "Недоступен · расчёт токов отложен",
                "Не рассчитывается на этом этапе",
                status_text,
            )
            for row, text in enumerate(values):
                item = self.phasor_table.item(row, index + 1)
                item.setText(text)
                item.setForeground(QColor("#ffbd4a" if "недостовер" in text.lower() or "предваритель" in text.lower()
                                          or "не подтвержд" in text.lower() else "#e8eef7"))

        self.phasor_table.item(1, 0).setText(
            "U угол относительно U L1" if relative_mode else "U абсолютный угол относительно U L1"
        )
        self.phasor_table.item(4, 0).setText(
            "I угол относительно I L1" if relative_mode else "I абсолютный угол относительно U L1"
        )
        self.phasor_table.fit_fonts()
        self.phasor_warning.setText("")
        self.phasor_warning.setVisible(False)
        self.phasor_warning.setToolTip("Оценка углов experimental, а не сертифицированное измерение производителя.")
        voltage_angles = [voltage_relative[p] if relative_mode else voltage_absolute[p] for p in phases]
        current_angles = [current_relative[p] if relative_mode else current_absolute[p] for p in phases]
        if voltage_fit["valid"]:
            self.phasor_sequence_label.setText(
                f"{('Относительный режим' if relative_mode else 'Абсолютный режим')} · U {voltage_fit['status']} · "
                "результат экспериментальный; RMS взяты из регистров устройства"
            )
        else:
            self.phasor_sequence_label.setText(
                f"{('Относительный режим' if relative_mode else 'Абсолютный режим')} · "
                f"{('данные CSV · ' if bundle.get('offline_csv_path') else '')}углы U недостоверны: "
                f"{voltage_fit['reason']}"
            )
        fit_l1 = voltage_fit["channels"].get("L1", {})
        frequency_l1 = frequency_by_phase.get("L1")
        frequency_text = (f"{frequency_l1:.3f}" if frequency_l1 is not None
                          and math.isfinite(frequency_l1) and frequency_l1 > 0 else "нет корректной частоты")
        period_text = (f"{fit_l1['expected_period_ms']:.3f}" if fit_l1.get("expected_period_ms") is not None
                       else "—")
        buffer_duration_text = (f"{fit_l1['buffer_duration_ms']:.3f}" if fit_l1.get("buffer_duration_ms") is not None
                                else "—")
        cycles_text = (f"{fit_l1['expected_cycles_in_buffer']:.3f}"
                       if fit_l1.get("expected_cycles_in_buffer") is not None else "—")
        self.phasor_sample_label.setText(
            f"Источник угла: экспериментальная аппроксимация waveform · "
            f"{('данные CSV · ' if bundle.get('offline_csv_path') else '')}"
            f"{len(fit_l1.get('samples', []))} отсчётов, fs={voltage_fit['sample_rate_hz']:.0f} Гц; "
            f"f={frequency_text} Гц; "
            f"Δt частота/захват={fit_l1.get('frequency_waveform_delta_ms') if fit_l1.get('frequency_waveform_delta_ms') is not None else '—'} мс; "
            f"остаток L1={fit_l1.get('residual_rms_counts', 0):.2f} отсчёта; "
            f"R²={fit_l1.get('explained_fraction', 0):.3f}; Δφ между окнами 64/64="
            f"{fit_l1.get('window_phase_delta_deg') if fit_l1.get('window_phase_delta_deg') is not None else '—'}° "
            f"(допуск {self.phasor_window_tolerance.value():.1f}°); "
            f"стабильность циклов: {'пройдена' if stable else 'ещё не подтверждена'} "
            f"({self.phasor_stability_tolerance.value():.2f}°). "
            f"Tпериода={period_text} мс; "
            f"буфер={buffer_duration_text} мс / {cycles_text} периода. "
            "128 отсчётов не трактуются как один период; "
            "Проверка выполнена по полной выборке 128 точек; результат экспериментальный."
        )
        self.phasor_canvas.set_vectors(current_angles, voltage_angles, voltage_rms, current_rms,
                                       absolute_mode=not relative_mode)
        bundle["sine_fit"] = {"voltage": voltage_fit, "current": current_fit,
                              "current_to_voltage_angles": current_to_voltage,
                              "sample_rate_hz": voltage_fit["sample_rate_hz"]}
        self.phasor_bundle = bundle
        self.phasor_latest = bundle

    def _export_phasor_csv(self):
        bundle = self.phasor_bundle
        if not bundle:
            QMessageBox.information(self, "Экспорт фазора", "Нет данных фазора для сохранения.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить захват фазора", "phasor_capture.csv", "CSV (*.csv)")
        if not path:
            return
        voltage = bundle.get("voltage_waveforms_by_phase") or {}
        current = bundle.get("load_current_waveforms_by_phase") or {}
        current_concat = bundle.get("waveforms", {}).get("load_current")
        if current_concat is None and bundle.get("current_waveform_address") == LOAD_CURRENT_PHASE_WAVEFORM_ADDRESSES[0]:
            current_concat = bundle.get("current_waveforms")
        if not current and current_concat:
            data = current_concat
            current = {phase: data[i:i + 64] for phase, i in zip(("L1", "L2", "L3"), (0, 64, 128))}
        rms = bundle.get("phasor_rms", {})
        regs = bundle.get("analog_registers") or []
        voltage_rms = rms.get("voltage") or [self._float32(regs, a) for a in VOLTAGE_RMS_REGISTERS]
        current_rms = rms.get("current") or [self._float32(regs, a) for a in LOAD_CURRENT_RMS_REGISTERS]
        addresses = {**{f"U_{p}": a for p, a in zip(("L1", "L2", "L3"), VOLTAGE_PHASE_WAVEFORM_ADDRESSES)},
                     **{f"I_{p}": a for p, a in zip(("L1", "L2", "L3"), LOAD_CURRENT_PHASE_WAVEFORM_ADDRESSES)}}
        metadata = bundle.get("phasor_channel_reads", {})
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as stream:
                writer = csv.DictWriter(stream, fieldnames=("cycle", "channel", "register_address", "register_index",
                    "raw_register_hex", "sample_1_high_byte", "sample_2_low_byte", "sent_at", "received_at", "duration_ms",
                    "register_count", "read_success", "error", "rms_physical", "current_source", "frequency_hz", "sample_rate_hz",
                    "frequency_read_sent_at", "frequency_read_received_at", "frequency_waveform_delta_ms",
                    "sample_interval_us", "expected_period_ms", "buffer_duration_ms", "expected_cycles_in_buffer",
                    "sample_count", "decoded_uint8_samples", "first_64_samples", "next_64_samples",
                    "fit_A", "fit_B", "fit_C", "fit_phase_candidate_deg",
                    "legacy_single_period_phase_deg", "fit_residual_rms_counts", "fit_explained_fraction", "fit_snr_db",
                    "unique_sample_count", "clipped_sample_count", "fit_window_delta_deg", "structure_valid",
                    "fit_status", "fit_reason"))
                writer.writeheader()
                for channel_key, address in addresses.items():
                    signal, phase = channel_key.split("_")
                    words = (voltage if signal == "U" else current).get(phase)
                    meta = metadata.get(channel_key, {})
                    fit_group = (bundle.get("sine_fit") or {}).get("voltage" if signal == "U" else "current", {})
                    fit = (fit_group.get("channels") or {}).get(phase, {})
                    frequency_interval = bundle.get("frequency_read_at") or []
                    rms_value = (voltage_rms if signal == "U" else current_rms)[("L1", "L2", "L3").index(phase)]
                    for index in range(64):
                        word = words[index] if words is not None and len(words) == 64 else None
                        writer.writerow({"cycle": bundle.get("phasor_cycle_number", "offline"), "channel": channel_key,
                            "register_address": f"0x{address + index:04X}", "register_index": index,
                            "raw_register_hex": f"0x{word:04X}" if word is not None else "",
                            "sample_1_high_byte": f"{(word >> 8) & 255}" if word is not None else "",
                            "sample_2_low_byte": f"{word & 255}" if word is not None else "",
                            "sent_at": meta.get("sent_at", ""), "received_at": meta.get("received_at", ""),
                            "duration_ms": meta.get("duration_ms", ""), "register_count": meta.get("register_count", len(words or [])),
                            "read_success": meta.get("success", word is not None), "error": meta.get("error", ""),
                            "rms_physical": rms_value, "current_source": bundle.get("current_source", ""),
                            "frequency_hz": fit.get("frequency_hz", ""), "sample_rate_hz": fit_group.get("sample_rate_hz", ""),
                            "frequency_read_sent_at": frequency_interval[0] if len(frequency_interval) > 0 else "",
                            "frequency_read_received_at": frequency_interval[1] if len(frequency_interval) > 1 else "",
                            "frequency_waveform_delta_ms": fit.get("frequency_waveform_delta_ms", ""),
                            "sample_interval_us": fit.get("sample_interval_us", ""),
                            "expected_period_ms": fit.get("expected_period_ms", ""),
                            "buffer_duration_ms": fit.get("buffer_duration_ms", ""),
                            "expected_cycles_in_buffer": fit.get("expected_cycles_in_buffer", ""),
                            "sample_count": fit.get("sample_count", ""),
                            "decoded_uint8_samples": " ".join(map(str, fit.get("samples", []))),
                            "first_64_samples": " ".join(map(str, fit.get("samples", [])[:64])),
                            "next_64_samples": " ".join(map(str, fit.get("samples", [])[64:128])),
                            "fit_A": fit.get("A", ""), "fit_B": fit.get("B", ""), "fit_C": fit.get("C", ""),
                            "fit_phase_candidate_deg": fit.get("phase_candidate_deg", fit.get("phase_deg", "")),
                            "legacy_single_period_phase_deg": fit.get("legacy_single_period_phase_deg", ""),
                            "fit_residual_rms_counts": fit.get("residual_rms_counts", ""),
                            "fit_explained_fraction": fit.get("explained_fraction", ""),
                            "fit_snr_db": fit.get("snr_db", ""),
                            "unique_sample_count": fit.get("unique_sample_count", ""),
                            "clipped_sample_count": fit.get("clipped_sample_count", ""),
                            "fit_window_delta_deg": fit.get("window_phase_delta_deg", ""),
                            "structure_valid": fit.get("structure_valid", False),
                            "fit_status": fit.get("status", "недостоверный"), "fit_reason": fit.get("reason", "")})
        except OSError as exc:
            QMessageBox.critical(self, "Экспорт фазора", f"Не удалось сохранить CSV: {exc}")
            return
        QMessageBox.information(self, "Экспорт фазора", f"Исходные регистры, Uint8, RMS и диагностика аппроксимации сохранены:\n{path}")

    def _import_phasor_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Загрузить захват фазора", "", "CSV (*.csv);;Все файлы (*)")
        if not path:
            return
        channels = {key: [] for key in ("U_L1", "U_L2", "U_L3", "I_L1", "I_L2", "I_L3")}
        read_info = {}
        rms = {"voltage": [None] * 3, "current": [None] * 3}
        frequency_by_phase = {phase: None for phase in ("L1", "L2", "L3")}
        frequency_read_at: list[float | None] = [None, None]
        current_source = None
        try:
            with open(path, newline="", encoding="utf-8-sig") as stream:
                for row in csv.DictReader(stream):
                    key = row["channel"]
                    if key not in channels:
                        continue
                    index = int(row["register_index"])
                    while len(channels[key]) <= index:
                        channels[key].append(None)
                    raw = row.get("raw_register_hex", "").strip()
                    channels[key][index] = int(raw, 16) if raw else None
                    signal, phase = key.split("_")
                    phase_index = ("L1", "L2", "L3").index(phase)
                    frequency = row.get("frequency_hz", "").strip()
                    if frequency:
                        frequency_by_phase[phase] = float(frequency)
                    freq_sent = row.get("frequency_read_sent_at", "").strip()
                    freq_received = row.get("frequency_read_received_at", "").strip()
                    if freq_sent:
                        frequency_read_at[0] = float(freq_sent)
                    if freq_received:
                        frequency_read_at[1] = float(freq_received)
                    current_source = row.get("current_source") or current_source
                    physical = row.get("rms_physical", "").strip()
                    rms["voltage" if signal == "U" else "current"][phase_index] = float(physical) if physical else None
                    read_info[key] = {"sent_at": float(row["sent_at"]) if row.get("sent_at") else None,
                        "received_at": float(row["received_at"]) if row.get("received_at") else None,
                        "duration_ms": float(row["duration_ms"]) if row.get("duration_ms") else None,
                        "register_count": int(row.get("register_count") or 0),
                        "success": str(row.get("read_success", "")).lower() in ("true", "1", "yes"),
                        "error": row.get("error") or None}
        except (OSError, ValueError, KeyError, csv.Error) as exc:
            QMessageBox.critical(self, "Загрузка фазора", f"Некорректный или недоступный файл CSV: {exc}")
            return
        voltage = {phase: channels[f"U_{phase}"] if len(channels[f"U_{phase}"]) == 64 and None not in channels[f"U_{phase}"] else None
                   for phase in ("L1", "L2", "L3")}
        current = {phase: channels[f"I_{phase}"] if len(channels[f"I_{phase}"]) == 64 and None not in channels[f"I_{phase}"] else None
                   for phase in ("L1", "L2", "L3")}
        if not any(voltage.values()) and not any(current.values()):
            QMessageBox.warning(self, "Загрузка фазора", "В CSV не найдено ни одного полного шестидесятичетырёхрегистрового канала.")
            return
        self.phasor_channel_angle_history = [deque(maxlen=3) for _ in range(6)]
        self._update_phasor({"voltage_waveforms_by_phase": voltage, "load_current_waveforms_by_phase": current,
            "current_waveforms_by_phase": current, "current_source": current_source,
            "frequency_by_phase": frequency_by_phase, "frequency_read_at": frequency_read_at,
            "phasor_channel_reads": read_info, "phasor_rms": rms, "phasor_cycle_number": "CSV",
            "phasor_timebase_confirmed": False, "phasor_synchronization_confirmed": False,
            "measured_at": time.time(), "offline_csv_path": path}, append_history=False)
    def _refresh_phasor_freshness(self):
        if hasattr(self, "phasor_widget"):
            bundle = self.phasor_bundle or {}
            measured_at = bundle.get("waveform_measured_at") or bundle.get("measured_at")
            if measured_at is not None and time.time() - float(measured_at) > 10:
                self.phasor_widget.mark_stale()
            return
        age = time.time() - float(self.phasor_bundle.get("waveform_measured_at")
                                  or self.phasor_bundle.get("measured_at", 0))
        if age > 10:
            self.phasor_canvas.set_vectors([None] * 3, [None] * 3, [None] * 3, [None] * 3)
            self.phasor_sequence_label.setText("Последовательность: данные устарели")
            self.phasor_sample_label.setText(f"Выборка фазора: устарела ({age:.1f} с); векторы скрыты")
            for column in range(1, 4):
                self.phasor_table.item(self.phasor_table.STATUS_ROW, column).setText("Устарело")
                self.phasor_table.item(self.phasor_table.STATUS_ROW, column).setForeground(QColor("#ff8585"))
            self.phasor_table.fit_fonts()

    def _on_journal_read_completed(self, message: str):
        self._log("INFO", message)

    def _on_status_only_sample(self, status_bits: list[bool]):
        # Journal pages intentionally receive only FC02 status bits.
        if self.pages.currentIndex() in (6, 7):
            self._update_alarm_journal(status_bits)

    def on_sample(self, sample: dict):
        if sample.get("filter_thdi_only"):
            if self.pages.currentIndex() == 5:
                if "filter_output_currents" in sample:
                    self._show_filter_output_currents(sample["filter_output_currents"])
                if "filter_thdi_rows" in sample:
                    self._filter_refresh_live_sample(sample)
                if sample.get("filter_spectra"):
                    self.register_scan_values.update(sample["filter_spectra"])
                    self._filter_refresh_spectra(sample["filter_source"], sample["filter_spectrum_rows"])
            return
        regs = sample["analog_registers"]
        self.latest_analog_registers = regs
        self._last_analog_sample_time = time.monotonic()
        self._filter_refresh_live_sample(sample)
        self._update_ct_location(sample.get("ct_location"))
        self._update_alarm_journal(sample["status_bits"])
        self.metrics["run"].setText("РАБОТАЕТ" if sample["running"] else "ОЖИДАНИЕ")
        load_i = [self._float32(regs, x) for x in (0x0000, 0x0002, 0x0004)]
        load_thd = [self._float32(regs, x) for x in (0x0006, 0x0008, 0x000A)]
        grid_i = [self._float32(regs, x) for x in (0x0028, 0x002A, 0x002C)]
        grid_thd = [self._float32(regs, x) for x in (0x002E, 0x0030, 0x0032)]
        comp_i = [self._float32(regs, x) for x in (0x0052, 0x0054, 0x0056)]
        grid_voltage = [self._float32(regs, x) for x in VOLTAGE_RMS_REGISTERS]
        grid_frequency = [self._float32(regs, x) for x in GRID_FREQUENCY_REGISTERS]
        grid_thdu = [self._float32(regs, x) for x in VOLTAGE_THD_REGISTERS]
        for idx, phase in enumerate(("L1", "L2", "L3")):
            self.metrics[f"thdi_{phase}"].setText(f"{self._fmt(grid_thd[idx], ' %')} / {self._fmt(load_thd[idx], ' %')}")
            self.metrics[f"curr_{phase}_grid"].setText(self._fmt(grid_i[idx], ""))
            self.metrics[f"curr_{phase}_load"].setText(self._fmt(load_i[idx], ""))
            self.metrics[f"curr_{phase}_comp"].setText(self._fmt(comp_i[idx], ""))
            self.metrics[f"grid_{phase}_voltage"].setText(self._fmt(grid_voltage[idx], "", 1))
            self.metrics[f"grid_{phase}_frequency"].setText(self._fmt(grid_frequency[idx], "", 1))
            self.metrics[f"grid_{phase}_thdu"].setText(self._fmt(grid_thdu[idx], "", 1))
        self._update_thdi_deltas(regs)
        self.metrics["comp"].setText(self._fmt(max((v for v in comp_i if v is not None), default=None), " A"))
        self.metrics["temp1"].setText(self._fmt(self._float32(regs, 0x003A), " °C"))
        self.metrics["temp2"].setText(self._fmt(self._float32(regs, 0x003C), " °C"))
        self.metrics["temp3"].setText(self._fmt(self._float32(regs, 0x003E), " °C"))
        # COSPHI сети всегда читаем из регистров Grid COSPHI:
        # L1=0x0046, L2=0x0048, L3=0x004A.
        # CT Location влияет на измерения тока/THDi, но не меняет источник
        # показателя COSPHI именно со стороны сети.
        pfs = [self._float32(regs, x) for x in (0x0046, 0x0048, 0x004A)]
        for phase, value in zip(("l1", "l2", "l3"), pfs):
            self.metrics[f"pf_{phase}"].setText(self._fmt(value, "", 2))
        if sample.get("phasor_bundle") is not None:
            phasor_bundle = dict(sample["phasor_bundle"])
            phasor_bundle["grid_frequency_hz"] = self._float32(regs, 0x007C)
            previous = self.phasor_bundle or {}
            new_waveform_capture = phasor_bundle.get("waveform_measured_at") is not None
            for key in ("voltage_waveforms_by_phase", "current_waveforms_by_phase", "current_source",
                        "compensation_current_waveforms_by_phase", "ct_location_read_at",
                        "phasor_channel_reads", "waveform_measured_at", "waveform_update_interval_seconds",
                        "frequency_by_phase_registers", "frequency_read_at", "phasor_capture_cycle"):
                if key not in phasor_bundle and key in previous:
                    phasor_bundle[key] = previous[key]
            if not new_waveform_capture and previous.get("ct_side") != phasor_bundle.get("ct_side"):
                phasor_bundle["current_waveforms_by_phase"] = {}
                phasor_bundle["current_source"] = ("Grid Current" if phasor_bundle.get("ct_side") == "grid" else
                                                     "Load Current" if phasor_bundle.get("ct_side") == "load" else "Unknown")
            if not self.phasor_widget.compensation_checkbox.isChecked():
                phasor_bundle["compensation_current_waveforms_by_phase"] = {}
            if new_waveform_capture and phasor_bundle.get("frequency_by_phase_registers"):
                freq_words = phasor_bundle["frequency_by_phase_registers"]
                phasor_bundle["frequency_by_phase"] = {
                    phase: self._float32(freq_words, offset)
                    for phase, offset in zip(("L1", "L2", "L3"), (0, 2, 4))
                }
            else:
                phasor_bundle["frequency_by_phase"] = previous.get("frequency_by_phase") or {
                    phase: self._float32(regs, address)
                    for phase, address in zip(("L1", "L2", "L3"), GRID_FREQUENCY_REGISTERS)
                }
            self._update_phasor(phasor_bundle)
        if (sample.get("waveform_bundle") is not None
                and sample["waveform_bundle"].get("scope_capture_active", True)):
            waveform_bundle = dict(sample["waveform_bundle"])
            waveform_bundle["grid_frequency_hz"] = self._float32(regs, 0x007C)
            self.waveform_panel.set_frame(waveform_bundle, bool(sample["running"]))
        dashboard = sample.get("dashboard_waveform")
        if dashboard and self.pages.currentIndex() == 0:
            if dashboard.get("group") == "harmonics" and dashboard.get("kind") == self.histogram_kind.currentData():
                spectra = dashboard.get("spectra", {})
                self.dashboard_waveforms["harmonics"].set_data(spectra, list(range(3, 50, 2)))
                self.dashboard_waveform_labels["harmonics"].setText(datetime.now().strftime("%H:%M:%S") if len(spectra) == 3 else "Неполные данные")
            frequency = self._float32(regs, 0x007C)
            for key in ("load_current", "compensation_current", "grid_current"):
                decoded = {k: decode_phase_waveform_block(v) for k, v in dashboard["channels"].items() if k.startswith(key + "_")}
                if not decoded:
                    continue
                canvas = self.dashboard_waveforms[key]
                canvas.set_channels(decoded, dashboard["reads"])
                canvas.set_axis(self.waveform_panel.axis_combo.currentData(), frequency if frequency and math.isfinite(frequency) and frequency > 0 else None)
                self.dashboard_waveform_labels[key].setText(datetime.now().strftime("%H:%M:%S") if all(decoded.values()) else "Неполные данные")
        if sample.get("analog_fresh", True):
            self.trend_canvas.add_sample(grid_thd, load_thd)
        for row, key in enumerate(self.measure_keys):
            arrays = {"load_current": load_i, "load_thdi": load_thd, "comp_current": comp_i,
                      "grid_current": grid_i, "grid_thdi": grid_thd,
                      "load_kw": [self._float32(regs, x) for x in (0x006A, 0x006C, 0x006E)],
                      "grid_kvar": [self._float32(regs, x) for x in (0x0040, 0x0042, 0x0044)],
                      "grid_pf": pfs}[key]
            for col, val in enumerate(arrays):
                places = 2 if key == "grid_pf" else 1
                self.measure_table.item(row, col + 1).setText(self._fmt(val, "", places))
        if sample.get("analog_fresh", True) or sample.get("status_fresh", True):
            self._log("INFO", f"Вкладка «{sample.get('source_page', 'не указана')}»: опрос {sample.get('poll_duration_seconds', 0)*1000:.0f} мс; аналоговые: {sample.get('analog_fresh', True)}; статус/CT: {sample.get('status_fresh', True)}")

    def _sync_dashboard_axis(self, *_):
        for key, canvas in self.dashboard_waveforms.items():
            if key == "harmonics":
                continue
            canvas.set_axis(self.waveform_panel.axis_combo.currentData(), canvas.frequency_hz)

    def _set_waveform_selection(self, channels: list[str]):
        if self.worker and self.worker.isRunning():
            self.worker.set_waveform_selection(channels)
            self.waveform_panel.status_label.setText(
                "Выбор обновлён. Читаются только выбранные каналы в следующем цикле Modbus; захват последовательный."
            )
        elif any(channels):
            self.waveform_panel.status_label.setText(
                "Каналы выбраны. Подключитесь к AHF, чтобы начать чтение осциллограмм."
            )

    def _set_waveform_interval(self, seconds: float):
        if self.worker and self.worker.isRunning():
            self.worker.set_waveform_interval(seconds)
        self.waveform_panel.status_label.setText(
            f"Период чтения выбранных каналов: {seconds:g} с (2 с × число Slave devices)."
        )

    def _set_waveform_capture(self, enabled: bool):
        if self.worker and self.worker.isRunning():
            self.worker.set_waveform_capture_enabled(enabled)
        if enabled and not any(self.waveform_panel.selected_channels()):
            self.waveform_panel.status_label.setText("Пуск принят · сначала выберите каналы осциллограмм.")
        elif enabled:
            self.waveform_panel.status_label.setText("Пуск: выбранные каналы будут читаться в следующем цикле.")

    def _set_phasor_compensation_capture(self, enabled: bool):
        if self.worker and self.worker.isRunning():
            self.worker.set_phasor_compensation_capture_enabled(enabled)

    def request_register_scan(self):
        if self.register_bulk_active or self.register_write_pending:
            self.register_scan_status.setText("Дождитесь завершения текущей записи.")
            return False
        if not self.worker or not self.worker.isRunning():
            self.register_scan_status.setText("Сначала подключитесь к фильтру на вкладке «Подключение».")
            return False
        self.register_scan_button.setEnabled(False)
        self.register_scan_button.setText("Чтение карты…")
        self.register_scan_status.setText("Запрос принят. На активной вкладке чтение карты выполняется без фонового опроса остальных разделов.")
        self.filter_scan_requested = True
        if hasattr(self, "filter_refresh_button"):
            self.filter_refresh_button.setEnabled(False)
        self.register_read_keys.clear()
        self.register_read_values.clear()
        self.worker.request_register_scan()
        return True

    def _filter_register_cache_fresh(self, max_age: float | None = None) -> bool:
        if not self.register_scan_updated_at:
            return False
        age_limit = max_age if max_age is not None else max(5.0, float(self.interval.value()) * 2.0)
        return (time.monotonic() - self.register_scan_updated_at) <= age_limit

    def _filter_comp_rate_cache_fresh(self, max_age: float | None = None) -> bool:
        if not self.filter_comp_rate_updated_at:
            return False
        age_limit = max_age if max_age is not None else max(5.0, float(self.interval.value()) * 2.0)
        return (time.monotonic() - self.filter_comp_rate_updated_at) <= age_limit

    def on_register_range_read_completed(self, request: dict, success: bool, message: str):
        if request.get("purpose") in ("global_angles_open", "comp_current_settings"):
            return
        if request.get("purpose") == "mode3_reset_snapshot":
            self._filter_finish_mode3_reset(request, success, message)
            return
        if request.get("purpose") == "angle_source_snapshot":
            self._filter_finish_angle_snapshot(request, success, message)
            return
        batch = getattr(self, "filter_pending_comp_rate_batch", None)
        if not batch:
            return
        self.register_bulk_active = False
        self._set_register_editors_enabled()
        if self.pages.currentIndex() != 5:
            self.filter_pending_comp_rate_batch = None
            return
        if not success:
            self.filter_pending_comp_rate_batch = None
            self.filter_status_label.setText(message + " Запись отменена; автоматический повтор не выполнялся.")
            self._log("ERROR", message)
            return
        values = list(request.get("values") or [])
        address = int(request.get("address", 0))
        quantity = int(request.get("quantity", 0))
        if len(values) != quantity:
            self.filter_pending_comp_rate_batch = None
            self.filter_status_label.setText(
                f"Адресное чтение FC03 неполное: {len(values)}/{quantity} регистров. Запись отменена."
            )
            return
        for offset, word in enumerate(values):
            self.register_scan_values[f"FC03:{address + offset:04X}"] = int(word)
            self.register_scan_values[f"FC04:{address + offset:04X}"] = int(word)
        for index, harmonic in enumerate(FILTER_HARMONICS):
            record = self._filter_record_for("Comp_Degree", harmonic)
            if not record:
                continue
            number = struct.unpack(">f", struct.pack(">HH", int(values[index * 2]), int(values[index * 2 + 1])))[0]
            if not math.isfinite(number) or not 0.0 <= number <= 110.0:
                self.filter_pending_comp_rate_batch = None
                self.filter_status_label.setText(f"Адресное чтение вернуло недостоверный Comp.Rate H{harmonic}; запись отменена.")
                return
            key = self._filter_record_key(record)
            self.register_read_keys.add(key)
            self.register_read_values[key] = number
        self.filter_comp_rate_updated_at = time.monotonic()
        self._log("INFO", f"Адресное FC03 0x{address:04X}, {quantity} регистров: {request.get('duration_seconds', 0):.3f} с")
        if batch:
            self.filter_pending_comp_rate_batch = None
            batch["pre_read_seconds"] = float(request.get("duration_seconds", 0.0))
            self.register_bulk_active = True
            self._set_register_editors_enabled()
            self._filter_execute_comp_rate_batch(batch)

    def on_register_scan_progress(self, message: str):
        self.register_scan_status.setText(message)

    def on_register_scan_completed(self, values: dict, summary: str):
        if summary == "Чтение карты остановлено при смене вкладки.":
            self.register_scan_button.setText("Прочитать доступные регистры")
            self.filter_scan_requested = False
            self._set_register_editors_enabled()
            self.register_scan_status.setText(summary)
            return
        if summary.startswith("Данные вкладки «Настройка фильтра»"):
            self.register_scan_values.update(values)
        else:
            self.register_scan_values = dict(values)
        self.register_scan_updated_at = time.monotonic()
        self.filter_comp_rate_updated_at = self.register_scan_updated_at
        updated = 0
        for item, record in self.register_value_items:
            function = str(record.get("function", ""))
            family = "FC02" if "FC02" in function else "FC04" if "FC03/FC04" in function else None
            try:
                address = int(str(record["address"]), 16)
                byte_count = int(record.get("bytes", 0))
            except (KeyError, TypeError, ValueError):
                family = None; address = 0; byte_count = 0
            if family is None or byte_count <= 0 or not record.get("data_type"):
                item.setText(5, "Нет формата данных")
                continue
            quantity = 1 if family == "FC02" else max(1, (byte_count + 1) // 2)
            raw = [values.get(f"{family}:{address + i:04X}") for i in range(quantity)]
            if any(value is None for value in raw):
                if summary.startswith("Данные вкладки «Настройка фильтра»"):
                    continue
                item.setText(5, "Не прочитано")
                continue
            if "W" in str(record.get("access", "")).upper():
                self.register_read_keys.add((str(record.get("sheet", "")), str(record.get("address", ""))))
            if family == "FC02":
                rendered = "1 · ВКЛ" if raw[0] else "0 · ВЫКЛ"
                tooltip = rendered
            else:
                words = [int(value) for value in raw]
                dtype = str(record.get("data_type", ""))
                if "Float32" in dtype and len(words) >= 2:
                    try:
                        number = struct.unpack(">f", struct.pack(">HH", words[0], words[1]))[0]
                        if number == number and abs(number) < 1e9:
                            rendered = f"{number:.6g}" + (f" {record['unit']}" if record.get("unit") else "")
                            if "W" in str(record.get("access", "")).upper():
                                self.register_read_values[(str(record.get("sheet", "")), str(record.get("address", "")))] = number
                        else:
                            rendered = f"0x{words[0]:04X} 0x{words[1]:04X}"
                    except (OverflowError, struct.error):
                        rendered = f"0x{words[0]:04X} 0x{words[1]:04X}"
                elif "Integer 16-bit" in dtype:
                    rendered = str(words[0])
                elif "bit field" in dtype.lower() and len(words) >= 2:
                    rendered = f"0x{words[0]:04X}{words[1]:04X}"
                    if "W" in str(record.get("access", "")).upper():
                        try:
                            self.register_read_values[(str(record.get("sheet", "")), str(record.get("address", "")))] = decode_mode_mask(words)
                        except ValueError:
                            pass
                elif "Byte array" in dtype:
                    shown = " ".join(f"{word:04X}" for word in words[:8])
                    rendered = f"{len(words)} рег. · {shown}{' …' if len(words) > 8 else ''}"
                else:
                    rendered = " ".join(f"0x{word:04X}" for word in words[:8])
                tooltip = "Сырые слова Modbus: " + " ".join(f"0x{word:04X}" for word in words)
            item.setText(5, rendered); item.setToolTip(5, tooltip); updated += 1
            numeric = re.match(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?", rendered)
            if numeric:
                try:
                    self._refresh_register_editor_value(item, record, float(numeric.group(0)))
                except ValueError:
                    pass
        self.register_scan_button.setText("Прочитать доступные регистры")
        self.register_scan_button.setEnabled(
            bool(self.worker and self.worker.isRunning()
                 and getattr(self, "_connection_state", None) == "connected"
                 and not self.register_bulk_active and not self.register_write_pending)
        )
        self._set_register_editors_enabled()
        self.register_scan_status.setText(summary + f" · отображено полей: {updated}")
        self._log("INFO", summary)
        self.filter_scan_requested = False
        self._filter_refresh_from_registers()
        if hasattr(self, "filter_status_label") and not getattr(self, "filter_pending_proposals", None):
            self.filter_status_label.setText(summary)
        self._filter_start_proposals_after_scan()

    def on_error(self, message: str):
        self.connection_status.setText(f"Ошибка связи: {message}"); self._log("ERROR", message)
        self.alarm_summary.setText("Нет актуальной связи · последнее состояние аварий сохранено на экране")
        self.alarm_summary.setStyleSheet("color:#f4bd4f;background:#302a20;border:1px solid #65512d;padding:10px 12px;border-radius:6px;font-weight:600")

    def _update_alarm_journal(self, status_bits: list[bool]):
        alarm_names = {
            24: "Неисправность ограничителя перенапряжения",
            40: "Короткое замыкание инвертора",
            41: "Аномальный выходной ток",
            42: "Неисправность вспомогательного питания",
            43: "Неисправность предохранителя",
            44: "Неисправность вентилятора",
            45: "Перегрев инвертора",
            46: "Ошибка настройки коэффициента ТТ",
            47: "Перегрузка инвертора",
            48: "Системная неисправность",
            49: "Аномальная частота сети",
            50: "Аномальное напряжение сети",
            51: "Нарушение чередования фаз",
            52: "Несовместимость ПО управления",
            53: "Ошибка настройки параметров контроллера",
            54: "Ошибка настройки параметров монитора",
            55: "Ошибка чтения мощности",
            56: "Аварийный останов EPO",
            57: "Аномальный дифференциальный ток шины",
            58: "Ошибка калибровки нуля ТТ",
            59: "Ошибка связи с модулем",
            60: "Несовместимость ПО модуля",
        }
        states = {bit: bool(status_bits[bit]) for bit in alarm_names if bit < len(status_bits)}
        current = {bit for bit, active in states.items() if active}
        if self.last_alarm_states is None:
            for bit in sorted(current):
                self._append_alarm_history(alarm_names[bit], "Активна при первом чтении")
        else:
            for bit in sorted(current - self.active_alarm_bits):
                self._append_alarm_history(alarm_names[bit], "Авария активирована")
            for bit in sorted(self.active_alarm_bits - current):
                self._append_alarm_history(alarm_names[bit], "Авария сброшена")
        self.last_alarm_states = states
        self.active_alarm_bits = current
        self.active_alarm_table.setRowCount(0)
        for bit in sorted(current):
            row = self.active_alarm_table.rowCount(); self.active_alarm_table.insertRow(row)
            self.active_alarm_table.setItem(row, 0, QTableWidgetItem(alarm_names[bit]))
            self.active_alarm_table.setItem(row, 1, QTableWidgetItem("АКТИВНАЯ"))
        if current:
            self.alarm_summary.setText(f"Активных аварий: {len(current)}")
            self.alarm_summary.setStyleSheet("color:#ff8177;background:#392522;border:1px solid #75443f;padding:10px 12px;border-radius:6px;font-weight:600")
        else:
            self.alarm_summary.setText("Аварийные сигналы не активны · последнее чтение получено")
            self.alarm_summary.setStyleSheet("color:#50d69a;background:#173b35;border:1px solid #2b665a;padding:10px 12px;border-radius:6px;font-weight:600")

    def _append_alarm_history(self, name: str, change: str):
        row = 0; self.alarm_history_table.insertRow(row)
        for col, value in enumerate((datetime.now().strftime("%d.%m.%Y %H:%M:%S"), name, change)):
            self.alarm_history_table.setItem(row, col, QTableWidgetItem(value))

    def on_finished(self):
        self._comp_clear_queue()
        if getattr(self,"_comp_points_active",None) is not None:
            self._comp_points_finished("Связь прервана: проверьте Comp. Rate на фильтре")
        if getattr(self, "_csv_export_pending", False):
            self._csv_export_pending = False
            self.filter_csv_button.setText("Экспорт настроек CSV")
            self.filter_csv_button.setEnabled(True)
            if not getattr(self, "_closing", False):
                QMessageBox.warning(self, "Экспорт CSV", "Связь прервана. Файл не сохранён.")
        if getattr(self,"mode3_auto_busy",None) is not None:
            self._mode3_auto_mark(self.mode3_auto_busy,False)
            self.mode3_auto_busy=None
            self.filter_harmonic_table.setEnabled(True)
            QMessageBox.warning(self,"MODE3 Auto","Связь прервана. Проверьте состояние MODE3 на дисплее фильтра.")
        if getattr(self, "_closing", False):
            QTimer.singleShot(0, self.close)
            return
        self.connect_button.setEnabled(True); self.connect_button.setText("Проверить подключение")
        self.connect_button.setObjectName("primary"); self.connect_button.setStyleSheet("")
        if hasattr(self, "register_scan_button"):
            self.register_scan_button.setEnabled(False)
            self.register_scan_button.setText("Прочитать доступные регистры")

    def _log(self, level: str, message: str):
        if not self._poll_intervals_unlocked:
            return
        stamp = datetime.now().strftime("%H:%M:%S")
        row = self.event_table.rowCount(); self.event_table.insertRow(row)
        for col, text in enumerate((stamp, level, QApplication.instance().interface_language.translate(message))):
            item = QTableWidgetItem(text)
            item.setToolTip(text)
            self.event_table.setItem(row, col, item)

    def _save_settings(self):
        for key, value in (("host", self.host.text().strip()), ("port", self.port.value()), ("unit", self.unit.value()),
                           ("timeout", self.timeout.value()), ("interval", self.interval.value()), ("retries", self.retries.value())):
            self.settings.setValue(key, value)
        self.settings.sync()

    def stop_worker(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()

    def closeEvent(self, event):
        if not getattr(self, "_closing", False):
            self._closing = True
            self.setEnabled(False)
            for timer in self.findChildren(QTimer):
                timer.stop()
            self.connection_status.setText("Завершение фонового опроса…")
            self.footer_state.setText("Завершение фонового опроса…")
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            event.ignore()
            return
        if not getattr(self, "_skip_settings_save", False):
            self._save_settings()
        event.accept()
