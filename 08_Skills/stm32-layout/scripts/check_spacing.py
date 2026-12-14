"""Read-only local copper clearance checks. All inputs are mm."""
import argparse
import math
import sys

def calculate(kind, x, y, width, gap):
    if not all(math.isfinite(a) for a in (x, y, width, gap)):
        raise ValueError('finite distances required')
    if width <= 0 or gap <= 0 or (kind == 'bend' and x <= 0):
        raise ValueError('width, clearance and bend pitch must be positive')
    if kind == 'bend':
        if y < -x:
            raise ValueError('line order reversed')
        center = (x+y)/math.sqrt(2)
        actual = min(x, center) - width
        target = max(0.0, math.sqrt(2)*(width+gap)-x)
        if x-width < gap-1e-10:
            target = None
    elif kind == 'lane':
        if x < 0 or y <= 0:
            raise ValueError('nonnegative center distance and positive line width required')
        actual = x-(y+width)/2
        target = (y+width)/2+gap
    elif kind == 'via':
        actual = math.hypot(x,y) - width
        target = math.sqrt(max(0.0,(width+gap)**2-x**2))
    else:
        raise ValueError('unknown geometry')
    return actual,target

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind',choices=['bend','via','lane'])
    for key in ('pitch_or_dx','stagger_or_dy','trace_width_or_pad_diameter','required_gap'):
        p.add_argument(key,type=float)
    a=p.parse_args()
    try:
        gap, minimum=calculate(a.kind,a.pitch_or_dx,a.stagger_or_dy,a.trace_width_or_pad_diameter,a.required_gap)
    except (ValueError,OverflowError) as error:
        p.error(str(error))
    ok=gap+1e-10>=a.required_gap
    print(('PASS' if ok else 'FAIL')+' local gap=%.6f mm'%gap)
    label='minimum via-to-trace center distance' if a.kind=='lane' else 'minimum nonnegative offset'
    print('straight section too close' if minimum is None else label+'=%.6f mm'%minimum)
    print('Check actual corners, transitions, drills, pads, nearby nets and return path in EDA.')
    sys.exit(0 if ok else 1)
