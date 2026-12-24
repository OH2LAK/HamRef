"""Generate HamREF proto v0.1 PCB (KiCad 7 pcbnew API): placement, zones, manual RF trace.
Usage: build_pcb.py <project_dir>   (expects parts.json + n.net in tools/ or project dir)"""
import sys, os, re, json, math
import numpy as np
import pcbnew
from pcbnew import FromMM as mm, VECTOR2I

PROJ = sys.argv[1]
PARTS = json.load(open(os.path.join(PROJ, 'parts.json')))
NETL = open(os.path.join(PROJ, 'n.net')).read()
HERE = os.path.dirname(os.path.abspath(__file__))
FPDIR = '/usr/share/kicad/footprints'
OX, OY = 50.0, 40.0           # board origin on sheet
BW, BH = 100.0, 80.0          # board size (AKG 105.26: PCB sits in grooves, free width 98 mm, depth 80 mm)
CORNER_R = 1.5                # light corner rounding
SIDE = 2.3                    # card-guide strip: unmasked (tinned) GND copper along both 80 mm sides, from the edge
FENCE_X = 2.8                 # side via fence centre line, just inside the tinned strip (via stays under mask)
SIDE_KEEP = 3.4               # no parts closer than this to the side edges (strip + fence via + clearance)
REAR_FREE = 10.0              # rear 10 mm strip kept free of parts (pigtail bulkhead bodies behind the rear panel); only the MCU module reaches the edge
# Board coordinates: x 0..100 left to right, y = 0 at the REAR edge, y = 80 at the FRONT edge (seen from above).

# ---- netlist: (ref,pin)->net
pin_net = {}
for name, body in re.findall(r'\(net \(code "\d+"\) \(name "([^"]*)"\)((?:\s*\(node [^\n]*)+)', NETL):
    if name.startswith('unconnected'): continue
    for ref, pin in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', body):
        pin_net[(ref, pin)] = name

board = pcbnew.BOARD()
board.SetCopperLayerCount(4)
ds = board.GetDesignSettings()
ds.SetBoardThickness(mm(1.6))
nets = {}
def net(name):
    if name not in nets:
        ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); nets[name] = ni
    return nets[name]
for n in sorted(set(pin_net.values())): net(n)

def P(x, y): return VECTOR2I(mm(float(OX + x)), mm(float(OY + y)))
def load_fp(fpid):
    lib, name = fpid.split(':')
    d = os.path.join(PROJ, 'hamref.pretty') if lib == 'HamREF' else f'{FPDIR}/{lib}.pretty'
    return pcbnew.FootprintLoad(d, name)

fps = {}
for p in PARTS:
    fp = load_fp(p['fp'])
    fp.SetReference(p['ref']); fp.SetValue(p['value'])
    for pad in fp.Pads():
        n = pin_net.get((p['ref'], pad.GetNumber()))
        if n: pad.SetNet(net(n))
    fps[p['ref']] = fp
    board.Add(fp)
# hide values to keep silk clean
for fp in fps.values():
    fp.Value().SetVisible(False)

def bbox_mm(fp):
    bb = fp.GetBoundingBox(False, False)
    l, t, r, b = bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()
    try:
        cy = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        if cy.GetWidth() > 0: l, t, r, b = min(l, cy.GetLeft()), min(t, cy.GetTop()), max(r, cy.GetRight()), max(b, cy.GetBottom())
    except Exception: pass
    return (l/1e6 - OX, t/1e6 - OY, r/1e6 - OX, b/1e6 - OY)
def place(ref, x, y, rot=0):
    fp = fps[ref]; fp.SetOrientationDegrees(rot); fp.SetPosition(P(x, y))
def pad_pos(ref, num):
    for pad in fps[ref].Pads():
        if pad.GetNumber() == str(num):
            v = pad.GetPosition(); return (v.x/1e6 - OX, v.y/1e6 - OY)
def pads_of(ref): return [(p.GetNumber(), (p.GetPosition().x/1e6-OX, p.GetPosition().y/1e6-OY), p.GetNetname()) for p in fps[ref].Pads()]

# ---- fixed anchors -------------------------------------------------------
ref_by_val = {}
for p in PARTS: ref_by_val.setdefault(p['value'], []).append(p['ref'])
def R_(val, i=0): return ref_by_val[val][i]
SMA, MOD = R_('UFL GNSS ANT'), R_('RP2350-Plus'); LEA = R_('LEA-M8S-0'); OCXO = R_('OSC5A2B02')
BNC_REF, BNC_PPS, BNC_AUX = R_('UFL REF OUT'), R_('UFL 1PPS OUT'), R_('UFL AUX OUT')
ENC = R_('ENC PEC09 horiz'); FPADS = R_('J FRONT PANEL')
SI = R_('Si5351C-B-GM'); DAC = R_('AD5693R'); TPS = R_('TPS2065C'); LDO = R_('LP5907-3.3')
holes = []   # no mounting holes: the board slides into the case grooves
# u.FL connectors with pigtails to the rear-panel bulkheads (SMA, or BNC for the outputs): just inside the free rear strip
def ufl_rot(ref, toward):
    """rotation that puts the u.FL signal pad (1) on the side of 'toward' (dx, dy)"""
    best = None
    for rot in (0, 90, 180, 270):
        fps[ref].SetOrientationDegrees(rot); c = fps[ref].GetPosition(); s = pad_pos(ref, 1)
        v = (s[0] - (c.x/1e6 - OX), s[1] - (c.y/1e6 - OY)); sc = v[0]*toward[0] + v[1]*toward[1]
        if best is None or sc > best[0]: best = (sc, rot)
    return best[1]
UFL_Y = REAR_FREE + 3.0
# (pigtails: the board positions need not match the rear-panel holes; each sits next to its driver)
REF_X = 43.0 + 9.525 + 6.93      # = U7 output pin 4 x (OCXO pin 1 + R23 + U7 offsets below): REF u.FL, R15 and U7 in one line
for ref_, x_ in ((BNC_REF, REF_X), (BNC_PPS, 46.0), (BNC_AUX, 65.0)):
    place(ref_, x_, UFL_Y); place(ref_, x_, UFL_Y, ufl_rot(ref_, (0, 1)))
# MCU module: USB-C receptacle overhangs the module end by 1.3 mm (Waveshare STEP), so the module end sits 1.6 mm
# from the rear edge and the receptacle face 0.3 mm inside it (rear-panel cut-out for the plug)
place(MOD, 82.0, 1.6 + 25.5)
# LEA: pick the rotation that puts RF_IN (pad 16) nearest the rear edge, then the GNSS u.FL right next to it
best = None
for rot in (0, 90, 180, 270):
    place(LEA, 15.5, 28.5, rot)
    a = pad_pos(LEA, 16)
    if best is None or a[1] < best[0]: best = (a[1], rot)
LEA_ROT = best[1]; place(LEA, 15.5, 28.5, LEA_ROT)
_rf = pad_pos(LEA, 16)
place(SMA, _rf[0], _rf[1] - 4.2); place(SMA, _rf[0], _rf[1] - 4.2, ufl_rot(SMA, (0, 1)))
_c = fps[SMA].GetPosition(); _d = pad_pos(SMA, 1)
place(SMA, _c.x/1e6 - OX + (_rf[0] - _d[0]), _c.y/1e6 - OY, fps[SMA].GetOrientationDegrees())   # signal pad straight above RF_IN
OCXO_X, OCXO_Y = 43.0, 34.5
# OCXO: choose rotation putting pads 1 and 3 toward the upper right (towards buffers / Si5351)
best = None
for rot in (0, 90, 180, 270):
    place(OCXO, OCXO_X, OCXO_Y, rot)
    p1 = pad_pos(OCXO, 1); p3 = pad_pos(OCXO, 3)
    score = -(p1[1] + p3[1]) / 2 + 0.7 * (p1[0] + p3[0]) / 2
    if best is None or score > best[0]: best = (score, rot)
OCXO_ROT = best[1]; place(OCXO, OCXO_X, OCXO_Y, OCXO_ROT)
place(LDO, 37, 53)   # (Si5351C is placed with the clock buffers, right of the OCXO)
# OCXO output waveform option for a sine OCXO (DNP by default): bottom side under the OCXO, next to pad 1.
# Offsets from OCXO pad 1 (board mm); R23 (square-wave 0R, fitted) stays on the top side.
SINE_BACK = {'C41': (-3.525, 2.025, 0), 'R24': (-3.525, 0.775, 0), 'D3': (-6.525, 0.775, 90), 'R25': (-6.525, 3.525, 0),
             'R26': (-6.525, 4.775, 0), 'U11': (-6.525, 7.275, 0), 'C42': (-6.525, 9.775, 0), 'R27': (-6.525, 11.025, 0)}
_p1 = pad_pos(OCXO, 1)
for ref_, (dx_, dy_, rot_) in SINE_BACK.items():
    fp_ = fps[ref_]; fp_.SetOrientationDegrees(rot_); fp_.SetPosition(P(_p1[0] + dx_, _p1[1] + dy_))
    fp_.Flip(fp_.GetPosition(), False); fp_.Reference().SetVisible(False)
for ref, xy in {R_('J RESET GNSS (short=reset)'): (62.5, 60), R_('J RUN (short=MCU reset)'): (70, 60),
                R_('J SPARE GPIO'): (77, 56)}.items():
    place(ref, *xy)
# front edge: right-angle encoder (body front face on the board edge, bushing + shaft through the front panel) and the
# three edge pads (5V / DIN / GND) for the front-panel LED PCB
ENC_X = 88.0
for rot in (0, 90, 180, 270):
    place(ENC, 0, 0, rot)
    _A, _S1, _B = pad_pos(ENC, 'A'), pad_pos(ENC, 'S1'), pad_pos(ENC, 'B')
    _ex = ((_S1[0]-_A[0])/6.25, (_S1[1]-_A[1])/6.25); _ey = ((_B[0]-_A[0])/5, (_B[1]-_A[1])/5)
    def _loc(lx, ly): return (_A[0] + lx*_ex[0] + ly*_ey[0], _A[1] + lx*_ex[1] + ly*_ey[1])
    face, back = _loc(-5.0, 2.5), _loc(8.3, 2.5)          # PEC09: mounting face 5.0 mm in front of the A/C/B row
    if face[1] > back[1] + 1: break
place(ENC, ENC_X - face[0], BH - face[1], rot)   # pads are relative to the footprint origin at (0, 0)
PAD_Y = BH - 0.3 - 1.25
place(FPADS, 69.85, PAD_Y)          # pads at x 61.6 ... 78.1 (3V3, SCL, SDA, DIN, 5V, GND)
for pad in fps[ENC].Pads():
    if pad.GetNumber() == 'SH': pad.SetNet(net('GND'))
place(R_('5V_EXT'), 7, 60); place(R_('JP1 PWR SEL'), 17, 60)

# ---- occupancy grid (0.25 mm) -------------------------------------------
G = 0.25
NX, NY = int(BW/G), int(BH/G)
occ = np.zeros((NY, NX), dtype=bool)
def mark(x0, y0, x1, y1, m=0.0):
    i0 = max(0, int((x0-m)/G)); i1 = min(NX, int(math.ceil((x1+m)/G)))
    j0 = max(0, int((y0-m)/G)); j1 = min(NY, int(math.ceil((y1+m)/G)))
    if i1 > i0 and j1 > j0: occ[j0:j1, i0:i1] = True
# board margin
mark(-1, -1, BW+1, REAR_FREE); mark(-1, BH-1.5, BW+1, BH+1); mark(-1, -1, SIDE_KEEP, BH+1); mark(BW-SIDE_KEEP, -1, BW+1, BH+1)   # rear free strip, card-guide strips
# OLED glass, FPC and its parts sit on the inside of the front panel, about 2 mm above the board: keep tall parts away
mark(14.0, BH - 4.0, 62.0, BH + 1)
placed = set([SMA, BNC_REF, BNC_PPS, BNC_AUX, MOD, LEA, OCXO, LDO, ENC, FPADS] +
             [R_(v) for v in ('J RESET GNSS (short=reset)','J RUN (short=MCU reset)','J SPARE GPIO','5V_EXT','JP1 PWR SEL')])
for ref in placed:
    x0, y0, x1, y1 = bbox_mm(fps[ref]); mark(x0, y0, x1, y1, 0.3 if ref in (OCXO, SI, LDO) else 0.9)   # small parts may sit close to the OCXO can and the ICs
# keep the 50 ohm RF trace corridor (SMA -> LEA RF_IN) free of other parts
_a = pad_pos(SMA, 1); _b = pad_pos(LEA, 16)
_mid = (_a[0], _b[1]) if abs(_a[0]-_b[0]) < abs(_a[1]-_b[1]) else (_b[0], _a[1])
for (_p, _q) in ((_a, _mid), (_mid, _b)):
    mark(min(_p[0], _q[0]) - 0.3, min(_p[1], _q[1]) - 0.3, max(_p[0], _q[0]) + 0.3, max(_p[1], _q[1]) + 0.3, 1.0)
# logo + title keep-out (silk artwork must not be buried under parts)
_lg = json.load(open(os.path.join(HERE, 'logo', 'hamref_logo.json')))
LOGO_X, LOGO_Y, LOGO_W = 5.0, 46.8, 26.0
mark(LOGO_X - 0.5, LOGO_Y - 0.5, LOGO_X + LOGO_W + 0.5, LOGO_Y + LOGO_W * _lg['h'] / _lg['w'] + 0.5)
mark(5.5, 68.4, 46.0, 70.6)
mark(7.0, 69.5, 62.0, BH)          # test-point row + labels (placed later at y = 76.6)
# module keep-out for components: whole module footprint
x0, y0, x1, y1 = bbox_mm(fps[MOD]); mark(x0, y0, x1, y1, 0.5)

def integral(a):
    s = np.zeros((a.shape[0]+1, a.shape[1]+1), dtype=np.int32)
    s[1:, 1:] = a.cumsum(0).cumsum(1); return s
def valid_mask(w, h):
    s = integral(occ); wi = int(math.ceil(w/G)); hi = int(math.ceil(h/G))
    m = np.zeros((NY, NX), dtype=bool)
    # window top-left (j,i) covering [j:j+hi, i:i+wi]
    J = NY - hi + 1; I = NX - wi + 1
    tot = s[hi:hi+J, wi:wi+I] - s[0:J, wi:wi+I] - s[hi:hi+J, 0:I] + s[0:J, 0:I]
    m[:J, :I] = (tot == 0)
    return m, wi, hi

yy, xx = np.mgrid[0:NY, 0:NX]
cx_grid = (xx + 0.5) * G; cy_grid = (yy + 0.5) * G

def target_points(ref, anchor, avoid_gnd=True):
    """pads of anchor sharing a net with part (excluding GND), else all anchor pads"""
    mine = {p.GetNetname() for p in fps[ref].Pads() if p.GetNetname()}
    pts = [pos for (num, pos, nn) in pads_of(anchor) if nn in mine and nn != 'GND']
    if not pts: pts = [pos for (num, pos, nn) in pads_of(anchor)]
    return pts

# net-based anchor override: part's non-bus nets touching exactly one non-passive part
def is_passive(ref):
    p = next(q for q in PARTS if q['ref'] == ref)
    return p['lib'].split(':')[1] in ('R', 'C', 'C_Polarized', 'FerriteBead', 'D_Schottky', 'D_TVS', 'Polyfuse', 'Thermistor_NTC', 'TestPoint')
net_members = {}
for (ref, pin), n in pin_net.items(): net_members.setdefault(n, set()).add(ref)
def anchor_for(p):
    cands = {}
    for pad in fps[p['ref']].Pads():
        n = pad.GetNetname()
        if not n or n == 'GND': continue
        mem = [r for r in net_members.get(n, ()) if r != p['ref'] and not is_passive(r) and not r.startswith('H')]
        if 0 < len(mem) <= 2:
            for r in mem: cands[r] = cands.get(r, 0) + 1
    if cands: return max(cands, key=cands.get)
    return p['near']

def place_free(ref, anchor, minfrac=0.0):
    x0, y0, x1, y1 = bbox_mm(fps[ref]); w = x1-x0+1.2; h = y1-y0+1.2
    m, wi, hi = valid_mask(w, h)
    tp = target_points(ref, anchor)
    d = np.full((NY, NX), 1e9)
    # window centre
    cwx = cx_grid + (wi*G)/2 - G/2; cwy = cy_grid + (hi*G)/2 - G/2
    for (tx, ty) in tp:
        d = np.minimum(d, np.hypot(cwx - tx, cwy - ty))
    d[~m] = 1e9
    j, i = np.unravel_index(np.argmin(d), d.shape)
    if d[j, i] >= 1e9: raise SystemExit(f'no space for {ref}')
    # footprint origin such that bbox centre lands at window centre
    ccx = (x0+x1)/2; ccy = (y0+y1)/2     # bbox centre relative origin?  bbox_mm is absolute (placed at current pos)
    cur = fps[ref].GetPosition(); px = cur.x/1e6 - OX; py = cur.y/1e6 - OY
    offx = ccx - px; offy = ccy - py
    nx = i*G + wi*G/2 - offx; ny = j*G + hi*G/2 - offy
    place(ref, nx, ny)
    x0, y0, x1, y1 = bbox_mm(fps[ref]); mark(x0, y0, x1, y1, 0.5)

# special: anchors placed relative to pads
def _best_spot(ref, tx, ty, rots):
    """nearest free window to (tx, ty) over the given rotations -> (dist, x, y, rot)"""
    best = None
    for rot in rots:
        place(ref, tx, ty, rot)
        x0, y0, x1, y1 = bbox_mm(fps[ref]); sp = 0.7 if ref[0] in 'RCLFT' else 1.2; w = x1-x0+sp; h = y1-y0+sp
        m, wi, hi = valid_mask(w, h)
        d = np.hypot(cx_grid + wi*G/2 - G/2 - tx, cy_grid + hi*G/2 - G/2 - ty); d[~m] = 1e9
        j, i = np.unravel_index(np.argmin(d), d.shape)
        if d[j, i] >= 1e9: continue
        cur = fps[ref].GetPosition(); px = cur.x/1e6 - OX; py = cur.y/1e6 - OY
        cand = (d[j, i], i*G + wi*G/2 - ((x0+x1)/2 - px), j*G + hi*G/2 - ((y0+y1)/2 - py), rot)
        if best is None or cand[0] < best[0] - 0.2: best = cand      # prefer the first rotation unless clearly closer
    if best is None: raise SystemExit(f'no space for {ref}')
    return best
def place_near_pad(ref, tgt_ref, tgt_pad, rot=0, rots=None):
    tx, ty = pad_pos(tgt_ref, tgt_pad)
    rots = rots or ((rot, rot + 90) if len(fps[ref].Pads()) <= 3 and ref[0] in 'RCLFDT' else (rot,))
    d_, x_, y_, r_ = _best_spot(ref, tx, ty, rots)
    place(ref, x_, y_, r_)
    x0, y0, x1, y1 = bbox_mm(fps[ref]); mark(x0, y0, x1, y1, 0.25 if ref[0] in 'RCLFT' else 0.4); placed.add(ref)

def place_near_xy(ref, x, y, rot=0):
    """nearest free spot to (x, y) (bbox centre)"""
    rots = (rot, rot + 90) if len(fps[ref].Pads()) <= 3 and ref[0] in 'RCLFDT' else (rot,)
    d_, x_, y_, r_ = _best_spot(ref, x, y, rots)
    place(ref, x_, y_, r_)
    x0, y0, x1, y1 = bbox_mm(fps[ref]); mark(x0, y0, x1, y1, 0.4); placed.add(ref)

buf33 = R_('74LVC1G17', 1); buf_gnss = R_('74LVC1G17', 0); buf5 = R_('74AHCT1G125', 0); pps_buf = R_('74LVC1G125'); led_buf = R_('74AHCT1G125', 1)
_o1 = pad_pos(OCXO, 1); _o3 = pad_pos(OCXO, 3); _o5 = pad_pos(OCXO, 5)
def put(ref, x, y, rot=0):
    """fixed spot for a critical part (absolute board mm, footprint origin)"""
    place(ref, x, y, rot); x0, y0, x1, y1 = bbox_mm(fps[ref]); mark(x0, y0, x1, y1, 0.3); placed.add(ref)
# 10 MHz clock cluster right of the OCXO output pin (pin 1 is under the can, 3.5 mm from its right edge):
# pin 1 -> R23 -> U7 (5 V buffer) -> R15 -> REF u.FL above, and U6 (3.3 V buffer) -> R14 -> Si5351 CLKIN + MCU GP7
def best_rot(ref, x, y, targets, rots=(0, 90, 180, 270)):
    """rotation that puts each listed pad nearest its target point"""
    best = None
    for r in rots:
        place(ref, x, y, r); s = sum(math.dist(pad_pos(ref, n), q) for n, q in targets.items())
        if best is None or s < best[0]: best = (s, r)
    return best[1]
R23 = R_('0R SQUARE')
put(R23, _o1[0] + 5.5, _o1[1])
_r23 = pad_pos(R23, 2); _j3 = pad_pos(BNC_REF, 1); _j5 = pad_pos(BNC_AUX, 1)
# column right of the OCXO (can edge x = pin 1 + 3.5), hand-placed: U7 (REF buffer, output up to the REF u.FL),
# Si5351C (CLK0 up to the AUX u.FL, CLKIN on its right), U6 (3.3 V buffer -> R14 -> Si5351 CLKIN + MCU GP7).
# R23 (pin 1 -> output node) sits beside the can; the node runs up to U7 and down to U6 along the can.
_X, _Y = _o1                      # OCXO pin 1
_n = _r23[0]                      # x of the output node (R23 pin 2): U7 pin 2 straight above it, U6 pin 2 straight below
put(buf5, _n, _Y - 5.2, 90)                   # pins 4/5 up, 1-3 down (input pin 2 at the bottom)
put(SI, _X + 11.5, _Y - 0.5, 90)              # CLK0 (13) top towards the AUX u.FL, CLKIN (6) right-bottom, supplies on all sides
put(buf33, _n + 1.14, _Y + 5.2, 0)            # input pin 2 left, output pin 4 right-bottom, VCC pin 5 right-top
_c13 = pad_pos(SI, 13)
put('R19', _c13[0], _c13[1] - 1.9, 90)
put('TP12', _c13[0] + 2.3, _c13[1] - 4.0)
_p4 = pad_pos(buf5, 4); _rx, _ry = _p4[0], (_j3[1] + 0.55 + _p4[1] - 0.55) / 2
put('R15', _rx, _ry, best_rot('R15', _rx, _ry, {1: _p4, 2: _j3}, (90, 270)))   # in line between U7 pin 4 and the REF u.FL
put('R14', pad_pos(buf33, 4)[0] + 1.9, pad_pos(buf33, 4)[1], 0)
# corridors kept free of other parts: AUX (R19 -> u.FL) and the OCXO output node (R23 -> U7 and U6)
mark(_j5[0] - 0.6, _j5[1] + 0.6, pad_pos('R19', 2)[0] + 0.6, pad_pos('R19', 2)[1] - 0.3)
mark(_n - 0.5, pad_pos(buf5, 2)[1] + 0.5, _n + 0.5, pad_pos(buf33, 2)[1] - 0.4)
put('TP11', _n, pad_pos(buf33, 2)[1] + 3.4)      # OCXO output test point at the end of the node, below U6
_c6 = pad_pos(SI, 6); _r14 = pad_pos('R14', 2)        # U6 -> R14 -> Si5351 CLKIN (right-bottom pin): keep the way free
mark(_r14[0] - 0.4, _c6[1] + 0.4, _c6[0] + 1.0, _r14[1] + 0.6)
# EFC: DAC above the OCXO EFC pin (3), the RC chain between them
put(DAC, _o3[0] + 2.0, _o3[1] - 10.5, 180)    # VOUT (10) bottom-left towards the EFC pin, I2C on the left, VDD on the right
put('RT1', _o5[0] - 5.5, _o5[1] + 5.0)        # NTC against the bottom of the OCXO can
for ref_, dx_, dy_ in (('C23', 0.0, -4.6), ('R11', -2.8, -4.6)):
    place_near_xy(ref_, _o3[0] + dx_, _o3[1] + dy_)
place_near_pad('R9', DAC, 10); place_near_pad('C22', 'R9', 2); place_near_pad('R10', 'C22', 1)
# 1PPS output: buffer right under its u.FL
_pj = pad_pos(BNC_PPS, 1)
put(pps_buf, _pj[0] + 3.5, _pj[1] + 3.0)
# GNSS antenna open-circuit detection above the LEA-M8S antenna pins (18-20), bias resistor R5 right below the comparator
put('U12', 16.00, 12.70, 90); put('R28', 18.39, 12.07, 90); put('R29', 19.90, 11.56, 0); put('C43', 13.25, 11.56, 180); put('TP15', 12.00, 13.90)
put('R5', 17.88, 15.38, 180)
place_near_pad(TPS, OCXO, 5)
place_near_pad(buf_gnss, LEA, 28)
place_near_pad(led_buf, FPADS, 4)
# critical passives right at their pins, before anything else can take the space
for ref_, a_, pad_ in (('C26', buf33, 5), ('C27', buf5, 5), ('R16', pps_buf, 4), ('C28', pps_buf, 5),
                       ('C30', SI, 10), ('C31', SI, 11), ('C32', SI, 14), ('C33', SI, 18), ('C34', SI, 20)):
    place_near_pad(ref_, a_, pad_)
for tp_, a_, pad_ in (('TP10', 'C23', 1), ('TP13', 'R16', 2)):
    place_near_pad(tp_, a_, pad_)

# passives next to the pin they serve, most critical first: (part, anchor part, anchor pad)
ANCHORS = [
    # Si5351C: one 100 nF per supply pin, then the bulk cap and the ferrite
    ('C30', SI, 10), ('C31', SI, 11), ('C32', SI, 14), ('C33', SI, 18), ('C34', SI, 20), ('C29', SI, 20), ('FB2', 'C29', 1),
    ('TP12', 'R19', 2), ('R17', SI, 7), ('R18', SI, 3), ('Y1', SI, 1),
    # buffers: decoupling on the supply pin, series resistor on the output pin
    ('C17', buf_gnss, 5), ('C40', led_buf, 5), ('R22', led_buf, 4),
    # DAC + EFC filter chain to OCXO pin 3, readback divider top at the OCXO
    ('C20', DAC, 1), ('C21', DAC, 1), ('C19', DAC, 2), ('C18', DAC, 9), ('R7', DAC, 8), ('R8', DAC, 7),
    ('FB1', DAC, 1), ('C9', DAC, 1), ('C10', DAC, 1),
    # OCXO supply switch and the NTC on the OCXO can
    ('C4', TPS, 1), ('C3', TPS, 1), ('C5', TPS, 1), ('R1', TPS, 4), ('R2', TPS, 3), ('R13', 'RT1', 1),
    # GNSS
    ('C15', LEA, 6), ('C16', LEA, 6), ('C14', LEA, 6), ('C13', LEA, 18), ('R5', LEA, 18), ('C12', LEA, 19), ('R6', LEA, 27),
    # LDO
    ('C6', LDO, 1), ('C7', LDO, 5), ('C8', LDO, 5),
    # MCU module: ADC filters and dividers at the ADC pins, I2C pull-ups, encoder RC, 3V3 decoupling
    ('C37', MOD, 15), ('C38', MOD, 16), ('C39', MOD, 17),
    ('D2', MOD, 39), ('F1', MOD, 40),
    # 5 V input
    ('D1', R_('JP1 PWR SEL'), 2), ('C2', R_('JP1 PWR SEL'), 2), ('C1', R_('JP1 PWR SEL'), 2),
]
for ref_, a_, pad_ in ANCHORS:
    if ref_ in fps and ref_ not in placed: place_near_pad(ref_, a_, pad_)
place_near_pad('R20', SI, 5); place_near_pad('R21', SI, 4)     # I2C0 pull-ups on the bus, at the Si5351C (front-panel pads need their silk)
# ADC filter caps and dividers at the module's ADC pins: 0402 in the strip right of the castellated pads
for ref_, pin_, dx_ in (('C24', 34, 3.7), ('C25', 32, 4.5), ('C11', 31, 4.3)):
    _q = pad_pos(MOD, pin_); put(ref_, _q[0] + dx_, _q[1], 0)
put('R12', 95.60, 16.95, 0); put('R4', 96.10, 27.90, 0); put('R3', 96.10, 29.20, 180)
for ref_ in ('C36', 'C35'):
    if ref_ not in placed: place_near_xy(ref_, 88.0, 57.0)
# jumpers next to the part they configure
place_near_pad(R_('JP3 1PPS SRC (1-2 GNSS, 2-3 MCU)'), pps_buf, 2)

# ---- remaining passives / TPs ---------------------------------------------
rest = [p for p in PARTS if p['ref'] not in placed and p['ref'] not in SINE_BACK]
tps = [p for p in rest if p['lib'].endswith('TestPoint')]   # (TP10-TP13 already sit on their nets)
rest = [p for p in rest if p not in tps]
def area(p):
    x0, y0, x1, y1 = bbox_mm(fps[p['ref']]); return (x1-x0)*(y1-y0)
rest.sort(key=lambda p: -area(p))
for p in rest:
    a = anchor_for(p)
    if a is None or a not in fps: a = LEA
    place_free(p['ref'], a)
# ---- turn two-pin parts end for end where that shortens their links ---------------------------------
# (cost = for each non-GND pad, the distance to the nearest pad of the same net on another part)
def _link_cost(f):
    s = 0.0
    for p in f.Pads():
        n = p.GetNetname()
        if not n or n == 'GND': continue
        q = p.GetPosition(); best = None
        for g in board.GetFootprints():
            if g.GetReference() == f.GetReference(): continue
            for o in g.Pads():
                if o.GetNetname() == n:
                    d = math.hypot((o.GetPosition().x - q.x)/1e6, (o.GetPosition().y - q.y)/1e6)
                    best = d if best is None or d < best else best
        s += best or 0.0
    return s
_turned = []
for _pass in range(2):
    for f in board.GetFootprints():
        ps = [p for p in f.Pads() if p.GetNumber()]
        if len(ps) != 2 or f.GetReference()[0] not in 'RCLFD' or f.GetReference().startswith('RT') or f.GetReference() in ('R3', 'R28', 'R29', 'C43', 'R5'): continue
        c0 = _link_cost(f); r0 = f.GetOrientationDegrees()
        f.SetOrientationDegrees(r0 + 180); c1 = _link_cost(f)
        if c1 < c0 - 0.5: _turned.append(f.GetReference())
        else: f.SetOrientationDegrees(r0)
print('turned end for end:', ' '.join(sorted(set(_turned))))

# test points: on the signal nets right at the net (no long stubs), the rest in a row along the front edge
NEAR_TP = {'TP5': ('C20', None), 'TP9': (LEA, None), 'TP2': (OCXO, None)}
row = 0
for p in tps:
    if p['ref'] in NEAR_TP:
        a_, pad_ = NEAR_TP[p['ref']]
        if pad_ is None: place_free(p['ref'], a_)
        else: place_near_pad(p['ref'], a_, pad_)
        continue
    place(p['ref'], 9 + row*5.0, 76.6); row += 1

# ---- outline ------------------------------------------------------------
def edge_seg(p, q):
    e = pcbnew.PCB_SHAPE(board); e.SetShape(pcbnew.SHAPE_T_SEGMENT); e.SetStart(P(*p)); e.SetEnd(P(*q)); e.SetLayer(pcbnew.Edge_Cuts); e.SetWidth(mm(0.1)); board.Add(e)
def edge_arc(c, a0, a1):
    R = CORNER_R; am = (a0 + a1) / 2
    pt = lambda a: (c[0] + R*math.cos(math.radians(a)), c[1] + R*math.sin(math.radians(a)))
    e = pcbnew.PCB_SHAPE(board); e.SetShape(pcbnew.SHAPE_T_ARC); e.SetArcGeometry(P(*pt(a0)), P(*pt(am)), P(*pt(a1)))
    e.SetLayer(pcbnew.Edge_Cuts); e.SetWidth(mm(0.1)); board.Add(e)
R_c = CORNER_R
edge_seg((R_c, 0), (BW-R_c, 0)); edge_seg((BW, R_c), (BW, BH-R_c)); edge_seg((BW-R_c, BH), (R_c, BH)); edge_seg((0, BH-R_c), (0, R_c))
edge_arc((R_c, R_c), 180, 270); edge_arc((BW-R_c, R_c), 270, 360); edge_arc((BW-R_c, BH-R_c), 0, 90); edge_arc((R_c, BH-R_c), 90, 180)

# ---- zones --------------------------------------------------------------
def add_zone(layer, netname, inset=0.6):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(net(netname))
    o = pcbnew.SHAPE_LINE_CHAIN()
    c = 1.3
    for (x, y) in [(inset+c, inset), (BW-inset-c, inset), (BW-inset, inset+c), (BW-inset, BH-inset-c), (BW-inset-c, BH-inset), (inset+c, BH-inset), (inset, BH-inset-c), (inset, inset+c)]: o.Append(mm(OX+x), mm(OY+y))
    o.SetClosed(True); z.Outline().AddOutline(o)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL); z.SetMinThickness(mm(0.2))
    board.Add(z); return z
add_zone(pcbnew.In1_Cu, 'GND')
if os.environ.get('IN2_3V3'): add_zone(pcbnew.In2_Cu, '3V3')
if os.environ.get('BCU_POUR'): add_zone(pcbnew.B_Cu, 'GND')
# keep-out under the module body (no tracks/vias on top between the pad rows)
ko = pcbnew.ZONE(board); ko.SetIsRuleArea(True)
ko.SetLayerSet(pcbnew.LSET(pcbnew.F_Cu)); ko.SetDoNotAllowTracks(True); ko.SetDoNotAllowVias(True); ko.SetDoNotAllowPads(False)
ko.SetDoNotAllowCopperPour(False); ko.SetDoNotAllowFootprints(False)
mx, my = pad_pos(MOD, 1)[0] + 3.0, pad_pos(MOD, 1)[1] - 1.0
o = pcbnew.SHAPE_LINE_CHAIN()
x_l = pad_pos(MOD, 1)[0] + 1.75; x_r = pad_pos(MOD, 40)[0] - 1.75
for (x, y) in [(x_l, -1.0), (x_r, -1.0), (x_r, 54), (x_l, 54)]: o.Append(mm(OX+x), mm(OY+y))
o.SetClosed(True); ko.Outline().AddOutline(o); board.Add(ko)

# edge keep-out bands (no tracks/vias within 0.5 mm of the outline)
for (x0_, y0_, x1_, y1_) in [(-1, -1, BW+1, 0.5), (-1, BH-0.5, BW+1, BH+1), (-1, -1, FENCE_X + 0.55, BH+1), (BW - FENCE_X - 0.55, -1, BW+1, BH+1)]:   # side bands are removed by gnd_finish (GND strip + vias go there)
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True)
    ls_ = pcbnew.LSET()
    for L_ in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu): ls_.AddLayer(L_)
    z.SetLayerSet(ls_); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False)
    z.SetDoNotAllowCopperPour(False); z.SetDoNotAllowFootprints(False)
    ol = pcbnew.SHAPE_LINE_CHAIN()
    for (x, y) in [(x0_, y0_), (x1_, y0_), (x1_, y1_), (x0_, y1_)]: ol.Append(mm(OX+x), mm(OY+y))
    ol.SetClosed(True); z.Outline().AddOutline(ol); board.Add(z)
# ---- net classes ---------------------------------------------------------
ns = ds.m_NetSettings
ns.m_DefaultNetClass.SetTrackWidth(mm(0.2)); ns.m_DefaultNetClass.SetClearance(mm(0.2))
ns.m_DefaultNetClass.SetViaDiameter(mm(0.6)); ns.m_DefaultNetClass.SetViaDrill(mm(0.3))
pw = pcbnew.NETCLASS('Power'); pw.SetTrackWidth(mm(0.5)); pw.SetClearance(mm(0.2)); pw.SetViaDiameter(mm(0.8)); pw.SetViaDrill(mm(0.4))
ns.m_NetClasses['Power'] = pw
for n in ('5V_MAIN', '5V_OCXO', '5V_USB', '5V_EXT', 'VSYS', 'VBUS_MOD', '3V3', '3V3_GNSS'):
    if n in nets: nets[n].SetNetClass(pw)
ds.m_MinClearance = mm(0.15)
try: ds.m_CopperEdgeClearance = mm(0.0)
except Exception: pass

# ---- RF trace (50 ohm microstrip on F.Cu over In1 GND, ~0.37 mm for 0.21 mm prepreg) -----
a = pad_pos(SMA, 1); b = pad_pos(LEA, 16)
def seg(p, q, w, layer, netname):
    t = pcbnew.PCB_TRACK(board); t.SetStart(P(*p)); t.SetEnd(P(*q)); t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(net(netname)); t.SetLocked(True); board.Add(t)
# two-segment route with a 45 deg-ish dogleg
mid = (a[0], b[1]) if abs(a[0]-b[0]) < abs(a[1]-b[1]) else (b[0], a[1])
seg(a, mid, 0.37, pcbnew.F_Cu, 'GNSS_RF'); seg(mid, b, 0.37, pcbnew.F_Cu, 'GNSS_RF')


pre_vias = []   # escape vias are placed first so the GND fan-out vias keep their distance
def escape_via(ref, padnum, netname, dist=1.0):
    pc = pad_pos(ref, padnum); ic = fps[ref].GetPosition(); icx = ic.x/1e6 - OX; icy = ic.y/1e6 - OY
    dx, dy = pc[0]-icx, pc[1]-icy; L = math.hypot(dx, dy) or 1.0
    # snap to dominant axis
    if abs(dx) > abs(dy): dx, dy = math.copysign(1, dx), 0
    else: dx, dy = 0, math.copysign(1, dy)
    q = (pc[0] + dx*dist, pc[1] + dy*dist)
    seg(pc, q, 0.2, pcbnew.F_Cu, netname)
    v = pcbnew.PCB_VIA(board); v.SetPosition(P(*q)); v.SetNet(net(netname)); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetLocked(True); board.Add(v); pre_vias.append(q)
# ---- GND fan-out vias (stitch SMD GND pads to the In1 plane before autorouting) --------
def rect_dist(px, py, r):
    dx = max(r[0]-px, 0, px-r[2]); dy = max(r[1]-py, 0, py-r[3]); return math.hypot(dx, dy)
pad_rects = []
for ref, fp in fps.items():
    for pad in fp.Pads():
        bb = pad.GetBoundingBox()
        pad_rects.append((bb.GetLeft()/1e6-OX, bb.GetTop()/1e6-OY, bb.GetRight()/1e6-OX, bb.GetBottom()/1e6-OY, pad.GetNetname(), pad.GetAttribute()))
vias_xy = list(pre_vias)
VIA_D, VIA_DR = 0.6, 0.3
def add_via(x, y):
    v = pcbnew.PCB_VIA(board); v.SetPosition(P(x, y)); v.SetNet(net('GND')); v.SetWidth(mm(VIA_D)); v.SetDrill(mm(VIA_DR))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetLocked(True); board.Add(v); vias_xy.append((x, y))
fp_keepouts = [z for f_ in fps.values() for z in f_.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
def in_fp_keepout(x, y, r=0.35):
    for z in fp_keepouts:
        for dx, dy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)):
            if z.Outline().Contains(P(x + dx, y + dy)): return True
    return False
def via_ok(x, y, own):
    if in_fp_keepout(x, y): return False
    if x < SIDE_KEEP or y < 1.2 or x > BW-SIDE_KEEP or y > BH-1.2: return False
    for r in pad_rects:
        if r[4] == 'GND' and r is own: continue
        d = rect_dist(x, y, r)
        need = 0.3 + (0.2 if r[4] != 'GND' else 0.0) + 0.05
        if r[4] != 'GND' and d < need: return False
        if r[4] == 'GND' and d < 0.0 and r is not own: pass
    for (vx, vy) in vias_xy:
        if math.hypot(x-vx, y-vy) < 0.9: return False
    # keep out of module body region
    if x_l - 0.5 < x < x_r + 0.5 and -1 < y < 54.5: return False
    return True
def via_ok_pt(x, y, own):
    for r in pad_rects:
        if r[4] == 'GND': continue
        if rect_dist(x, y, r) < 0.125 + 0.2 + 0.05: return False
    return True
nfan = 0; nfail = []
for ref, fp in fps.items():
    if ref in holes: continue
    for pad in fp.Pads():
        if pad.GetNetname() != 'GND' or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD: continue
        bb = pad.GetBoundingBox(); w = bb.GetWidth()/1e6; h = bb.GetHeight()/1e6
        cx = bb.GetCenter().x/1e6 - OX; cy = bb.GetCenter().y/1e6 - OY
        own = next(r for r in pad_rects if abs((r[0]+r[2])/2-cx) < 1e-3 and abs((r[1]+r[3])/2-cy) < 1e-3 and r[4] == 'GND')
        if ref in (FPADS,): continue                 # edge pads: GND via fence and pour do it
        if min(w, h) >= 2.0:
            for ox_, oy_ in ((-0.7, -0.7), (0.7, -0.7), (-0.7, 0.7), (0.7, 0.7)):
                add_via(cx + ox_, cy + oy_); nfan += 1
            continue
        if min(w, h) >= 1.6 and via_ok(cx, cy, own):
            add_via(cx, cy); nfan += 1; continue
        done = False
        for d in [max(w, h)/2 + 0.45 + 0.25*k for k in range(0, 14)]:
            for ang in range(0, 360, 20):
                x = cx + d*math.cos(math.radians(ang)); y = cy + d*math.sin(math.radians(ang))
                if via_ok(x, y, own) and all(via_ok_pt(cx+(x-cx)*t, cy+(y-cy)*t, own) for t in (0.25, 0.5, 0.75)):
                    seg((cx, cy), (x, y), 0.25, pcbnew.B_Cu if fp.IsFlipped() else pcbnew.F_Cu, 'GND'); add_via(x, y); nfan += 1; done = True; break
            if done: break
        if not done: nfail.append((ref, pad.GetNumber()))
print('GND fanout vias', nfan, 'failed', nfail)

# same-net neighbouring pads that cannot be routed between: tie directly (DAC VLOGIC/RESET)
a = pad_pos(DAC, 2); c = pad_pos(DAC, 3)
seg(a, c, 0.25, pcbnew.F_Cu, '3V3')
# ---- 3D models -----------------------------------------------------------
# Stock KiCad footprints reference ${KICAD6_3DMODEL_DIR}; point them at the variable that the
# installed KiCad actually defines (override with MODEL_VAR=KICAD9_3DMODEL_DIR etc.).
MODEL_VAR = os.environ.get('MODEL_VAR', 'KICAD10_3DMODEL_DIR')
MODEL_EXT = os.environ.get('MODEL_EXT', 'step')   # official libs ship .step (master) and .wrl; use MODEL_EXT=wrl if models are missing
def wrl_box(path, boxes):
    """boxes: list of (cx, cy, z0, w, h, d, (r,g,b)) in mm. VRML units are 0.1 inch."""
    u = 1 / 2.54
    out = ['#VRML V2.0 utf8']
    for cx, cy, z0, w, h, d, col in boxes:
        out.append('Transform { translation %.5f %.5f %.5f children Shape { appearance Appearance { material Material '
                   '{ diffuseColor %.2f %.2f %.2f specularColor 0.4 0.4 0.4 shininess 0.3 } } geometry Box { size %.5f %.5f %.5f } } }'
                   % (cx*u, cy*u, (z0 + d/2)*u, col[0], col[1], col[2], w*u, h*u, d*u))
    open(path, 'w').write('\n'.join(out) + '\n')
os.makedirs(os.path.join(PROJ, 'hamref.3dshapes'), exist_ok=True)
SH = os.path.join(PROJ, 'hamref.3dshapes')
wrl_box(os.path.join(SH, 'OCXO_OSC5A2B02_EST.wrl'), [(0, 0, 0.5, 26.0, 26.0, 13.2, (0.75, 0.75, 0.78))])
wrl_box(os.path.join(SH, 'RP2350-Plus.wrl'), [(0, 0, 0.5, 21.0, 51.0, 1.0, (0.05, 0.35, 0.15)),
                                              (0, 23.5, 1.5, 9.0, 7.4, 3.2, (0.8, 0.8, 0.82)),
                                              (0, -6.0, 1.5, 12.0, 12.0, 1.0, (0.1, 0.1, 0.1))])
def add_model(ref, name):
    m = pcbnew.FP_3DMODEL(); m.m_Filename = '${KIPRJMOD}/hamref.3dshapes/' + name
    m.m_Scale = pcbnew.VECTOR3D(1, 1, 1); m.m_Rotation = pcbnew.VECTOR3D(0, 0, 0); m.m_Offset = pcbnew.VECTOR3D(0, 0, 0)
    fps[ref].Models().push_back(m)
# PEC09 encoder (datasheet REV. 09/19), footprint frame: A pin at (0, 0), shaft towards +x, shaft centre y = +2.5 (model y up), z 6.5
wrl_box(os.path.join(SH, 'ENC_PEC09-2320F.wrl'), [(-1.65, 2.5, 0.0, 13.3, 9.7, 11.35, (0.75, 0.75, 0.78)), (8.5, 2.5, 3.0, 7.0, 7.0, 7.0, (0.8, 0.8, 0.82)),
                                                  (18.5, 2.5, 3.5, 13.0, 6.0, 6.0, (0.7, 0.7, 0.73)), (5.4, 2.5, 0.1, 0.8, 2.0, 0.8, (0.75, 0.75, 0.78))])
fps[ENC].Models().clear(); add_model(ENC, 'ENC_PEC09-2320F.wrl')
add_model(OCXO, 'OCXO_OSC5A2B02_EST.wrl'); add_model(MOD, 'RP2350-Plus.wrl')

# ---- silk ----------------------------------------------------------------
F_SILK = pcbnew.F_SilkS
def txt(s, x, y, size=1.2, layer=F_SILK, thick=None):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(thick or size*0.15)); board.Add(t); return t
# connector footprints draw the board edge on Edge.Cuts: keep that out of the real outline
for fp in fps.values():
    for g in fp.GraphicalItems():
        if g.GetLayer() == pcbnew.Edge_Cuts: g.SetLayer(pcbnew.F_Fab)
# footprint-level warning texts: move from silk to fab layer (the board gets one tidy note instead)
for fp in fps.values():
    for g in fp.GraphicalItems():
        if isinstance(g, pcbnew.PCB_TEXT) or g.GetClass() == 'FP_TEXT':
            try:
                if 'ESTIMATED' in g.GetText(): g.SetLayer(pcbnew.F_Fab)
            except Exception: pass


txt('HamREF proto v0.1 rev B', 18.5, 69.4, 1.2); txt('PROTOTYPE', 38.0, 69.4, 1.4, thick=0.25)
for _s, _dy in (('SINE OCXO ONLY:', 13.5), ('remove R23, fit these', 15.0)): txt(_s, _p1[0] - 6.525, _p1[1] + _dy, 0.8, pcbnew.B_SilkS).SetMirrored(True)
txt('OCXO OSC5A2B02', OCXO_X, OCXO_Y - 2.1, 0.8); txt('PINS 19.05mm SQ', OCXO_X, OCXO_Y - 0.3, 0.8); txt('- CHECK YOUR PART -', OCXO_X, OCXO_Y + 1.5, 0.8)

# logo (HamREF by OH2LAK + satellite), vectorised from the enclosure mockup by make_logo.py
lg = json.load(open(os.path.join(HERE, 'logo', 'hamref_logo.json')))
k = LOGO_W / lg['w']
def lpt(p): return pcbnew.VECTOR2I(mm(OX + LOGO_X + p[0]*k), mm(OY + LOGO_Y + p[1]*k))
byid = {c['id']: c for c in lg['contours']}
for c in lg['contours']:
    if c['hole']: continue
    ps = pcbnew.SHAPE_POLY_SET(); ps.NewOutline()
    for p in c['pts']: v = lpt(p); ps.Append(v.x, v.y, 0)
    for h in lg['contours']:
        if h['hole'] and h['parent'] == c['id']:
            hi = ps.NewHole(0)
            for p in h['pts']: v = lpt(p); ps.Append(v.x, v.y, 0, hi)
    sh = pcbnew.PCB_SHAPE(board); sh.SetShape(pcbnew.SHAPE_T_POLY); sh.SetFilled(True)
    sh.SetLayer(F_SILK); sh.SetWidth(0); sh.SetPolyShape(ps); board.Add(sh)

# reference designators are placed by silk_pass.py after routing (needs final vias/tracks)

out = os.path.join(PROJ, 'hamref_proto_v0_1.kicad_pcb')
pcbnew.SaveBoard(out, board)
# (pcbnew returns model entries by value, so rewrite the paths in the saved file)
txt_ = open(out).read()
txt_ = re.sub(r'\$\{KICAD\d+_3DMODEL_DIR\}([^"]*?)\.wrl', lambda m: '${%s}%s.%s' % (MODEL_VAR, m.group(1), MODEL_EXT), txt_)
open(out, 'w').write(txt_)
print('saved', out, 'LEA rot', LEA_ROT, 'OCXO rot', OCXO_ROT)
