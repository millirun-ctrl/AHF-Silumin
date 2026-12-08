"""One-shot measured characteristic, using the existing serialized TCP worker."""
import math
import time
from services.filter_settings import mode_register, decode_mode_mask, encode_float32
from services.histogram_codec import decode_float32_be
from services.filter_live import spectrum_rows


def candidate(points, target):
    if target == 0:
        return min(points, key=lambda p:(p[1],p[0]))[0]
    choices = [x for x,y in points if y <= target]
    for (a,g),(b,k) in zip(points,points[1:]):
        if (g-target)*(k-target)<0:
            x=a+(target-g)*(b-a)/(k-g)
            choices.append(math.ceil(x) if k<g else math.floor(x))
    return min(choices) if choices else min(points,key=lambda p:(p[1],p[0]))[0]


def optimize(client,cfg,stop,emit):
    h=cfg['harmonics'][0]; addr=0x2A00+2*(h-2)
    lo,hi,n=cfg['low'],cfg['high'],cfg['points']
    if not 0<=lo<hi<=110 or not 2<=n<=hi-lo+1: raise ValueError('Некорректный диапазон или число точек (шаг 1%)')
    def floats(a,n):
        w=client.read_input_registers(a,2*n)
        if len(w)!=2*n: raise RuntimeError('Неполное чтение')
        v=[decode_float32_be(w[i:i+2]) for i in range(0,len(w),2)]
        if not all(math.isfinite(x) and x>=0 for x in v): raise RuntimeError('Недостоверные данные')
        return v
    nominal=floats(0x2006,1)[0]
    if nominal<=0: raise RuntimeError('Номинальный ток недостоверен')
    original=floats(addr,1)[0]; changed=False
    class Overload(RuntimeError): pass
    def state():
        if stop(): raise InterruptedError('Подбор остановлен')
        s=client.read_discrete_inputs(0,75)
        if len(s)<75 or not s[1] or any(s[23:]): raise RuntimeError('Фильтр остановлен или авария')
        if abs(floats(0x2022,1)[0]-1)>.001: raise RuntimeError('Требуется CT Load')
        for m in ('mode1','mode2','mode3'):
            a,b=mode_register(h,m)
            if bool(decode_mode_mask(client.read_input_registers(a,2))&(1<<b)) != (m=='mode1'): raise RuntimeError('Требуется MODE1 без MODE2/3')
    def currents():
        v=floats(0x52,3)
        if max(v)>nominal: raise Overload(f'Ток {max(v):.1f} > {nominal:.1f} А')
        return v
    def write(x):
        client.write_multiple_registers(addr,encode_float32(x))
        actual=floats(addr,1)[0]
        if abs(actual-x)>.001: raise RuntimeError('Запись не подтверждена')
        emit(f'READBACK H{h} {actual:.2f}')
    def sample():
        state(); v=currents()
        blocks=[client.read_input_registers(a,40) for a in range(0xB78,0xC68,40)]
        g=spectrum_rows('grid',blocks[3:])[h]; l=spectrum_rows('load',blocks[:3])[h]
        emit(f'H{h}: GRID {g}, LOAD {l}, ток {v}, средний {sum(v)/3:.2f} А')
        return g[3]
    def probe(x):
        nonlocal changed
        state(); currents(); changed=True; write(x)
        deadline=time.monotonic()+cfg['settle']
        while True:
            state(); currents()
            left=deadline-time.monotonic()
            if left<=0: break
            time.sleep(min(.5,left))
        return sample()
    try:
        base=sample(); emit(f'H{h}: исходное {original}%, GRID {base:.2f}, номинал {nominal} А')
        points=[]
        for i in range(n):
            x=round(lo+(hi-lo)*i/(n-1)); points.append((x,probe(x)))
        x=candidate(points,cfg['target']); y=probe(x)
        return f'H{h}: {x}% | GRID {y:.2f} | задание {cfg["target"]:.2f} | ошибка {y-cfg["target"]:+.2f} | точки {points}'
    except Exception as exc:
        if changed:
            try:
                # Zero only the selected harmonic; do not restore a potentially unsafe rate.
                write(0)
            except Exception as err: raise RuntimeError(f'{exc}; обнуление НЕ подтверждено: {err}') from exc
            raise RuntimeError(f'{exc}; Comp. Rate = 0% подтверждено') from exc
        raise
