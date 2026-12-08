import math
import time
from services.filter_settings import phase_angle_register, mode_register, decode_mode_mask, encode_float32
from services.histogram_codec import decode_float32_be
from services.filter_live import spectrum_rows


def optimize(client,cfg,stop,emit):
    h=cfg['harmonics'][0]; addr=phase_angle_register(h)
    lo,hi=round(cfg['low']*10),round(cfg['high']*10); n=cfg['points']
    if not -1800<=lo<hi<=1800 or not 4<=n<=hi-lo+1: raise ValueError('Invalid angle range or point count')
    step=round(cfg.get("step",.2)*10)
    if step<1: raise ValueError("Invalid fine step")
    def floats(a,n):
        w=client.read_input_registers(a,2*n)
        if len(w)!=2*n: raise RuntimeError('Incomplete read')
        v=[decode_float32_be(w[i:i+2]) for i in range(0,len(w),2)]
        if not all(math.isfinite(x) for x in v): raise RuntimeError('Invalid measurement')
        return v
    nominal=floats(0x2006,1)[0]; original=floats(addr,1)[0]; changed=False
    if nominal<=0 or abs(original)>180: raise RuntimeError('Invalid capacity or angle')
    def guard():
        if stop(): raise InterruptedError('Cancelled')
        s=client.read_discrete_inputs(0,75)
        if len(s)<75 or not s[1] or any(s[23:]): raise RuntimeError('Filter stopped or fault')
        if abs(floats(0x2022,1)[0]-1)>.001: raise RuntimeError('CT Load required')
        for m in ('mode1','mode2','mode3'):
            a,b=mode_register(h,m)
            if bool(decode_mode_mask(client.read_input_registers(a,2))&(1<<b)) != (m=='mode1'): raise RuntimeError('MODE1 required')
        v=floats(0x52,3)
        if min(v)<0 or max(v)>nominal: raise RuntimeError('Filter current limit')
    def write(x):
        client.write_multiple_registers(addr,encode_float32(x)); actual=floats(addr,1)[0]
        if abs(actual-x)>.002: raise RuntimeError('Angle write not verified')
        emit(f'ANGLEBACK H{h} {actual:.3f}')
    def sample():
        guard(); blocks=[client.read_input_registers(a,40) for a in (0xBF0,0xC18,0xC40)]
        if any(len(b)!=40 for b in blocks): raise RuntimeError('Incomplete spectrum')
        row=spectrum_rows('grid',blocks)[h]
        emit(f'H{h}: GRID L1={row[0]} L2={row[1]} L3={row[2]} mean={row[3]:.2f}')
        return row[3]
    def probe(t):
        nonlocal changed
        guard(); changed=True; write(t/10)
        end=time.monotonic()+cfg['settle']
        while True:
            guard(); left=end-time.monotonic()
            if left<=0: break
            time.sleep(min(.5,left))
        y=sample(); emit(f'H{h}: {t/10:.1f}° | GRID {y:.2f}'); return y
    try:
        base=sample(); values={}
        coarse = [-20,-10,10,20] if (lo,hi,n)==(-20,20,4) else [round(lo+(hi-lo)*i/(n-1)) for i in range(n)]
        for t in coarse:
            values[t]=probe(t)
        best=min(values,key=lambda t:(values[t],abs(t/10-original)))
        # Explore both adjacent steps, then continue only downhill.
        for _ in range(min(100, (hi-lo)//step+1)):
            for t in (max(lo,best-step),min(hi,best+step)):
                if lo<=t<=hi and t not in values: values[t]=probe(t)
            better=min((t for t in (max(lo,best-step),best,min(hi,best+step)) if t in values),key=lambda t:(values[t],t!=best))
            if values[better]>=values[best]: break
            best=better
        if values[best]<base:
            final=probe(best)
            if final<base: return f'ANGLE_OK H{h}: {best/10:.1f}° | GRID {base:.2f} → {final:.2f}'
        write(original)
        return f'ANGLE_NO H{h}: GRID {base:.2f}; original angle restored'
    except Exception as exc:
        if changed:
            try: write(original)
            except Exception as err: raise RuntimeError(f'{exc}; angle restore NOT verified: {err}') from exc
        raise
