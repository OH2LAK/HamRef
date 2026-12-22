"""Engineering change 2026-12-22 (2): GNSS antenna open-circuit detection (u-blox HIM UBX-15030060, figure 13).
U12 (TLV9001) compares V_ANT with VCC_RF - 18 mV (R28/R29): output low = the antenna draws more than about 1.8 mA through R5.
It drives LEA-M8S pin 20 (ANT_DET_N) and test point TP15. The 3V3 feed of U4/C17 moves up to y 10.2 to make room.
All other tracks stay. Run after eco_2026_12_22.py + power_pours.py, then refill the zones.
Usage: eco_2026_12_22b.py <in.kicad_pcb> <out.kicad_pcb>"""
import sys, math, pcbnew
from pcbnew import FromMM as mm
b = pcbnew.LoadBoard(sys.argv[1]); OX, OY = 50.0, 40.0
F, B, I2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu
def P(x, y): return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
def xy(v): return (v.x/1e6 - OX, v.y/1e6 - OY)
def is_at(v, p, d=0.03): return math.dist(xy(v), p) < d
def net(n):
    ni = b.FindNet(n)
    if ni is None: ni = pcbnew.NETINFO_ITEM(b, n); b.Add(ni)
    return b.FindNet(n)
def trk(n, pts, layer, w=0.2):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetLayer(layer); t.SetWidth(mm(w)); t.SetNet(net(n)); b.Add(t)
def via(n, p):
    v = pcbnew.PCB_VIA(b); v.SetPosition(P(*p)); v.SetDrill(mm(0.3)); v.SetWidth(mm(0.6)); v.SetLayerPair(F, B); v.SetNet(net(n)); b.Add(v)
_keep = []
def add(like, ref, val, x, y, rot, nets):
    """new part = copy of an existing part with the same footprint"""
    f = pcbnew.Cast_to_FOOTPRINT(b.FindFootprintByReference(like).Duplicate()); f.SetReference(ref); f.SetValue(val)
    b.Add(f); f.SetOrientationDegrees(rot); f.SetPosition(P(x, y))
    for p in f.Pads(): p.SetNet(net(nets[p.GetNumber()]))
    _keep.append(f); return f
def pad(ref, n): return xy([p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == n][0].GetPosition())
def label(ref, x, y, ang=0):
    f = b.FindFootprintByReference(ref); t = f.Reference(); t.SetLayer(pcbnew.F_SilkS); t.SetVisible(True); t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); t.SetTextThickness(mm(0.15))
    t.SetKeepUpright(True); t.SetTextAngleDegrees((ang - f.GetOrientationDegrees()) % 360); t.SetPosition(P(x, y))
net('ANT_TH'); net('ANT_DET_N')

# 3V3 feed of the PPS buffer U4 / C17: along y 10.2 instead of y 14.39
OLD = [((8.14, 14.64), (8.38, 14.39)), ((8.38, 14.39), (18.79, 14.39)), ((18.79, 14.39), (22.58, 10.6))]
for a, c in OLD:
    hit = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK' and t.GetNetname() == '3V3' and
           ((is_at(t.GetStart(), a) and is_at(t.GetEnd(), c)) or (is_at(t.GetStart(), c) and is_at(t.GetEnd(), a)))]
    if not hit: raise SystemExit(f'3V3 {a}-{c} not found')
    for t in hit: b.RemoveNative(t); _keep.append(t)
trk('3V3', [(7.65, 12.38), (7.65, 11.00), (8.45, 10.20), (22.18, 10.20), (22.58, 10.60)], F, 0.5)

add('U4', 'U12', 'TLV9001', 16.00, 12.70, 90, {'1': 'ANT_DET_N', '2': 'GND', '3': 'V_ANT', '4': 'ANT_TH', '5': 'VCC_RF'})
add('R6', 'R28', '560', 18.39, 12.07, 90, {'1': 'VCC_RF', '2': 'ANT_TH'})
add('R6', 'R29', '100k', 19.90, 11.56, 0, {'1': 'ANT_TH', '2': 'GND'})
add('C17', 'C43', '100nF', 13.25, 11.56, 180, {'1': 'VCC_RF', '2': 'GND'})
add('TP9', 'TP15', 'ANT_DET_N', 12.00, 13.90, 0, {'1': 'ANT_DET_N'})
u = {n: pad('U12', n) for n in '12345'}
trk('V_ANT', [u['3'], (u['3'][0], 14.97), pad('R5', '2')], F, 0.25)
trk('ANT_TH', [u['4'], pad('R28', '2'), pad('R29', '1')], F, 0.25)
trk('VCC_RF', [pad('R5', '1'), pad('R28', '1'), (18.27, 12.70), (u['5'][0], 12.70), u['5'], pad('C43', '1')], F, 0.25)
trk('GND', [u['2'], (16.00, 15.35)], F, 0.25); via('GND', (16.00, 15.35))
trk('GND', [pad('C43', '2'), (11.90, 11.56)], F, 0.25); via('GND', (11.90, 11.56))
trk('GND', [pad('R29', '2'), (21.25, 11.56)], F, 0.25); via('GND', (21.25, 11.56))
trk('ANT_DET_N', [u['1'], (u['1'][0], 15.15), (14.60, 15.60)], F); via('ANT_DET_N', (14.60, 15.60))
trk('ANT_DET_N', [u['1'], (14.10, 13.90), (12.00, 13.90)], F)
trk('ANT_DET_N', [(14.60, 15.60), (17.40, 18.40), (17.40, 20.10)], B); via('ANT_DET_N', (17.40, 20.10))
trk('ANT_DET_N', [(17.40, 20.10), pad('U3', '20')], F)
for p in b.FindFootprintByReference('U3').Pads():
    if p.GetNumber() == '20': p.SetNet(net('ANT_DET_N'))

for r in (('U12', 16.00, 10.30), ('C43', 13.25, 10.30), ('R28', 18.15, 10.30), ('R29', 20.60, 10.30), ('TP15', 11.10, 12.36), ('C12', 13.45, 17.20, 90),
          ('R5', 20.00, 15.55), ('R6', 10.90, 18.10), ('J2', 19.95, 13.80)): label(*r)
for d in b.GetDrawings():
    if d.GetClass() == 'PCB_TEXT' and d.GetLayer() == pcbnew.F_SilkS and d.GetText() == 'GNSS ANT': d.SetPosition(P(23.75, 13.10))
t = pcbnew.PCB_TEXT(b); t.SetText('ANT_DET'); t.SetLayer(pcbnew.F_SilkS); t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); t.SetTextThickness(mm(0.15)); t.SetPosition(P(12.05, 15.50)); b.Add(t)
b.Save(sys.argv[2]); print('eco b done')
