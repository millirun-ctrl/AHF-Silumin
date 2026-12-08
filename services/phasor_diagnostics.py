"""Human-readable diagnostics for the phasor's existing RMS Modbus reads."""
from __future__ import annotations

import math
import struct
from datetime import datetime
from typing import Any


def _timestamp(value: Any) -> str:
    try:
        if value is None:
            return "—"
        return datetime.fromtimestamp(float(value)).astimezone().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    except (TypeError, ValueError, OSError, OverflowError):
        return "—"


def _decode_float32(words: list[Any], offset: int) -> tuple[float | None, str]:
    pair = words[offset:offset + 2]
    if len(pair) != 2 or any(not isinstance(word, int) or not 0 <= word <= 0xFFFF for word in pair):
        return None, "декодирование невозможно: нет полной пары 16-битных слов"
    try:
        value = struct.unpack(">f", struct.pack(">HH", *pair))[0]
    except (ValueError, TypeError, OverflowError, struct.error) as exc:
        return None, f"ошибка Float32: {exc}"
    if not math.isfinite(value):
        return None, "значение Float32 некорректно (NaN/Inf)"
    return value, "Float32 IEEE-754, порядок слов Big-Endian"


def _raw_registers_text(words: list[Any], address: int) -> str:
    if not words:
        return "  Сырые регистры: ответ отсутствует"
    lines = ["  Сырые регистры (адрес: значение):"]
    for start in range(0, len(words), 8):
        chunk = words[start:start + 8]
        lines.append("    " + "  ".join(
            f"0x{address + start + index:04X}={word:04X}" if isinstance(word, int)
            else f"0x{address + start + index:04X}=н/д"
            for index, word in enumerate(chunk)
        ))
    return "\n".join(lines)


def format_phasor_diagnostics(bundle: dict | None, ct_side: str | None = None) -> str:
    """Summarize RMS requests and experimental waveform fitting, without I/O."""
    if not bundle:
        return "Нет полученной выборки фазора. Подключитесь к устройству и дождитесь цикла опроса."

    diagnostics = bundle.get("phasor_read_diagnostics") or {}
    requests = diagnostics.get("requests") or []
    lines = [
        "Диагностика источников фазора",
        f"Устройство: {bundle.get('device_ip') or 'не указано'} · цикл: {bundle.get('phasor_cycle_number', '—')}",
        f"Выборка: {_timestamp(bundle.get('measured_at'))}",
        f"Waveform capture: {_timestamp(bundle.get('waveform_measured_at'))} · частота считана: "
        f"{', '.join(_timestamp(value) for value in (bundle.get('frequency_read_at') or [])) or '—'}",
        "",
        "Запросы RMS (из штатного цикла; повторных запросов при открытии окна нет):",
    ]
    request_by_base = {item.get("address"): item for item in requests}
    for request in requests:
        address = request.get("address", 0)
        sent = _timestamp(request.get("sent_at"))
        received = _timestamp(request.get("received_at"))
        state = "ОТВЕТ ПОЛУЧЕН" if request.get("success") else "ОШИБКА / НЕТ ОТВЕТА"
        lines.extend([
            f"\n{request.get('source', 'Источник')}: {state}",
            f"  Запрос: {request.get('function', 'FC?')} 0x{address:04X}, количество {request.get('quantity', '—')} регистров",
            f"  Время отправки: {sent} · получения: {received}",
        ])
        if request.get("error"):
            lines.append(f"  Причина: {request['error']}")
        lines.append(_raw_registers_text(request.get("raw_registers") or [], address))

    lines.extend(["", "Декодирование RMS:"])
    active_side = ct_side or bundle.get("ct_side")
    current_source = "Grid Current" if active_side == "grid" else "Load Current" if active_side == "load" else "не определён"
    lines.append(f"Источник тока по CT Location: {current_source}")

    def show_value(title: str, function: str, base: int, quantity: int, address: int):
        request = request_by_base.get(base)
        if not request or not request.get("success"):
            reason = request.get("error") if request else "запрос не найден в диагностике"
            lines.append(f"  {title} 0x{address:04X}: НЕ ПОЛУЧЕНО · {reason or 'ответ отсутствует'}")
            return
        words = request.get("raw_registers") or []
        offset = address - base
        value, decode_status = _decode_float32(words, offset)
        raw = words[offset:offset + 2]
        raw_text = " ".join(f"0x{word:04X}" for word in raw if isinstance(word, int)) or "—"
        if value is None:
            lines.append(f"  {title} {function} 0x{address:04X}: НЕ ДЕКОДИРОВАНО · {raw_text} · {decode_status}")
        else:
            lines.append(f"  {title} {function} 0x{address:04X}: {value:.6g} · raw {raw_text} · {decode_status}")

    for phase, address in zip(("U L1", "U L2", "U L3"), (0x0076, 0x0078, 0x007A)):
        show_value(phase, "FC03", 0x0076, 18, address)
    current_registers = ((0x0028, 0x002A, 0x002C) if active_side == "grid"
                         else (0x0000, 0x0002, 0x0004) if active_side == "load" else ())
    function, base = ("FC04", 0x0000)
    for index, address in enumerate(current_registers, start=1):
        show_value(f"I L{index}", function, base, 100, address)
    if not current_registers:
        lines.append("  I L1/L2/L3: не декодировано · CT Location не определён, отображение RMS требует выбранной ветви")

    sine_fit = bundle.get("sine_fit") or {}
    lines.extend(["", "Экспериментальная синусоидальная аппроксимация waveform:"])
    lines.append(f"  Fs: {sine_fit.get('sample_rate_hz', '—')} Гц; частоты f берутся из регистров 0x007C/0x007E/0x0080.")
    for group, title in (("voltage", "U"), ("current", "I")):
        fit = sine_fit.get(group) or {}
        channels = fit.get("channels") or {}
        lines.append(f"  Группа {title}: {fit.get('status', 'нет выборки')} · {fit.get('reason', 'осциллограмма ещё не прочитана')}")
        for phase in ("L1", "L2", "L3"):
            item = channels.get(phase) or {}
            if not item:
                lines.append(f"    {title} {phase}: данных нет")
                continue
            lines.append(
                f"    {title} {phase}: addr={item.get('register_address', '—')} · {item.get('register_count', '—')} рег. · "
                f"N={item.get('sample_count', 0)} · f={item.get('frequency_hz', '—')} Гц · "
                f"T={item.get('expected_period_ms', '—')} мс · буфер={item.get('buffer_duration_ms', '—')} мс / "
                f"{item.get('expected_cycles_in_buffer', '—')} периода · Fs={item.get('sample_rate_hz', sine_fit.get('sample_rate_hz', '—'))} Гц · "
                f"Δt частота/захват={item.get('frequency_waveform_delta_ms', '—')} мс · "
                f"A={item.get('A', '—')} B={item.get('B', '—')} C={item.get('C', '—')} · "
                f"φ-кандидат={item.get('phase_candidate_deg', item.get('phase_deg', '—'))}° · "
                f"φ-принятая={item.get('phase_deg', '—')}° · старый одно-периодный кандидат="
                f"{item.get('legacy_single_period_phase_deg', '—')}° · остаток={item.get('residual_rms_counts', '—')} · "
                f"R²={item.get('explained_fraction', '—')} · SNR={item.get('snr_db', '—')} дБ · "
                f"уникальных={item.get('unique_sample_count', '—')} · клиппинг={item.get('clipped_sample_count', '—')} · "
                f"Δφ окна 64/64={item.get('window_phase_delta_deg', '—')}° · "
                f"статус={item.get('status', '—')} ({item.get('reason', '')})"
            )
            frequency_read_at = item.get("frequency_read_at") or []
            lines.append(
                f"      время частоты: {_timestamp(frequency_read_at[0] if len(frequency_read_at) > 0 else None)} → "
                f"{_timestamp(frequency_read_at[1] if len(frequency_read_at) > 1 else None)}"
            )
            meta = item.get("read_metadata") or {}
            lines.append(
                f"      запрос: отправка {_timestamp(meta.get('sent_at'))}, приём {_timestamp(meta.get('received_at'))}, "
                f"длительность {meta.get('duration_ms', '—')} мс, успех={meta.get('success', False)}, ошибка={meta.get('error') or 'нет'}"
            )
            raw = item.get("raw_registers") or []
            if raw:
                lines.append("      raw HEX: " + " ".join(f"{word:04X}" for word in raw if isinstance(word, int)))
            samples = item.get("samples") or []
            if samples:
                lines.append("      первые 64 Uint8: " + " ".join(str(value) for value in samples[:64]))
                lines.append("      следующие 64 Uint8: " + " ".join(str(value) for value in samples[64:128]))
    lines.extend([
        "",
        "Статус источников углов:",
        "  Углы waveform — экспериментальная синусоидальная аппроксимация, не заводское измерение.",
        "  I относительно U скрыт до подтверждения общего синхронного захвата.",
        "  Не использовать 0x250E/0x2510/0x2512: в карте это phase angle offset (настройки), а не измеренные углы.",
    ])
    return "\n".join(lines)
