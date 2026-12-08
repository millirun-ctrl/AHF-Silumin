"""Bounded adaptive search using the same spectrum units as Grid mean."""
import csv, time, math
from pathlib import Path
from datetime import datetime

DEFAULTS=dict(low=0,high=110,start=50,target=1,coarse=50,settle=10, samples=5,confirm=5, improvement=2,load=5,thdi=1,thdu=.5,phase=.5,capacity=80,floor=.5,spectrum_tolerance=3,max_attempts=12)

def candidate(points, target, low, high, step):
    best=min(points,key=lambda x:(points[x],x))
    xs=sorted(points)
    # Interpolate a crossing on the descending side, or extrapolate locally.
    pairs=[(a,b) for a,b in zip(xs,xs[1:]) if points[a]>points[b]+.01 and points[b]<=points[best]+.34]
    proposals=[]
    if pairs:
        a,b=pairs[-1]; p,q=points[a],points[b]
        proposals.append(b+(q-target)*(b-a)/(p-q))
    # Bracket the minimum and bisect untested intervals around the best.
    neighbors=[x for x in xs if x!=best]
    for x in sorted(neighbors,key=lambda x:abs(x-best)):
        if abs(x-best)>1: proposals.append((x+best)/2)
    proposals.extend([best+step,best-step,best+1,best-1])
    for v in proposals:
        x=round(max(low,min(high,max(best-step,min(best+step,v)))))
        if x not in points: return x
    return None

def search(h,cfg,read,write,measure,wait,stop,emit):
    c={**DEFAULTS,**cfg}; low=int(c['low']); high=int(c['high']); target=c['target']
    if not 0<=low<=c['start']<=high<=110 or target<0: raise ValueError('Некорректные настройки поиска')
    original=read(h); points={}; peaks={}; best=original; current=original
    folder=Path.home()/'AHF_comp_logs'; folder.mkdir(exist_ok=True)
    path=folder/f'H{h}_{datetime.now():%Y%m%d_%H%M%S_%f}.csv'
    with path.open('w',encoding='utf-8-sig',newline='') as out:
        log=csv.writer(out,delimiter=';'); log.writerow(['time','H','CompRate','target','Grid L1','Grid L2','Grid L3','Grid mean','Load L1','Load L2','Load L3','capacity max','status'])
        def observe(x):
            values=[]; start=time.monotonic()
            for i in range(max(5,int(c['samples']))):
                if stop(): raise InterruptedError('Остановлено')
                g,l,cap=measure(); mean=sum(g)/3; values.append(mean)
                log.writerow([datetime.now().isoformat(),h,x,target,*g,mean,*l,cap,'sample']); out.flush()
                if i+1<max(5,int(c['samples'])): time.sleep(max(1,c['confirm']/(max(5,int(c['samples']))-1)))
            return max(values),sum(values)/len(values)
        try:
            peak,avg=observe(original); points[original]=avg; peaks[original]=peak
            if target>0 and peak<=target: return original,avg,path,True
            x=round(c['start']); reached=False
            for _ in range(int(c['max_attempts'])):
                if stop(): raise InterruptedError('Остановлено')
                if x!=current: write(h,x); current=x; wait()
                peak,avg=observe(x); points[x]=avg; peaks[x]=peak
                best=min(points,key=lambda k:(points[k],k)); emit(f'H{h}: {x}% / Grid mean {avg:.2f}, max {peak:.2f}')
                if target>0 and peak<=target:
                    best=min((k for k in peaks if peaks[k]<=target),key=lambda k:k); reached=True; break
                x=candidate(points,target,low,high,c['coarse'])
                if x is None: break
            if current!=best: write(h,best); current=best; wait()
            peak,avg=observe(best)
            if target>0 and reached and peak>target: raise RuntimeError("Задание не подтверждено повторно")
            log.writerow([datetime.now().isoformat(),h,best,target,"","","",avg,"","","","","final"]); out.flush()
            return best,avg,path,target>0 and peak<=target
        except Exception:
            # Restore original only through the caller's verified rollback path.
            raise
