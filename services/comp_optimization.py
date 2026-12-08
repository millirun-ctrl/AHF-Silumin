"""Experimental, offline fit of three operator-entered spectrum samples."""
import math


def fit(points):
    p = sorted(points)
    if len(p) != 3 or len({x for x, _ in p}) != 3:
        raise ValueError('Нужны три различных значения Comp. Rate')
    if any(not math.isfinite(x) or not math.isfinite(y) or not 0 <= x <= 100 or y < 0 for x,y in p):
        raise ValueError('Недопустимые значения')
    (x1,y1),(x2,y2),(x3,y3)=p
    best=min(p,key=lambda t:t[1])[0]
    s1=(y2-y1)/(x2-x1); s2=(y3-y2)/(x3-x2)
    a=(s2-s1)/(x3-x1)
    if a <= 0 or a*(x3-x1)**2 < max(1, .02*max(y1,y2,y3)):
        return best, False
    x=(x1+x2-s1/a)/2
    return (x, True) if x1 <= x <= x3 else (best, False)


def spectrum_current(spectrum, harmonic, rms, thdi, tolerance=3.0):
    """Experimental percent-of-H1 interpretation; never writes equipment."""
    if len(spectrum) != 80 or any(not isinstance(v, int) or not 0 <= v <= 255 for v in spectrum):
        raise ValueError('Ожидается 80 байт спектра')
    if not 99 <= spectrum[0] <= 101:
        raise ValueError(f'H1={spectrum[0]}%: ожидается 99–101%')
    if any(spectrum[60:]):
        raise ValueError('Ненулевые дополнительные байты спектра 61–80')
    if 255 in spectrum[:60]:
        raise ValueError(f'Насыщение спектра H{spectrum[:60].index(255)+1}: 255')
    if not 2 <= harmonic <= 50 or not all(math.isfinite(v) and v >= 0 for v in (rms, thdi, tolerance)) or rms == 0:
        raise ValueError('Недопустимые измерения')
    calculated = math.sqrt(sum(v*v for v in spectrum[1:60]))
    if abs(calculated-thdi) > tolerance:
        raise ValueError(f'Расхождение THDI: {calculated:.2f} / {thdi:.2f} %')
    return rms / math.sqrt(1+(thdi/100)**2)*spectrum[harmonic-1]/100


def read_spectrum_csv(path):
    import csv
    channels = {f'Grid_L{i}': {} for i in (1,2,3)}
    with open(path, encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            name = row['channel']
            if name not in channels: continue
            offset = int(row['offset']); word = int(row['register_dec'])
            if offset in channels[name] or not 0 <= word <= 65535:
                raise ValueError('Некорректный блок CSV')
            channels[name][offset] = word
    from services.histogram_codec import registers_to_bytes
    if any(set(c) != set(range(40)) for c in channels.values()):
        raise ValueError('Неполный спектр GRID')
    return [registers_to_bytes([c[i] for i in range(40)]) for c in channels.values()]
