"""MODE1 compensation optimization, serialized by the existing TCP worker."""
import math
import time
from services.filter_settings import mode_register, decode_mode_mask, encode_float32
from services.histogram_codec import decode_float32_be, registers_to_bytes
from services.comp_optimization import spectrum_current


def optimize(client, cfg, stop, emit):
    def floats(fc, a, n):
        w = (client.read_input_registers if fc == 4 else client.read_holding_registers)(a, 2*n)
        return [decode_float32_be(w[i:i+2]) for i in range(0,2*n,2)]
    def modes(h):
        return tuple(bool(decode_mode_mask(client.read_holding_registers(a,2)) & (1<<b)) for a,b in (mode_register(h,m) for m in ('mode1','mode2','mode3')))
    def health():
        s=client.read_discrete_inputs(0,75)
        if not s[1] or any(s[23:]): raise RuntimeError('Фильтр остановлен или активен сигнал аварии')
        if abs(floats(3,0x2022,1)[0]-1)>.001: raise RuntimeError('Требуется CT Load')
        if max(floats(4,0x58,3)) >= cfg['capacity']: raise RuntimeError('Достигнут предел загрузки')
    def sample():
        health()
        g=floats(4,0x28,6); l=floats(4,0,6); u=floats(4,0x82,3)
        spectra=[registers_to_bytes(client.read_input_registers(a,40)) for a in range(0xB78,0xC68,40)]
        def currents(h, offset, v):
            values=[]
            for i in range(3):
                try: values.append(spectrum_current(spectra[offset+i],h,v[i],v[i+3],cfg.get('spectrum_tolerance',3)))
                except ValueError as exc: raise ValueError(f'{"GRID" if offset else "LOAD"} L{i+1}: {exc}') from exc
            return tuple(values)
        return dict(g=g,l=l,u=u,grid={h:currents(h,3,g) for h in cfg['harmonics']},load={h:currents(h,0,l) for h in cfg['harmonics']})
    def f(s,h): return sum(x*x for x in s['grid'][h])
    def stable(s,b,h):
        for a,z in zip(s['l']+list(s['load'][h]),b['l']+list(b['load'][h])):
            if abs(a-z)>max(.1,abs(z)*cfg['load']/100): return False
        return True
    def safe(s,b,h):
        return (all(a<=z+cfg['thdi'] for a,z in zip(s['g'][3:],b['g'][3:])) and all(a<=z+cfg['thdu'] for a,z in zip(s['u'],b['u'])) and all(a<=z+cfg['phase'] for a,z in zip(s['grid'][h],b['grid'][h])))
    def read(h): return floats(3,0x2A00+2*(h-2),1)[0]
    def write(h,x):
        if not 0<=x<=110: raise ValueError('CompRate range')
        if abs(read(h)-x)<.001: return
        client.write_multiple_registers(0x2A00+2*(h-2),encode_float32(x))
        if abs(read(h)-x)>.001: raise RuntimeError(f'H{h}: запись не подтверждена')
    def wait():
        end=time.monotonic()+cfg['settle']
        while time.monotonic()<end:
            if stop(): raise InterruptedError('Остановлено')
            health(); time.sleep(min(1,max(0,end-time.monotonic())))
    if cfg.get('inline'):
        from services.comp_adaptive import search
        from services.filter_live import spectrum_rows
        h=cfg['harmonics'][0]
        if modes(h)!=(True,False,False): raise RuntimeError('Требуется MODE1')
        original=read(h)
        def raw_sample():
            health()
            if modes(h)!=(True,False,False): raise RuntimeError('Требуется MODE1')
            g=floats(4,0x28,6); l=floats(4,0,6); u=floats(4,0x82,3)
            blocks=[client.read_input_registers(a,40) for a in range(0xB78,0xC68,40)]
            grid=spectrum_rows('grid',blocks[3:])[h][:3]; load=spectrum_rows('load',blocks[:3])[h][:3]
            cap=max(floats(4,0x58,3))
            if not all(math.isfinite(v) and v>=0 for v in (*g,*l,*u,cap)): raise RuntimeError('Недостоверные измерения')
            if cap>=cfg['capacity']: raise RuntimeError('Достигнут предел загрузки')
            return g,l,u,grid,load,cap
        emit(f'H{h}: проверка исходных данных')
        baseline=raw_sample()
        def measure():
            g,l,u,grid,load,cap=raw_sample()
            bg,bl,bu,bgrid,bload,_=baseline
            # Quantized spectrum bytes: allow one count of measurement variation.
            if any(abs(a-z)>max(.1,abs(z)*cfg['load']/100) for a,z in zip(l[:3],bl[:3])) or any(abs(a-z)>max(1,abs(z)*cfg['load']/100) for a,z in zip(load,bload)):
                raise RuntimeError('Изменение нагрузки')
            if any(a>z+cfg['thdi'] for a,z in zip(g[3:],bg[3:])) or any(a>z+cfg['thdu'] for a,z in zip(u,bu)) or any(a>z+max(1,cfg['phase']) for a,z in zip(grid,bgrid)):
                raise RuntimeError('Превышение защитного порога GRID')
            return grid,load,cap
        def guarded_write(h,x):
            if stop(): raise InterruptedError('Остановлено')
            health()
            if modes(h)!=(True,False,False): raise RuntimeError('Режим изменён')
            emit(f'H{h}: запись {x}%')
            write(h,x)
            emit(f'READBACK H{h} {read(h):.2f}')
        try:
            best,avg,path,reached=search(h,cfg,read,guarded_write,measure,wait,stop,emit)
            return f'H{h}: {original}% → {best}%; Grid mean {avg:.2f}; '+('Задание достигнуто' if reached else 'Лучшее найденное значение')+f'; CSV: {path}'
        except Exception as exc:
            try:
                if modes(h)!=(True,False,False): raise RuntimeError('Режим изменён')
                if not client.read_discrete_inputs(1,1)[0]: raise RuntimeError('Фильтр остановлен')
                write(h,original)
                emit(f'READBACK H{h} {read(h):.2f}')
            except Exception as err: raise RuntimeError(f'{exc}; откат не подтверждён: {err}') from exc
            raise RuntimeError(f'{exc}; исходное значение восстановлено') from exc
    if cfg.get('preview'):
        # Read-only estimate: triangle inequality gives a lower bound on
        # residual current, not a measured optimum or a phase estimate.
        baseline=sample()
        lines=['H;Current %;Candidate %;Status']
        for h in cfg['harmonics']:
            if stop(): break
            x=read(h)
            if modes(h)!=(True,False,False):
                lines.append(f'H{h};{x:.2f};;MODE1 only'); continue
            if f(baseline,h)<=cfg['floor']**2:
                lines.append(f'H{h};{x:.2f};;Below threshold'); continue
            # Without phase information there is no unique optimum.
            # 100% is the manufacturer nominal target, not a fitted result.
            candidate=min(cfg['high'],max(cfg['low'],100))
            lines.append(f'H{h};{x:.2f};{candidate:.0f};Nominal only / Номинал, не измеренный оптимум')
        return '\n'.join(lines)
    baseline=sample(); originals={}; results=[]; current=None; best=None
    try:
        for h in sorted(cfg['harmonics'],key=lambda h:f(baseline,h),reverse=True):
            if stop(): break
            if modes(h)!=(True,False,False): continue
            b=sample(); x=read(h)
            if not 0<=x<=110 or f(b,h)<=cfg['floor']**2: continue
            originals[h]=x; current=h; best=x
            points={x:f(b,h)}; base=points[x]; attempts=0
            def probe(y):
                nonlocal best, attempts
                y=int(max(cfg['low'],min(cfg['high'],round(y))))
                if y in points or attempts>=cfg.get("max_attempts",12): return
                attempts+=1
                if stop(): raise InterruptedError('Остановлено')
                health()
                if modes(h)!=(True,False,False): raise RuntimeError('Режим изменён')
                emit(f'H{h}: {y}%')
                write(h,y); wait(); values=[]
                for i in range(3):
                    if stop(): raise InterruptedError('Остановлено')
                    s=sample()
                    if not stable(s,b,h) or not safe(s,b,h) or not safe(s,baseline,h): raise RuntimeError('Изменение нагрузки или превышение защитного порога')
                    values.append(f(s,h))
                    if i<2: time.sleep(1)
                points[y]=sum(values)/len(values)
                if points[y]<points[best]: best=y
            if cfg.get("inline"):
                for y in (80,90,100): probe(y)
            else:
                for d in (-cfg['coarse'],cfg['coarse'],-2*cfg['coarse'],2*cfg['coarse']):
                    probe(x+d)
                    if len(points)>=3: break
            predicted=None
            fit_points = [(y,points[y]) for y in (80,90,100) if y in points] if cfg.get("inline") else sorted(points.items())
            if len(fit_points)==3:
                (a,p),(c,q),(d,r)=fit_points; s1=(q-p)/(c-a); s2=(r-q)/(d-c); k=(s2-s1)/(d-a)
                if k>0 and k*(d-a)**2>max(.01,base*.02):
                    v=(a+c-s1/k)/2
                    if a<=v<=d: predicted=round(v); probe(predicted)
            if cfg.get("inline") and best==80:
                for y in (70,60,50):
                    prev=best; probe(y)
                    if best==prev: break
            for _ in range(3):
                prev=best
                if prev-1>=cfg["low"]: probe(prev-1)
                if prev+1<=cfg["high"] and prev+1>=cfg["low"]: probe(prev+1)
                if best==prev: break
            if (base-points[best])/base*100<cfg['improvement']: best=x
            write(h,best); wait(); final=sample()
            if not stable(final,b,h) or not safe(final,b,h) or not safe(final,baseline,h) or (best!=x and f(final,h)>base*(1-cfg['improvement']/100)):
                best=x; write(h,x); wait(); final=sample()
            results.append(f'H{h}: {x}% → {best}%; F {base:.3f} → {f(final,h):.3f}; расчёт {predicted}')
            emit(results[-1]); current=None
        if not stop():
            final=sample()
            if any(not safe(final,baseline,h) for h in originals): raise RuntimeError('Итоговая проверка не пройдена')
        return '\n'.join(results) or 'Нет подходящих гармоник'
    except Exception as exc:
        targets={current:best} if isinstance(exc,InterruptedError) and current is not None else originals
        failures=[]
        for h,x in targets.items():
            try: write(h,x)
            except Exception as err: failures.append(f'H{h}: {err}')
        raise RuntimeError(str(exc)+ ('; Откат не подтверждён: '+', '.join(failures) if failures else '; откат подтверждён')) from exc
