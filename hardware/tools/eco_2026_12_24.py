"""Engineering change 2026-12-24: encoder SW1 = Bourns PEC09-2320F-S0015 instead of PEC12R-2220F-S0024.
The PEC12R right-angle body is 16.7 mm high, the case has 15.4 mm above the PCB. PEC09 (datasheet REV. 09/19): shaft centre
6.5 mm and top 11.35 mm above the PCB, body 9.7 x 13.3 mm, M7 bushing with nut, A/C/B row 5.0 mm and D/E row 11.25 mm
behind the mounting face, which sits on the front board edge. Re-routes ENC_A/B/SW and moves 5V_MAIN out from under the body.
Run after eco_2026_12_22b.py, then refill the zones.
Usage: eco_2026_12_24.py <in.kicad_pcb> <out.kicad_pcb>"""
import sys, math, os, pcbnew
from pcbnew import FromMM as mm
b = pcbnew.LoadBoard(sys.argv[1]); OX, OY = 50.0, 40.0
F, B, I2 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu
LIB = os.environ.get('KICAD_FP', '/usr/share/kicad/footprints')
def P(x, y): return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
def xy(v): return (v.x/1e6 - OX, v.y/1e6 - OY)
def is_at(v, p, d=0.03): return math.dist(xy(v), p) < d
_keep = []
def cut(n, a, c):
    hit = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK' and t.GetNetname() == n and
           ((is_at(t.GetStart(), a) and is_at(t.GetEnd(), c)) or (is_at(t.GetStart(), c) and is_at(t.GetEnd(), a)))]
    if not hit: raise SystemExit(f'{n} {a}-{c} not found')
    for t in hit: b.RemoveNative(t); _keep.append(t)
def trk(n, pts, layer, w=0.2):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetLayer(layer); t.SetWidth(mm(w)); t.SetNet(b.FindNet(n)); b.Add(t)

old = b.FindFootprintByReference('SW1')
nets = {p.GetNumber(): p.GetNet() for p in old.Pads()}; path = old.GetPath()
name = 'RotaryEncoder_Bourns_Horizontal_PEC09-2xxxF-Sxxxx'
new = pcbnew.FootprintLoad(LIB + '/Rotary_Encoder.pretty', name)
new.SetFPID(pcbnew.LIB_ID('Rotary_Encoder', name)); new.SetReference('SW1'); new.SetValue('ENC PEC09 horiz'); new.SetPath(path)
new.SetAttributes(old.GetAttributes()); b.RemoveNative(old); _keep.append(old)
b.Add(new); new.SetOrientationDegrees(270); new.SetPosition(P(85.5, 75.0))
for p in new.Pads(): p.SetNet(nets[p.GetNumber()])
new.Value().SetVisible(False)
new.Models().clear(); m = pcbnew.FP_3DMODEL(); m.m_Filename = '${KIPRJMOD}/hamref.3dshapes/ENC_PEC09-2320F.wrl'
m.m_Scale = pcbnew.VECTOR3D(1, 1, 1); m.m_Rotation = pcbnew.VECTOR3D(0, 0, 0); m.m_Offset = pcbnew.VECTOR3D(0, 0, 0); new.Models().push_back(m)
WANT = {'A': (85.5, 75.0), 'C': (88.0, 75.0), 'B': (90.5, 75.0), 'S1': (85.5, 68.75), 'S2': (90.5, 68.75)}
for p in new.Pads():
    if not is_at(p.GetPosition(), WANT[p.GetNumber()]): raise SystemExit(f'pad {p.GetNumber()} at {xy(p.GetPosition())}')

cut('ENC_A', (85.5, 77.5), (75.13, 77.5)); trk('ENC_A', [(75.13, 77.5), (83.0, 77.5), (85.5, 75.0)], I2)
cut('ENC_SW', (80.47, 69.97), (85.5, 75.0)); trk('ENC_SW', [(80.47, 69.97), (81.69, 68.75), (85.5, 68.75)], I2)
cut('ENC_B', (90.5, 77.5), (80.34, 67.34)); trk('ENC_B', [(80.34, 67.34), (86.8, 67.34), (87.4, 67.94), (87.4, 71.9), (90.5, 75.0)], I2)
cut('5V_MAIN', (93.38, 58.98), (81.66, 70.7)); trk('5V_MAIN', [(93.38, 58.98), (87.0, 65.36), (82.5, 65.36), (82.0, 65.86), (82.0, 70.36), (81.66, 70.7)], F, 0.5)
for t in [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetname() == 'GND']:
    if is_at(t.GetPosition(), (88.0, 76.0)): b.RemoveNative(t); _keep.append(t)          # under the C pad
    elif is_at(t.GetPosition(), (85.0, 70.0)): t.SetPosition(P(84.0, 72.0))                # clear of the S1 pad

for g in new.GraphicalItems():                                                        # body outline: stop the silk 0.5 mm before the board edge
    if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() in ('MGRAPHIC', 'FP_SHAPE'):
        for get, put in ((g.GetStart, g.SetStart), (g.GetEnd, g.SetEnd)):
            if xy(get())[1] > 79.5: put(P(xy(get())[0], 79.5))
        g.SetLocalCoord()
t = new.Reference(); t.SetLayer(pcbnew.F_SilkS); t.SetVisible(True); t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); t.SetTextThickness(mm(0.15))
t.SetKeepUpright(True); t.SetTextAngleDegrees((0 - new.GetOrientationDegrees()) % 360); t.SetPosition(P(94.8, 67.6))
for d in b.GetDrawings():
    if d.GetClass() == 'PCB_TEXT' and d.GetText() == 'ENCODER' and d.GetLayer() == pcbnew.F_SilkS: d.SetPosition(P(90.7, 65.7))
# RP2350-Plus: mark the USB-C end and pin 1 inside the module outline
for s_, x, y, h in (('USB-C END', 82.0, 3.6, 1.2), ('1', 75.3, 2.9, 1.0)):
    t = pcbnew.PCB_TEXT(b); t.SetText(s_); t.SetLayer(pcbnew.F_SilkS); t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h))); t.SetTextThickness(mm(0.15)); t.SetPosition(P(x, y)); b.Add(t)
b.Save(sys.argv[2]); print('eco 2026-12-24 done')
