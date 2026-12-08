"""Offline mathematical search; no Modbus writes or simulated equipment claims."""
import math
from services.comp_optimization import fit


def search(initial, measure, low=0, high=100, coarse=10, fine=1, improvement=2, stopped=lambda:False):
    if not low <= initial <= high or not 0 <= low < high <= 110 or min(coarse,fine)<=0:
        raise ValueError('Исходное значение вне диапазона поиска')
    points={}
    def probe(x):
        x=round(max(low,min(high,x)),2)
        if x not in points and not stopped():
            y=measure(x)
            if not math.isfinite(y) or y<0: raise ValueError('Некорректное F')
            points[x]=y
        return x
    probe(initial)
    if stopped(): return initial,None,points
    if points[round(initial,2)]==0: return initial,None,points
    for delta in (-coarse,coarse,-2*coarse,2*coarse):
        probe(initial+delta)
        if len(points)>=3 or stopped(): break
    predicted=None
    if len(points)==3 and not stopped():
        # Normalize X to the legacy fit helper's 0–100 domain.
        scale=100/high
        x,valid=fit([(k*scale,v) for k,v in points.items()])
        if valid:
            predicted=round(x/scale,2); probe(predicted)
    for _ in range(5):
        if stopped(): break
        best=min(points,key=points.get)
        probe(best-fine); probe(best+fine)
        if min(points,key=points.get)==best: break
    best=min(points,key=points.get)
    base=points[round(initial,2)]
    if (base-points[best])/base*100<improvement: best=initial
    return best,predicted,points
