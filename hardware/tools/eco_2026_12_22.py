"""Engineering change 2026-12-22 on the routed proto v0.1 rev B board (keeps every other track where it was):
 - JP2 (OCXO force-on, 5 V straight onto MCU GP21) removed
 - TPS2065C /FLT connected to MCU GP16 and TP14 (the schematic had two net names for it)
 - ADC dividers R12, R3, R4 moved from the J9 corner next to C24 / C11 at the module ADC pins
Run power_pours.py afterwards (wide copper for the OCXO 5 V supply path).
Usage: eco_2026_12_22.py <in.kicad_pcb> <out.kicad_pcb>"""
import sys, math, pcbnew
from pcbnew import FromMM as mm
b = pcbnew.LoadBoard(sys.argv[1]); OX, OY = 50.0, 40.0
F, B, I2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu
def P(x, y): return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
def xy(v): return (v.x/1e6 - OX, v.y/1e6 - OY)
def is_at(v, p, d=0.03): return math.dist(xy(v), p) < d
def trk(net, pts, layer, w=0.2):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetLayer(layer); t.SetWidth(mm(w)); t.SetNet(b.FindNet(net)); b.Add(t)
def via(net, p):
    v = pcbnew.PCB_VIA(b); v.SetPosition(P(*p)); v.SetDrill(mm(0.3)); v.SetWidth(mm(0.6)); v.SetLayerPair(F, B); v.SetNet(b.FindNet(net)); b.Add(v)
_keep = []
def drop(items):
    for i in items: b.RemoveNative(i); _keep.append(i)
def tracks(net): return [t for t in b.GetTracks() if t.GetNetname() == net]
def drop_segs(net, segs):
    """remove tracks (a, b) and vias (a,) of one net by their coordinates; every entry must exist"""
    for s in segs:
        hit = [t for t in tracks(net) if (len(s) == 1 and t.GetClass() == 'PCB_VIA' and is_at(t.GetPosition(), s[0])) or
               (len(s) == 2 and t.GetClass() == 'PCB_TRACK' and ((is_at(t.GetStart(), s[0]) and is_at(t.GetEnd(), s[1])) or (is_at(t.GetStart(), s[1]) and is_at(t.GetEnd(), s[0]))))]
        if not hit: raise SystemExit(f'{net}: {s} not found')
        drop(hit)
def drop_gnd_fanout(ref):
    """GND stub and its via belonging to a part that moves away"""
    gp = [p for p in b.FindFootprintByReference(ref).Pads() if p.GetNetname() == 'GND']
    for p in gp:
        for t in [t for t in tracks('GND') if t.GetClass() == 'PCB_TRACK' and (is_at(t.GetStart(), xy(p.GetPosition())) or is_at(t.GetEnd(), xy(p.GetPosition())))]:
            e = t.GetEnd() if is_at(t.GetStart(), xy(p.GetPosition())) else t.GetStart()
            others = [o for o in tracks('GND') if o.GetClass() == 'PCB_TRACK' and o.m_Uuid.AsString() != t.m_Uuid.AsString() and (is_at(o.GetStart(), xy(e)) or is_at(o.GetEnd(), xy(e)))]
            drop([t] + ([] if others else [v for v in tracks('GND') if v.GetClass() == 'PCB_VIA' and is_at(v.GetPosition(), xy(e))]))
def pad(ref, n): return xy([p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == n][0].GetPosition())

# --- JP2 out ---------------------------------------------------------------
drop([b.FindFootprintByReference('JP2')])
drop([d for d in b.GetDrawings() if d.GetClass() == 'PCB_TEXT' and d.GetText() in ('OCXO ON', '1:EN 2:5V', 'EN=short: OCXO always on', 'OCXO ALWAYS ON')])
for d in b.GetDrawings():
    if d.GetClass() == 'PCB_TEXT' and d.GetText().startswith('JUMPERS'): d.SetText(d.GetText().replace('JP2 short: OCXO always on\n', ''))
drop_segs('OCXO_EN', [((51.97, 55.48), (51.97, 54.68)), ((51.97, 54.68), (54.14, 52.51)), ((54.14, 52.51), (54.14, 52.39))])
drop_segs('5V_MAIN', [((52.69, 58.91), (53.57, 58.02)), ((53.57, 58.02), (55.28, 58.02)), ((55.28, 58.97), (55.28, 58.02)), ((55.3, 58.97), (55.28, 58.97)), ((57.37, 61.04), (55.3, 58.97))])
trk('5V_MAIN', [(52.69, 58.91), (55.24, 58.91), (57.37, 61.04)], F, 0.5)

# --- /FLT to GP16 + TP14 ------------------------------------------------------
new, old = b.FindNet('OCXO_FLT'), b.FindNet('GP16_OCXO_FLT')
for f in b.Footprints():
    for p in f.Pads():
        if p.GetNetname() == 'GP16_OCXO_FLT': p.SetNet(new)
    if f.GetReference() == 'TP14': f.SetValue('OCXO_FLT')
for t in tracks('GP16_OCXO_FLT'): t.SetNet(new)
b.RemoveNative(old); _keep.append(old)
via('OCXO_FLT', (50.13, 54.38)); trk('OCXO_FLT', [(50.13, 54.38), (67.35, 54.38), (67.90, 54.93)], B); via('OCXO_FLT', (67.90, 54.93))

# --- ADC dividers ---------------------------------------------------------------
for r in ('R12', 'R3', 'R4'): drop_gnd_fanout(r)
drop_segs('ADC_EFC', [((94.1, 18.21), (94.31, 18.41)), ((94.31, 18.41), (94.31, 19.21)), ((85.62, 56.89), (85.0, 56.26)), ((85.0, 56.26), (85.0, 55.55)), ((85.0, 55.55), (85.29, 55.26)),
                      ((85.29, 55.26), (87.14, 55.26)), ((87.14, 55.26), (87.19, 55.32)), ((87.19, 55.32),), ((95.27, 27.04), (94.31, 26.08)), ((94.31, 26.08), (94.31, 19.21)),
                      ((95.27, 47.25), (95.27, 27.04)), ((87.19, 55.32), (95.27, 47.25))])
trk('ADC_EFC', [(94.1, 18.21), (94.31, 18.42), (94.31, 19.21)], F)
drop([t for t in tracks('ADC_5V') if t.GetClass() == 'PCB_VIA' or t.GetLayer() == I2 or max(t.GetStart().y, t.GetEnd().y)/1e6 - OY > 40])
drop_segs('5V_MAIN', [((92.12, 56.64), (93.38, 57.89)), ((93.38, 57.89), (93.38, 58.98))])
for ref, x, y, rot in (('R12', 95.60, 16.95, 0), ('R4', 96.10, 27.90, 0), ('R3', 96.10, 29.20, 180)):
    f = b.FindFootprintByReference(ref); f.SetOrientationDegrees(rot); f.SetPosition(P(x, y))
trk('ADC_EFC', [pad('C24', '1'), pad('R12', '1')], F, 0.25); trk('GND', [pad('C24', '2'), pad('R12', '2')], F, 0.25)
trk('ADC_5V', [pad('C11', '1'), pad('R4', '1'), pad('R3', '2')], F, 0.25); trk('GND', [pad('C11', '2'), pad('R4', '2')], F, 0.25)
_r3 = pad('R3', '1')
trk('5V_MAIN', [_r3, (96.69, 30.00)], F, 0.25); via('5V_MAIN', (96.69, 30.00))
trk('5V_MAIN', [(96.69, 30.00), (96.50, 30.19), (96.50, 54.77), (93.38, 57.89)], I2, 0.25); via('5V_MAIN', (93.38, 57.89))
trk('5V_MAIN', [(93.38, 57.89), (93.38, 58.98)], F, 0.5)
for ref, x, y in (('R12', 95.60, 15.85), ('C24', 96.25, 19.35), ('R4', 96.00, 26.88), ('R3', 95.10, 30.40)):
    tx = b.FindFootprintByReference(ref).Reference(); f = b.FindFootprintByReference(ref); tx.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); tx.SetTextThickness(mm(0.15))
    tx.SetTextAngleDegrees(-f.GetOrientationDegrees() % 360); tx.SetKeepUpright(True); tx.SetPosition(P(x, y))
# reset header names under their own header (they were swapped: 'MCU RST' sat under J7, the GNSS reset)
for ref, name in (('J7', 'GNSS RST'), ('J8', 'MCU RST')):
    x, y = xy(b.FindFootprintByReference(ref).GetPosition()); b.FindFootprintByReference(ref).Reference().SetPosition(P(x, y + 4.3))
    for d in b.GetDrawings():
        if d.GetClass() == 'PCB_TEXT' and d.GetText() == name: d.SetTextAngleDegrees(0); d.SetPosition(P(x, y + 6.1))
b.Save(sys.argv[2]); print('eco done')
