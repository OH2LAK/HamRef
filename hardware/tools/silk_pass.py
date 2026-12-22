"""Place reference designators on F.SilkS after routing so that they avoid pads, vias, silk outlines,
other texts, the logo and the board edge.  Usage: silk_pass.py <in.kicad_pcb> <out.kicad_pcb>"""
import sys, pcbnew
from pcbnew import FromMM as mm, VECTOR2I
OX, OY, BW, BH = 50.0, 40.0, 100.0, 80.0
SIZE, THICK = 0.8, 0.15
b = pcbnew.LoadBoard(sys.argv[1])
F = pcbnew.F_SilkS
def R(bb, m=0.0):
    return (bb.GetLeft()/1e6 - OX - m, bb.GetTop()/1e6 - OY - m, bb.GetRight()/1e6 - OX + m, bb.GetBottom()/1e6 - OY + m)
def hit(a, c): return not (a[2] <= c[0] or c[2] <= a[0] or a[3] <= c[1] or c[3] <= a[1])
def P(x, y): return VECTOR2I(mm(OX + x), mm(OY + y))

_removed = []
for d in [x for x in b.GetDrawings() if x.GetClass() == 'PCB_TEXT' and x.GetText().startswith('REAR:')]:
    b.Remove(d); _removed.append(d)   # old combined rear-panel note (replaced by per-connector labels); keep a reference to avoid SWIG GC
obst = [(-1, -1, BW + 1, 0.9), (-1, BH - 0.9, BW + 1, BH + 1), (-1, -1, 0.9, BH + 1), (BW - 0.9, -1, BW + 1, BH + 1)]
fps = list(b.GetFootprints())
for fp in fps:
    for pad in fp.Pads(): obst.append(R(pad.GetBoundingBox(), 0.3))
    for g in fp.GraphicalItems():
        if g.GetLayer() != F or 'TEXT' in g.GetClass().upper(): continue
        bb = R(g.GetBoundingBox(), 0.05)
        if hasattr(g, 'GetShape') and g.GetShape() == pcbnew.SHAPE_T_RECT:
            l, t, r, bt = bb; w = 0.5
            obst += [(l - w, t - w, r + w, t + w), (l - w, bt - w, r + w, bt + w), (l - w, t, l + w, bt), (r - w, t, r + w, bt)]
        else: obst.append(bb)
    if fp.GetReference().startswith('H'): obst.append(R(fp.GetBoundingBox(False, False), 0.2))
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T: obst.append(R(t.GetBoundingBox(), 0.25))
import numpy as np
_pts = []
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_TRACE_T and t.GetLayer() == pcbnew.F_Cu:
        x0, y0, x1, y1 = t.GetStart().x/1e6 - OX, t.GetStart().y/1e6 - OY, t.GetEnd().x/1e6 - OX, t.GetEnd().y/1e6 - OY
        n = max(2, int(((x1-x0)**2 + (y1-y0)**2) ** 0.5 / 0.25))
        for k in range(n + 1): _pts.append((x0 + (x1-x0)*k/n, y0 + (y1-y0)*k/n, t.GetWidth()/2e6))
TR = np.array(_pts) if _pts else np.zeros((0, 3))
def on_track(bb):
    if not len(TR): return False
    m = (TR[:, 0] + TR[:, 2] > bb[0]) & (TR[:, 0] - TR[:, 2] < bb[2]) & (TR[:, 1] + TR[:, 2] > bb[1]) & (TR[:, 1] - TR[:, 2] < bb[3])
    return bool(m.any())
logo = None
for d in b.GetDrawings():
    if d.GetLayer() != F: continue
    if d.GetClass() == 'PCB_SHAPE':
        r = R(d.GetBoundingBox())
        logo = r if logo is None else (min(logo[0], r[0]), min(logo[1], r[1]), max(logo[2], r[2]), max(logo[3], r[3]))
    else: obst.append(R(d.GetBoundingBox(), 0.3))
if logo: obst.append((logo[0] - 0.6, logo[1] - 0.6, logo[2] + 0.6, logo[3] + 0.6))

LEGEND_X, LEGEND_Y = 62.0, 62.0     # top-right corner as seen from the bottom (text is mirrored)
MANUAL = {'OSC5A2B02': (43.0, 39.4)}
def style(r, size):
    r.SetVisible(True); r.SetLayer(F); r.SetTextSize(VECTOR2I(mm(size), mm(size))); r.SetTextThickness(mm(THICK))
def try_place(fp, cands):
    r = fp.Reference()
    for avoid_tracks, (ang, x, y) in [(True, c) for c in cands[:49]] + [(False, c) for c in cands]:   # first choice: close and off the tracks
        r.SetTextAngleDegrees(ang); r.SetPosition(P(x, y)); bb = R(r.GetBoundingBox(), 0.12)
        if avoid_tracks and on_track(bb): continue
        if bb[0] > 2.6 and bb[1] > 1.0 and bb[2] < BW - 2.6 and bb[3] < BH - 1.0 and not any(hit(bb, o) for o in obst):
            obst.append(bb); return True
    return False
def body(fp):
    l, t, r_, bt = 1e9, 1e9, -1e9, -1e9
    for pad in fp.Pads():
        q = R(pad.GetBoundingBox()); l, t, r_, bt = min(l, q[0]), min(t, q[1]), max(r_, q[2]), max(bt, q[3])
    q = R(fp.GetBoundingBox(False, False)); return (min(l, q[0]), min(t, q[1]), max(r_, q[2]), max(bt, q[3]))
def area(fp): q = body(fp); return (q[2]-q[0])*(q[3]-q[1])


# ---- function labels for connectors, jumpers and test points ------------------------------
LBL = 0.8
def new_text(s, ang):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(F)
    t.SetTextSize(VECTOR2I(mm(LBL), mm(LBL))); t.SetTextThickness(mm(THICK)); t.SetTextAngleDegrees(ang); return t
PLACED = []
def put_text(s, cands, ang=0):
    t = new_text(s, ang)
    for avoid_tracks in (True, False):          # prefer a spot that is not on top of a track
        for x, y in cands:
            t.SetPosition(P(x, y)); bb = R(t.GetBoundingBox(), 0.12)
            if bb[0] > 2.6 and bb[1] > 1.0 and bb[2] < BW - 2.6 and bb[3] < BH - 1.0 and not any(hit(bb, o) for o in obst) \
                    and not (avoid_tracks and on_track(bb)):
                b.Add(t); obst.append(bb); PLACED.append((t, bb)); return True
    if cands:
        t.SetPosition(P(*cands[0])); bb = R(t.GetBoundingBox(), 0.12)
        print('  blocked:', s, [round(v, 1) for v in bb], '<-', [[round(v, 1) for v in o] for o in obst if hit(bb, o)][:3])
    return False
def tsize(s, ang):
    t = new_text(s, ang); t.SetPosition(P(50, 50)); q = R(t.GetBoundingBox()); return q[2]-q[0], q[3]-q[1]
def fp_body(fp):
    l, t, r_, bt = 1e9, 1e9, -1e9, -1e9
    for pad in fp.Pads():
        q = R(pad.GetBoundingBox()); l, t, r_, bt = min(l, q[0]), min(t, q[1]), max(r_, q[2]), max(bt, q[3])
    return l, t, r_, bt
def near(fp, s, sides, gaps=(0.3, 0.7, 1.2, 1.9, 2.8), shifts=(0, -1, 1, -2, 2, -3, 3, -4, 4, -6, 6), ang=0):
    w, h = tsize(s, ang); l, t, rr, bt = fp_body(fp); cx, cy = (l+rr)/2, (t+bt)/2; c = []
    for g in gaps:
        for side in sides:
            for sh in shifts:
                if side == 'above': c.append((cx + sh, t - g - h/2))
                if side == 'below': c.append((cx + sh, bt + g + h/2))
                if side == 'right': c.append((rr + g + w/2, cy + sh))
                if side == 'left': c.append((l - g - w/2, cy + sh))
    return put_text(s, c, ang)
def pin_labels(fp, names):
    ok = True; n0 = len(PLACED)
    pads = sorted([p for p in fp.Pads()], key=lambda p: int(p.GetNumber()))
    for pad, nm in zip(pads, names):
        if not nm: continue
        q = R(pad.GetBoundingBox()); w, h = tsize(nm, 0); cy = (q[1]+q[3])/2
        c = [(q[2] + g + w/2, cy) for g in (0.9, 1.2, 1.6)] + [(q[0] - g - w/2, cy) for g in (0.9, 1.2, 1.6)]
        ok &= put_text(nm, c)
    if not ok:                                 # all or nothing: drop the names that did get placed
        for t_, bb_ in PLACED[n0:]: b.Remove(t_); obst.remove(bb_); _removed.append(t_)
        del PLACED[n0:]
    return ok
byref = {f.GetReference(): f for f in fps}
def jp_ends(fp, first, last, sh=tuple(x*0.5 for x in range(-6, 7))):
    """3-pin jumper: name of the pin-1 end above the part and of the pin-3 end below it (all or nothing)."""
    n0 = len(PLACED)
    ok = near(fp, first, ('above',), gaps=(0.3, 0.6, 1.0, 1.5), shifts=sh) and near(fp, last, ('below',), gaps=(0.3, 0.6, 1.0, 1.5), shifts=sh)
    if not ok:
        for t_, bb_ in PLACED[n0:]: b.Remove(t_); obst.remove(bb_); _removed.append(t_)
        del PLACED[n0:]
    return ok
miss = []
def lab(ok, what):
    if not ok: miss.append(what)
# rear-panel connector names (above each connector, on the board edge side)
for ref, s_ in (('J2', 'GNSS ANT'), ('J3', 'REF 10M'), ('J4', '1PPS'), ('J5', 'AUX')):
    lab(near(byref[ref], s_, ('above', 'below', 'right', 'left')), ref)    # above = in the free rear strip
# front-panel LED edge pads: names above each pad
for pad, nm in zip(sorted(byref['J6'].Pads(), key=lambda p: int(p.GetNumber())), ('3V3', 'SCL', 'SDA', 'DIN', '5V', 'GND')):
    q = R(pad.GetBoundingBox()); x = (q[0] + q[2]) / 2
    lab(put_text(nm, [(x + dx, q[1] - dy) for dy in (0.8, 1.4, 2.0, 2.6) for dx in (0, -0.8, 0.8, -1.6, 1.6)]), 'J6 ' + nm)
lab(put_text('FRONT PANEL', [(69.85 + dx, y) for y in (74.2, 73.4, 72.6, 71.8) for dx in (0, -2, 2, -4, 4)]), 'J6 title')
lab(near(byref['SW1'], 'ENCODER', ('above', 'left', 'right')), 'SW1 title')
# test point net names, vertical above each pad
TPN = {'TP1': '5V', 'TP2': '5V_OX', 'TP3': '3V3_GN', 'TP4': '3V3', 'TP5': '5V_DAC', 'TP6': 'GND', 'TP7': 'GTXD',
       'TP8': 'GRXD', 'TP9': 'PPS_G', 'TP10': 'EFC', 'TP11': 'OCXO', 'TP12': 'AUX', 'TP13': 'PPS', 'TP14': 'FLT', 'TP15': 'ANT_DET'}
for i, (ref, nm) in enumerate(TPN.items()):
    TP_Y = 76.6
    if byref[ref].GetPosition().y / 1e6 - OY < 74.0:     # test points placed on their net, away from the row
        lab(near(byref[ref], nm, ('right', 'left', 'above', 'below')), ref); continue
    l_, t_, r_, bt_ = fp_body(byref[ref]); x = (l_ + r_) / 2
    rows = [74.0, 72.1] if i % 2 == 0 else [72.1, 74.0]     # two staggered rows above the test points
    lab(put_text(nm, [(x, rows[0]), (x, rows[1]), (x, 70.3)]), ref)
HDR = {'J1': ('EXT 5V', ['+5V', 'GND']),
       'J7': ('GNSS RST', []), 'J8': ('MCU RST', ['RUN', 'GND']),
       'J9': ('SPARE', ['GP17', 'GP18', 'GP19', 'GP20', '3V3', 'GND', '5V'])}
for ref, (title, pins) in HDR.items():
    if not pin_labels(byref[ref], pins) and pins:      # no room for per-pin names: one compact legend line instead
        leg = ' '.join('%d:%s' % (i + 1, n) for i, n in enumerate(pins))
        lab(near(byref[ref], leg, ('left', 'right'), ang=90) or near(byref[ref], leg, ('below', 'above')), ref + ' pins')
    lab(near(byref[ref], title, ('above', 'right', 'below', 'left')) or near(byref[ref], title, ('left', 'right'), ang=90), ref + ' title')
# jumpers that sit in tight spots: one descriptive line each
lab(near(byref['JP1'], 'SEL 1-2 USB 2-3 EXT', ('below',), shifts=tuple(x*0.5 for x in range(-24, 25)), ang=0) or near(byref['JP1'], '1-2 USB 2-3 EXT', ('right', 'left'), ang=90)
    or near(byref['JP1'], 'JP1 1-2 USB 2-3 EXT', ('below', 'above'), gaps=(0.3, 0.7, 1.2, 1.9, 2.3, 2.8, 3.2, 3.4, 3.6), shifts=tuple(x*0.5 for x in range(-6, 7)))
    or pin_labels(byref['JP1'], ['USB', '', 'EXT']), 'JP1')
lab(near(byref['JP3'], '1-2 GNSS 2-3 MCU', ('below', 'above', 'left', 'right')) or near(byref['JP3'], '1PPS SRC', ('above', 'below', 'right', 'left'), ang=90)
    or near(byref['JP3'], 'GNSS 1-2 2-3 MCU', ('below', 'above', 'left', 'right'), gaps=(0.3, 0.7, 1.2, 1.9, 2.3, 2.8, 3.2, 3.4, 3.6), shifts=tuple(x*0.5 for x in range(-6, 7)))
    or near(byref['JP3'], 'GNSS 1-2 2-3 MCU', ('left', 'right'), gaps=(0.3, 0.7, 1.2, 1.9, 2.3, 2.8, 3.2, 3.4, 3.6), shifts=tuple(x*0.5 for x in range(-6, 7)), ang=90)
    or pin_labels(byref['JP3'], ['GNSS', '', 'MCU']) or jp_ends(byref['JP3'], '1PPS GNSS', 'MCU'), 'JP3')
# jumper legend on the bottom silk (the SMD jumpers leave little room for labels on the top)
LEGEND = ['JUMPERS', 'JP1 power: 1-2 USB, 2-3 EXT 5V',
          'JP3 1PPS OUT: 1-2 GNSS, 2-3 MCU', 'J7 short: GNSS reset', 'J8 short: MCU reset',
          'J6 FRONT PANEL (left to right, top view):', '3V3 SCL SDA DIN 5V GND',
          'J9 SPARE, pin 1 rear: GP17 GP18 GP19 GP20 3V3 GND 5V']
leg = pcbnew.PCB_TEXT(b); leg.SetText('\n'.join(LEGEND)); leg.SetLayer(pcbnew.B_SilkS)
leg.SetTextSize(VECTOR2I(mm(1.0), mm(1.0))); leg.SetTextThickness(mm(THICK))
leg.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT); leg.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_TOP); leg.SetMirrored(True)
leg.SetPosition(P(LEGEND_X, LEGEND_Y)); b.Add(leg)
print('labels not placed:', miss)

failed = []
for fp in sorted(fps, key=lambda f: -area(f)):
    if fp.IsFlipped(): continue          # bottom-side sine-option parts: no designators on the top silk
    r = fp.Reference(); style(r, SIZE)
    val = fp.GetValue()
    if val in MANUAL:
        x, y = MANUAL[val]; r.SetTextSize(VECTOR2I(mm(1.0), mm(1.0))); r.SetTextAngleDegrees(0); r.SetPosition(P(x, y)); obst.append(R(r.GetBoundingBox(), 0.12)); continue
    l, t, rr, bt = body(fp); cx, cy = (l+rr)/2, (t+bt)/2
    cands = []
    if area(fp) > 150: cands.append((0, cx, cy))
    for gap in ((0.35, 0.8, 1.4, 2.2) if fp.GetReference().startswith('JP') else (0.35, 0.8, 1.4, 2.2, 3.2, 4.5)):   # a jumper name far away misleads
        for ang in (0, 90):
            r.SetTextAngleDegrees(ang); r.SetPosition(P(cx, cy)); bb = R(r.GetBoundingBox()); w, h = bb[2]-bb[0], bb[3]-bb[1]
            for dx, dy in ((0, -1), (0, 1), (1, 0), (-1, 0), (1, -1), (-1, -1), (1, 1), (-1, 1)):
                cands.append((ang, cx + dx*((rr-l)/2 + w/2 + gap) if dx else cx, cy + dy*((bt-t)/2 + h/2 + gap) if dy else cy))
    if fp.GetReference().startswith('JP'):   # SMD jumpers: also just above/below the pads, slid sideways
        pl, pt, pr, pb = fp_body(fp); r.SetTextAngleDegrees(0); r.SetPosition(P(cx, cy)); bb = R(r.GetBoundingBox()); h = bb[3]-bb[1]
        for g in (0.9, 1.1, 1.3):
            for s in (0, 1.5, -1.5, 3.0, -3.0, 3.5, -3.5):
                cands += [(0, (pl+pr)/2 + s, pb + g + h/2), (0, (pl+pr)/2 + s, pt - g - h/2)]
    if not try_place(fp, cands):
        # dense cluster: keep the designator on the assembly layer instead of cluttering the silkscreen
        failed.append(fp.GetReference())
        r.SetLayer(pcbnew.F_Fab); r.SetTextSize(VECTOR2I(mm(0.6), mm(0.6))); r.SetTextThickness(mm(0.09))
        r.SetTextAngleDegrees(0); r.SetPosition(P(cx, cy))
print('silk pass: designators moved to F.Fab (no free silk space):', failed)
pcbnew.SaveBoard(sys.argv[2], b)
