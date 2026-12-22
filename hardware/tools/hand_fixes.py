"""Hand-finished links after Freerouting for proto v0.1 rev B (placement of 2026-12-21).
Usage: hand_fixes.py <in.kicad_pcb> <out.kicad_pcb>   (then refill the zones)
These links belong to one Freerouting result: after any placement change or re-route, check the
DRC for unconnected items and update the coordinates here."""
import sys, pcbnew
from pcbnew import FromMM as mm
b = pcbnew.LoadBoard(sys.argv[1]); OX, OY = 50.0, 40.0
def P(x, y): return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
def trk(net, pts, layer, w):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetLayer(layer); t.SetWidth(mm(w)); t.SetNet(b.FindNet(net)); t.SetLocked(True); b.Add(t)
def via(net, xy):
    v = pcbnew.PCB_VIA(b); v.SetPosition(P(*xy)); v.SetDrill(mm(0.3)); v.SetWidth(mm(0.6)); v.SetNet(b.FindNet(net)); v.SetLocked(True); b.Add(v)
F, B = pcbnew.F_Cu, pcbnew.B_Cu
# DAC VDD (U5 pin 1): Freerouting leaves it open; tie it to the 5V_DAC via next to it
import math
def tie_pad_to_via(ref, padnum, net, maxd=1.6, w=0.25):
    pad = [p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == padnum][0]; pc = pad.GetPosition()
    vs = [v for v in b.GetTracks() if v.GetClass() == 'PCB_VIA' and v.GetNetname() == net]
    v = min(vs, key=lambda v: math.dist((v.GetPosition().x, v.GetPosition().y), (pc.x, pc.y)))
    d = math.dist((v.GetPosition().x, v.GetPosition().y), (pc.x, pc.y)) / 1e6
    if d > maxd: raise SystemExit(f'{ref} pin {padnum}: nearest {net} via {d:.2f} mm away, route it by hand')
    vp = v.GetPosition(); mid = pcbnew.VECTOR2I(vp.x - mm(0.45) if vp.x > pc.x else vp.x + mm(0.45), pc.y)   # leave the pin straight out
    for s_, e_ in ((pc, mid), (mid, vp)):
        t = pcbnew.PCB_TRACK(b); t.SetStart(s_); t.SetEnd(e_); t.SetLayer(F); t.SetWidth(mm(w)); t.SetNet(b.FindNet(net)); t.SetLocked(True); b.Add(t)
    print(f'tied {ref} pin {padnum} to the {net} via {d:.2f} mm away')
tie_pad_to_via('U5', '1', '5V_DAC')

def _pos_raw(r): q = b.FindFootprintByReference(r).GetPosition(); return (q.x/1e6 - OX, q.y/1e6 - OY)
def near(xy, pt, d=0.05): return abs(xy.x/1e6 - OX - pt[0]) < d and abs(xy.y/1e6 - OY - pt[1]) < d
# TP5 (5V_DAC) was put next to the GNSS module with a 20 mm stub; move it into the free rear strip right above
# the 5V_DAC via at the DAC filter, and take its silk label along
_tp = b.FindFootprintByReference('TP5'); _o = _tp.GetPosition()
if abs(_o.x/1e6 - OX - 17.375) < 0.1 and abs(_o.y/1e6 - OY - 12.625) < 0.1:
    _new = P(42.40, 7.50)
    for d in b.GetDrawings():
        if d.GetClass() == 'PCB_TEXT' and d.GetLayer() == pcbnew.F_SilkS and math.dist((d.GetPosition().x, d.GetPosition().y), (_o.x, _o.y)) < 3.5e6:
            d.SetPosition(pcbnew.VECTOR2I(d.GetPosition().x + _new.x - _o.x, d.GetPosition().y + _new.y - _o.y))
    _tp.SetPosition(_new)
    for t in list(b.GetTracks()):
        if t.GetClass() == 'PCB_TRACK' and t.GetNetname() == '5V_DAC' and t.GetLayer() == F and \
           (near(t.GetStart(), (17.375, 12.625)) or near(t.GetEnd(), (17.375, 12.625)) or
            (near(t.GetStart(), (20.16, 9.84)) or near(t.GetEnd(), (20.16, 9.84))) or
            (near(t.GetStart(), (37.31, 9.84)) and near(t.GetEnd(), (37.66, 10.20))) or
            (near(t.GetEnd(), (37.31, 9.84)) and near(t.GetStart(), (37.66, 10.20)))):
            b.RemoveNative(t)
    trk('5V_DAC', [(37.66, 10.20), (38.10, 9.76), (40.14, 9.76), (42.40, 7.50)], F, 0.3)
    _tp.Reference().SetPosition(P(42.40, 5.55)); _tp.Reference().SetTextAngleDegrees(0)

# GNSS antenna bias (R5, C13): turned 180 deg so that V_ANT (C12, LEA pin 19) is on the left and VCC_RF
# (C13, LEA pin 18) on the right, in the order of the LEA pins; the local tracks are redrawn without crossings
def near(xy, pt, d=0.05): return abs(xy.x/1e6 - OX - pt[0]) < d and abs(xy.y/1e6 - OY - pt[1]) < d
if abs(b.FindFootprintByReference('R5').GetOrientationDegrees()) < 1:
    for ref in ('R5', 'C13'):
        f = b.FindFootprintByReference(ref); f.SetOrientationDegrees(180)
    _old = [t for t in b.GetTracks() if t.GetNetname() in ('VCC_RF',) or
            (t.GetNetname() == 'V_ANT' and t.GetClass() == 'PCB_TRACK' and t.GetStart().y/1e6 - OY < 16.2 and t.GetEnd().y/1e6 - OY < 17.2) or
            (t.GetNetname() == 'GND' and (near(t.GetStart(), (19.11, 17.12)) or near(t.GetEnd(), (19.11, 17.12))))]
    for t in _old: b.RemoveNative(t)
    trk('VCC_RF', [(18.39, 15.38), (18.36, 17.12), (19.60, 17.12), (20.70, 18.22), (20.70, 20.10)], F, 0.25)
    trk('V_ANT', [(17.36, 15.38), (15.20, 15.38), (14.64, 15.94), (14.64, 17.12)], F, 0.25)
    trk('GND', [(17.39, 17.12), (16.36, 17.12)], F, 0.25)

# ADC filter caps C24/C25/C11 from the divider corner (about 35 mm away) to the module ADC pins (as build_pcb.py now places them)
_A1 = {p.GetNumber(): p.GetPosition() for p in b.FindFootprintByReference('A1').Pads()}
def _apos(n): v = _A1[n]; return (v.x/1e6 - OX, v.y/1e6 - OY)
if math.dist(_pos_raw('C24'), _apos('34')) > 10:
    _old = {r: _pos_raw(r) for r in ('C24', 'C25', 'C11')}
    for _r, _n, _dx in (('C24', '34', 3.7), ('C25', '32', 4.5), ('C11', '31', 4.3)):
        _f = b.FindFootprintByReference(_r); _f.SetOrientationDegrees(0); _q = _apos(_n); _f.SetPosition(P(_q[0] + _dx, _q[1]))
        for _t in (_f.Reference(), _f.Value()): _t.SetTextAngleDegrees(0); _t.SetPosition(P(_q[0] + _dx, _q[1] - 1.1))
    b.FindFootprintByReference('C25').Reference().SetPosition(P(95.6, 20.8))
    trk('ADC_EFC', [(94.10, 18.21), (_apos('34')[0] + 3.7 - 0.48, 18.21)], F, 0.25)
    trk('ADC_NTC', [(94.10, 23.29), (_apos('32')[0] + 4.5 - 0.48, 23.29)], F, 0.25)
    trk('ADC_5V', [(94.93, 25.83), (_apos('31')[0] + 4.3 - 0.48, 25.83)], F, 0.25)
    trk('GND', [(_apos('34')[0] + 3.7 + 0.48, 18.21), (97.20, 18.42)], F, 0.25)
    trk('GND', [(_apos('32')[0] + 4.5 + 0.48, 23.29), (97.20, 24.58)], F, 0.25)
    trk('GND', [(_apos('31')[0] + 4.3 + 0.48, 25.83), (97.20, 25.83), (97.20, 24.58)], F, 0.25)
    # strip the old cap stubs: dangling ADC/GND tracks (and their lone vias) around the old spot, repeated until none left
    for _i in range(20):
        b.BuildConnectivity(); _c = b.GetConnectivity()
        _d = [t for t in b.GetTracks() if t.GetNetname() in ('ADC_EFC', 'ADC_NTC', 'ADC_5V', 'GND') and t.GetClass() == 'PCB_TRACK'
              and t.GetStart().y/1e6 - OY > 45 and t.GetEnd().y/1e6 - OY > 45 and _c.TestTrackEndpointDangling(t, False)]
        if not _d: break
        for t in _d: b.RemoveNative(t)
    print('moved C24/C25/C11 to the A1 ADC pins')

# references left far from their parts once the corner emptied: first free spot next to the part
def _ref_near(ref):
    f = b.FindFootprintByReference(ref); tx = f.Reference(); c = f.GetPosition(); bb = f.GetBoundingBox(False, False)
    hw, hh = bb.GetWidth()/2e6, bb.GetHeight()/2e6; keep = (tx.GetPosition(), tx.GetTextAngleDegrees())
    items = []                                   # hit-tested (edges, not bounding boxes: a module outline is a big rectangle)
    for o in b.Footprints():
        items += list(o.Pads())
        if o is not f: items += [g for g in o.GraphicalItems() if g.GetLayer() == pcbnew.F_SilkS]
    items += [t_ for t_ in b.GetTracks() if t_.GetClass() == 'PCB_VIA']
    items += [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.F_SilkS and d.GetClass() != 'PCB_TEXT']
    texts = [o.Reference().GetBoundingBox() for o in b.Footprints() if o is not f and o.Reference().IsVisible()]
    texts += [d.GetBoundingBox() for d in b.GetDrawings() if d.GetLayer() == pcbnew.F_SilkS and d.GetClass() == 'PCB_TEXT']
    vias = [i for i in items if i.GetClass() == 'PCB_VIA']
    size0, th0 = tx.GetTextSize(), tx.GetTextThickness()
    for allow_via, small in ((False, False), (True, False), (True, True)):   # later rounds: a via under the text only clips it; then narrow 0.8 mm text
        if small: tx.SetTextSize(pcbnew.VECTOR2I(mm(0.6), mm(0.8))); tx.SetTextThickness(mm(0.12))
        for gap in (0.6, 0.9, 1.3, 1.8, 2.4):
            for ang, dx, dy in [(0, s, -(hh + gap)) for s in (0, -1, 1)] + [(0, s, hh + gap) for s in (0, -1, 1)] + \
                               [(90, -(hw + gap), s) for s in (0, -1, 1)] + [(90, hw + gap, s) for s in (0, -1, 1)]:
                tx.SetTextAngleDegrees((ang - f.GetOrientationDegrees()) % 360)   # footprint text angle is relative
                tx.SetPosition(pcbnew.VECTOR2I(c.x + mm(dx), c.y + mm(dy)))
                r = tx.GetBoundingBox(); r.Inflate(mm(0.15))
                if not any(i.HitTest(r, False, 0) for i in items if not (allow_via and i in vias)) \
                   and not any(r.Intersects(q) for q in texts): return True
    tx.SetTextSize(size0); tx.SetTextThickness(th0); tx.SetPosition(keep[0]); tx.SetTextAngleDegrees(keep[1]); return False

# connector and test point names: next to their part (silk_pass can only find free spots further away here)
def _pos(r): q = b.FindFootprintByReference(r).GetPosition(); return (q.x/1e6 - OX, q.y/1e6 - OY)
_T = [d for d in b.GetDrawings() if d.GetClass() == 'PCB_TEXT' and d.GetLayer() == pcbnew.F_SilkS]
def _lab(name, xy, ang=0, pick=None):
    ds = [d for d in _T if d.GetText() == name]
    if pick: ds = sorted(ds, key=lambda d: math.dist((d.GetPosition().x/1e6 - OX, d.GetPosition().y/1e6 - OY), pick))[:1]
    for d in ds: d.SetTextAngleDegrees(ang); d.SetPosition(P(*xy))
    return ds
_lab('REF 10M', (_pos('J3')[0], 5.9)); _lab('1PPS', (_pos('J4')[0], 7.7))
_a = _lab('AUX', (_pos('J5')[0], 7.7), pick=_pos('J5'))
for d in _T:
    if d.GetText() == 'AUX' and d not in _a: d.SetTextAngleDegrees(0); d.SetPosition(P(_pos('TP12')[0], _pos('TP12')[1] + 2.3))
_lab('PPS', (_pos('TP13')[0] - 2.4, _pos('TP13')[1])); _lab('5V_DAC', (_pos('TP5')[0], 3.9)); _lab('GNSS ANT', (_pos('J2')[0], 11.4))

for _r, _n in (('J7', 'GNSS RST'), ('J8', 'MCU RST')):      # reset header names under their own header
    b.FindFootprintByReference(_r).Reference().SetPosition(P(_pos(_r)[0], _pos(_r)[1] + 4.3)); _lab(_n, (_pos(_r)[0], _pos(_r)[1] + 6.1))

# J6 pin names on the top, small, all six in one row between U10/R22 and the pads
for d in list(_T):
    if d.GetPosition().y/1e6 - OY > 74.5 and d.GetText() in ('3V3', 'SCL', 'GND') and d.GetPosition().x/1e6 - OX > 58: b.RemoveNative(d)
_j6 = b.FindFootprintByReference('J6')
for _p, _n in zip(sorted(_j6.Pads(), key=lambda p: int(p.GetNumber())), ('3V3', 'SCL', 'SDA', 'DIN', '5V', 'GND')):
    _t = pcbnew.PCB_TEXT(b); _t.SetText(_n); _t.SetLayer(pcbnew.F_SilkS)
    _t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.8), pcbnew.FromMM(0.8))); _t.SetTextThickness(pcbnew.FromMM(0.15))
    _t.SetPosition(P(_p.GetPosition().x/1e6 - OX, 76.3)); b.Add(_t)
# bottom legend: J9 line (same text as silk_pass.py, for boards routed before it was added)
for d in b.GetDrawings():
    if d.GetClass() == 'PCB_TEXT' and d.GetLayer() == pcbnew.B_SilkS and d.GetText().startswith('JUMPERS') and 'J9' not in d.GetText():
        d.SetText(d.GetText().replace('reset\n\nJ6', 'reset\nJ6') + '\nJ9 SPARE, pin 1 rear: GP17 GP18 GP19 GP20 3V3 GND 5V')

# every reference more than 2.5 mm from its part (silk_pass ran on a crowded board) gets the first free spot next to it
def _ref_gap(f):
    bb = f.GetBoundingBox(False, False); tb = f.Reference().GetBoundingBox()
    dx = max(bb.GetX() - tb.GetRight(), tb.GetX() - bb.GetRight(), 0); dy = max(bb.GetY() - tb.GetBottom(), tb.GetY() - bb.GetBottom(), 0)
    return math.hypot(dx, dy) / 1e6
_far = sorted((f for f in b.Footprints() if f.Reference().IsVisible() and f.GetReference() not in ('J6',) and _ref_gap(f) > 2.5),
              key=lambda f: -_ref_gap(f))
_still = [f.GetReference() for f in _far if not _ref_near(f.GetReference())]
print('references moved next to their parts:', len(_far) - len(_still), '; no room for:', _still)

# clean-up of Freerouting leftovers: zero-length pieces and short dangling stubs (one pass; refs kept alive)
b.BuildConnectivity(); _c = b.GetConnectivity()
_gone = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK' and not t.IsLocked()
         and (t.GetLength() < 2e3 or (t.GetLength() < 1e6 and _c.TestTrackEndpointDangling(t, False)))]
for t in _gone: b.RemoveNative(t)
print('hand fixes added; removed', len(_gone), 'leftover track pieces')
b.Save(sys.argv[2])
