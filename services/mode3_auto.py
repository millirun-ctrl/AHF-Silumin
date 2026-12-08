"""Exclusive, one-shot MODE3 trial using the existing FC04/FC16 map."""
import math
import time
from statistics import median
from services.filter_settings import mode_register, decode_mode_mask, encode_mode_mask, decode_spectrum_byte
from services.histogram_codec import decode_float32_be

DEFAULTS = dict(baseline=1.5, duration=3., interval=0.25, consecutive=3., grid_pct=10., grid_abs=2.5, thdi_pct=5., thdi_abs=2.5, load_pct=10., load_abs=1., fast_growth_abs=70.)

def exceeds(old, new, pct, absolute, symmetric=False):
    delta = abs(new-old) if symmetric else new-old
    return delta > 0 and delta >= absolute and delta >= abs(old)*pct/100

def trial(client, harmonic, enable, cfg, stopped):
    address, bit = mode_register(harmonic, 'mode3')
    flag = 1 << bit
    attempted = False
    def mask(): return decode_mode_mask(client.read_input_registers(address, 2))
    def write(on):
        old = mask(); target = old | flag if on else old & ~flag
        if old != target: client.write_multiple_registers(address, encode_mode_mask(target))
        actual = mask()
        if actual != target: raise RuntimeError('Запись MODE3 не подтверждена')
        return actual
    def floats(addr, n):
        raw = client.read_input_registers(addr, 2*n)
        if len(raw) != 2*n: raise RuntimeError('Неполные измерения')
        out = [decode_float32_be(raw[i:i+2]) for i in range(0,len(raw),2)]
        if any(not math.isfinite(v) or v < 0 for v in out): raise RuntimeError('Недостоверные измерения')
        return out
    def sample():
        if stopped(): raise RuntimeError('Операция прервана')
        if not client.read_discrete_inputs(1,1)[0]: raise RuntimeError('Фильтр остановлен')
        if abs(floats(0x2022,1)[0]-ct) >= .01: raise RuntimeError('Схема ТТ изменилась')
        blocks = [client.read_input_registers(a,40) for a in (0xBF0,0xC18,0xC40)]
        if any(len(b)!=40 for b in blocks): raise RuntimeError("Неполный спектр GRID")
        grid = [decode_spectrum_byte(b,harmonic-1) for b in blocks]
        return grid + floats(0x2E,3) + floats(0,3)
    def collect(seconds, check=None):
        start=time.monotonic(); rows=[]
        while time.monotonic()-start < seconds:
            row=sample(); rows.append(row)
            if check: check(row)
            remaining=seconds-(time.monotonic()-start)
            if remaining>0: time.sleep(min(cfg['interval'],remaining))
        if len(rows)<int(cfg['consecutive']): raise RuntimeError('Недостаточно измерений')
        return rows
    try:
        if not enable: return False, write(False), 'MODE3 отключён.', False
        if mask() & flag: return False, mask(), 'MODE3 уже включён вручную. Сначала отключите его для проверки.', True
        ct=floats(0x2022,1)[0]
        if min(abs(ct),abs(ct-1))>=.01: raise RuntimeError('Неизвестная схема ТТ')
        rows=collect(cfg['baseline']); base=list(map(median,zip(*rows)))
        # Do not enable against an unstable baseline (same configured tolerances).
        for i, old in enumerate(base):
            key='grid' if i<3 else 'thdi' if i<6 else 'load'
            if sum(exceeds(old,row[i],cfg[key+'_pct'],cfg[key+'_abs'],True) for row in rows) >= max(2, (len(rows)+1)//2):
                raise RuntimeError(f'Нестабильные исходные измерения {key.upper()} L{i%3+1}; повторите проверку')
        counts=[0]*9; reasons=[]; bad_cycles=0; last_bad=[]
        def check(row):
            nonlocal bad_cycles, last_bad
            last_bad=[]
            fast_limit = cfg.get("fast_growth_abs", DEFAULTS["fast_growth_abs"])
            fast = [f'{"GRID" if i<3 else "THDI"} L{i%3+1}: {old:g} → {new:g}' for i,(old,new) in enumerate(zip(base[:6],row[:6])) if new-old > fast_limit]
            if fast:
                raise RuntimeError(f"Быстрое отключение: рост более {fast_limit:g}: " + "; ".join(fast))
            for i,(old,new) in enumerate(zip(base,row)):
                key='grid' if i<3 else 'thdi' if i<6 else 'load'
                bad=exceeds(old,new,cfg[key+'_pct'],cfg[key+'_abs'],i>=6)
                counts[i]=counts[i]+1 if bad else 0
                if bad:
                    last_bad.append(f'{key.upper()} L{i%3+1}: {old:g} → {new:g}')
                if counts[i]>=int(cfg['consecutive']):
                    reasons.extend(last_bad)
            bad_cycles = bad_cycles+1 if last_bad else 0
            if bad_cycles >= int(cfg['consecutive']):
                reasons.extend(last_bad)
            if reasons:
                raise RuntimeError('Устойчивое ухудшение сети или изменение нагрузки: '+ '; '.join(dict.fromkeys(reasons)))
        attempted=True; write(True)
        collect(cfg['duration'],check)
        if last_bad:
            raise RuntimeError('К концу проверки стабильность не подтверждена: '+ '; '.join(last_bad))
        actual=mask()
        if not actual & flag: raise RuntimeError('MODE3 изменён извне')
        return True,actual,'Проверка завершена: MODE3 оставлен включённым.',False
    except Exception as exc:
        try:
            actual=write(False) if attempted else mask()
            return False,actual,f'{exc}. '+('Отключение подтверждено.' if attempted else 'Проверка не выполнена.'),True
        except Exception as rollback:
            return False,None,f'{exc}. Состояние MODE3 неизвестно: {rollback}. Проверьте фильтр на дисплее.',True
