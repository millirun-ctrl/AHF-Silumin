import math
import time
from services.filter_settings import encode_float32
from services.histogram_codec import decode_float32_be


def optimize(client, cfg, stop, emit):
    if 'balance_all' in cfg:
        return balance_all(client, cfg['balance_all'], stop, emit)
    addr = int(cfg['address'], 16)
    addresses = (0x2500, 0x250E, 0x2510, 0x2512)
    phase = addresses.index(addr)-1
    limit = 400 if phase < 0 else 1800
    lo, hi = round(cfg['low']*10), round(cfg['high']*10)
    n, step = cfg['points'], round(cfg['step']*10)
    if not (-limit <= lo < hi <= limit and 4 <= n <= hi-lo+1 and step >= 1):
        raise ValueError('Invalid angle settings')
    def floats(a,n):
        w=client.read_input_registers(a,2*n)
        if len(w)!=2*n: raise RuntimeError('Incomplete read')
        v=[decode_float32_be(w[i:i+2]) for i in range(0,len(w),2)]
        if not all(math.isfinite(x) for x in v): raise RuntimeError('Invalid measurement')
        return v
    nominal=floats(0x2006,1)[0]; original=floats(addr,1)[0]; changed=False
    if nominal<=0 or abs(original)>limit/10: raise RuntimeError('Invalid capacity or angle')
    def guard():
        if stop(): raise InterruptedError('Cancelled')
        s=client.read_discrete_inputs(0,75)
        if len(s)<75 or not s[1] or any(s[23:]): raise RuntimeError('Filter stopped or fault')
        v=floats(0x52,3)
        if min(v)<0 or max(v)>nominal: raise RuntimeError('Filter current limit')
    def write(x):
        client.write_multiple_registers(addr,encode_float32(x))
        actual=floats(addr,1)[0]
        if abs(actual-x)>.002: raise RuntimeError('Angle write not verified')
        emit(f'GLOBALBACK {addr:04X} {actual:.3f}')
    def sample():
        guard(); v=floats(0x2E,3)
        if min(v)<0: raise RuntimeError('Invalid THDI')
        return v
    balance = bool(cfg.get('balance', False))
    def score(v):
        if balance:
            return math.sqrt(sum((x-target)**2 for x in v)/3)
        return sum(v)/3 if phase<0 else v[phase]
    def probe(t):
        nonlocal changed
        guard(); changed=True; write(t/10)
        end=time.monotonic()+cfg['settle']
        while True:
            guard(); left=end-time.monotonic()
            if left<=0: break
            time.sleep(min(.5,left))
        v=sample(); emit(f'{addr:04X}: {t/10:.1f}° | Grid THDI '+ ' / '.join(f'{x:.2f}' for x in v)); return v
    try:
        base=sample(); target=sum(base)/3; values={}
        def rank(v):
            # Do not accept deterioration of other phases beyond 1 percentage point.
            if balance:
                # Permit redistribution, but not an increase of aggregate THDI.
                if sum(v)/3 > target: return math.inf
            elif any(v[i]>base[i]+1 for i in range(3) if i!=phase): return math.inf
            return score(v)
        coarse=[-20,-10,10,20] if (lo,hi,n)==(-20,20,4) else [round(lo+(hi-lo)*i/(n-1)) for i in range(n)]
        for t in coarse: values[t]=probe(t)
        best=min(values,key=lambda t:(rank(values[t]),abs(t/10-original)))
        for _ in range(min(100,(hi-lo)//step+1)):
            neighbors=(max(lo,best-step),min(hi,best+step))
            for t in neighbors:
                if t not in values: values[t]=probe(t)
            better=min((best,*neighbors),key=lambda t:(rank(values[t]),t!=best))
            if rank(values[better])>=rank(values[best]): break
            best=better
        if rank(values[best])<score(base):
            final=probe(best)
            if rank(final)<score(base):
                guard()
                return f'GLOBAL_OK {addr:04X}: {best/10:.1f}° | {"Balance error" if balance else "Grid"} {score(base):.2f} → {score(final):.2f}'
        write(original); return f'GLOBAL_NO {addr:04X}: original restored'
    except Exception as exc:
        if changed:
            try: write(original)
            except Exception as err: raise RuntimeError(f'{exc}; restore NOT verified: {err}') from exc
        if isinstance(exc, InterruptedError): return 'GLOBAL_CANCELLED: original angles restored and verified'
        raise


def balance_all(client, configs, stop, emit):
    addresses = (0x250E, 0x2510, 0x2512)
    def floats(a,n):
        w=client.read_input_registers(a,2*n)
        if len(w)!=2*n: raise RuntimeError('Incomplete read')
        v=[decode_float32_be(w[i:i+2]) for i in range(0,len(w),2)]
        if not all(math.isfinite(x) for x in v): raise RuntimeError('Invalid measurement')
        return v
    nominal=floats(0x2006,1)[0]
    original=[floats(a,1)[0] for a in addresses]
    if nominal<=0 or any(abs(x)>180 for x in original): raise RuntimeError('Invalid capacity or angle')
    def guard():
        if stop(): raise InterruptedError('Cancelled')
        s=client.read_discrete_inputs(0,75)
        if len(s)<75 or not s[1] or any(s[23:]): raise RuntimeError('Filter stopped or fault')
        v=floats(0x52,3)
        if min(v)<0 or max(v)>nominal: raise RuntimeError('Filter current limit')
    def write(i,x):
        a=addresses[i]; client.write_multiple_registers(a,encode_float32(x))
        actual=floats(a,1)[0]
        if abs(actual-x)>.002: raise RuntimeError('Angle write not verified')
        emit(f'GLOBALBACK {a:04X} {actual:.3f}')
    def sample():
        guard(); v=floats(0x2E,3)
        if min(v)<0: raise RuntimeError('Invalid THDI')
        return v
    def settle(seconds):
        end=time.monotonic()+seconds
        while True:
            guard(); left=end-time.monotonic()
            if left<=0: return sample()
            time.sleep(min(.5,left))
    def spread(v): return max(v)-min(v)
    base=sample(); anchor=max(range(3),key=lambda i:base[i])
    target=base[anchor]; changed=set()
    current=original[:]
    def rank(v,i,reference):
        if abs(v[anchor]-target)>1 or any(v[j]>max(target, reference[j])+1 for j in range(3) if j!=i):
            return math.inf
        return abs(v[i]-target)
    def probe(i,x,seconds):
        guard(); changed.add(i); write(i,x)
        v=settle(seconds); emit(f'Balance L{i+1}: {x:.1f}° | Grid '+ ' / '.join(f'{y:.2f}' for y in v)); return v
    def restore():
        errors=[]
        for i in sorted(changed):
            try: write(i,original[i])
            except Exception as exc: errors.append(str(exc))
        if errors: raise RuntimeError('Restore NOT verified: '+ '; '.join(errors))
    try:
        if len(configs)!=3: raise ValueError('Expected three phase settings')
        emit(f'Balance reference L{anchor+1}: {target:.2f}%')
        for i in [j for j in range(3) if j!=anchor]:
            cfg=configs[i]
            lo,hi=round(cfg['low']*10),round(cfg['high']*10)
            n,step=int(cfg['points']),round(cfg['step']*10)
            if not (-1800<=lo<hi<=1800 and 4<=n<=hi-lo+1 and step>=1 and cfg['settle']>=1): raise ValueError('Invalid angle settings')
            start=current[i]; baseline=sample(); best=start; vbest=baseline
            points=[-20,-10,10,20] if (lo,hi,n)==(-20,20,4) else [round(lo+(hi-lo)*j/(n-1)) for j in range(n)]
            seen=set()
            for t in points:
                v=probe(i,t/10,cfg['settle']); seen.add(t)
                if rank(v,i,baseline)<rank(vbest,i,baseline): best,vbest=t/10,v
            for _ in range(100):
                old=best
                for t in (round(old*10)-step,round(old*10)+step):
                    if lo<=t<=hi and t not in seen:
                        seen.add(t); v=probe(i,t/10,cfg['settle'])
                        if rank(v,i,baseline)<rank(vbest,i,baseline): best,vbest=t/10,v
                if best==old or rank(vbest,i,baseline)<=cfg.get("tolerance",.2): break
            final=probe(i,best,cfg['settle'])
            if rank(final,i,baseline)>=rank(baseline,i,baseline):
                best=start; final=probe(i,start,cfg['settle'])
            current[i]=best
        final=settle(max(c['settle'] for c in configs))
        if spread(final)<spread(base) and sum(abs(x-target) for x in final)<sum(abs(x-target) for x in base) and abs(final[anchor]-target)<=1 and all(abs(final[i]-target)<=abs(base[i]-target)+configs[i].get("tolerance",.2) for i in range(3) if i!=anchor):
            guard()
            return f'GLOBAL_OK Balance: L{anchor+1} target {target:.2f}% | Grid spread {spread(base):.2f} → {spread(final):.2f} pp'
        restore(); return 'GLOBAL_NO Balance: original angles restored'
    except Exception as exc:
        try: restore()
        except Exception as err: raise RuntimeError(f'{exc}; {err}') from exc
        if isinstance(exc, InterruptedError): return 'GLOBAL_CANCELLED: original angles restored and verified'
        raise
