#!/usr/bin/python3
"""
HamREF front and rear cover panels for the Fischer AKG 105.26 case, as 2.0 mm FR4 boards (draft, rev A).
Same scheme as the HamREF-splitter panels: matte black solder mask, white silkscreen, plated GND screw holes.
Panels are drawn as seen from OUTSIDE the case: x to the right, y down, F side = outside (silkscreen), B side = inside.
The main PCB (100 mm wide) is centred in the 105 mm panel. Main-PCB coordinates: y = 0 at the rear edge, y = 80 at the front.
  front panel: panel_x = X0 + board_x   (seen from the front)
  rear panel:  panel_x = X0 + 100 - board_x   (seen from behind, mirrored)
Usage: panels.py <output dir>   (KiCad 7 Python API)
"""
import sys, os, re, math, json
import pcbnew
from pcbnew import FromMM as mm

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else HERE
LOGO_JSON = os.path.join(HERE, '..', 'tools', 'logo', 'hamref_logo.json')

PW, PH = 105.0, 26.0           # panel outline (mm)
CORNER_R = 4.0                 # Fischer AKG 105 26 cover panel corner radius (from the STEP model, as for the splitter)
SCREW_HOLES = [(4.0, 3.7, 3.2), (101.0, 3.7, 3.2), (4.0, 22.3, 3.2), (101.0, 22.3, 3.2)]   # M3 clearance, 97 x 18.6 mm pattern
SCREW_PAD = 6.0                # GND ring around each plated screw hole: the screw head bonds the panel to the case
BOARD_W = 100.0
X0 = (PW - BOARD_W) / 2        # 2.5 mm
PCB_TOP_Z = 8.6                # main PCB top surface above the outer case bottom (card bottom 7.0 mm + 1.6 mm PCB, Fischer drawing)
ENC_BX, ENC_SHAFT_Z, ENC_LUG = 88.0, 6.5, 6.0   # encoder: main-board x, shaft centre above the main PCB, lug below the shaft centre
CL = 0.3                       # copper to cut-out / edge clearance

def zy(z): return PH - z       # height above the outer case bottom -> panel y
def V(x, y): return pcbnew.VECTOR2I(mm(x), mm(y))

STACKUP = """    (stackup
      (layer "F.SilkS" (type "Top Silk Screen") (color "White"))
      (layer "F.Paste" (type "Top Solder Paste"))
      (layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))
      (layer "F.Cu" (type "copper") (thickness 0.035))
      (layer "dielectric 1" (type "core") (thickness 1.91) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
      (layer "B.Cu" (type "copper") (thickness 0.035))
      (layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01))
      (layer "B.Paste" (type "Bottom Solder Paste"))
      (layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
      (copper_finish "None")
      (dielectric_constraints no)
    )
"""
def add_stackup(path):
    """2.0 mm board, black mask, white silk: the KiCad 3D viewer shows the panel as ordered"""
    t = open(path).read()
    if '(stackup' in t: return
    t = re.sub(r'\(thickness [\d.]+\)', '(thickness 2)', t, count=1)
    open(path, 'w').write(t.replace('  (setup\n', '  (setup\n' + STACKUP, 1))

def wrl_box(path, boxes):
    """simple 3D model; boxes: (cx, cy, z0, w, h, d, (r, g, b)) in mm. VRML units are 0.1 inch."""
    u = 1 / 2.54; out = ['#VRML V2.0 utf8']
    for cx, cy, z0, w, h, d, col in boxes:
        out.append('Transform { translation %.5f %.5f %.5f children Shape { appearance Appearance { material Material '
                   '{ diffuseColor %.2f %.2f %.2f specularColor 0.4 0.4 0.4 shininess 0.3 } } geometry Box { size %.5f %.5f %.5f } } }'
                   % (cx*u, cy*u, (z0 + d/2)*u, col[0], col[1], col[2], w*u, h*u, d*u))
    os.makedirs(os.path.dirname(path), exist_ok=True); open(path, 'w').write('\n'.join(out) + '\n')
def add_models(path):
    """3D models for the front panel parts (z > 0 = away from the panel on the inside): KiCad library models for the 0603 and
    SOD-323 parts, plain boxes for the OLED glass with its FPC and for the reverse-mount LEDs (body in the panel aperture)"""
    sh = os.path.join(OUT, 'panels.3dshapes'); lib = '${%s}/' % os.environ.get('MODEL_VAR', 'KICAD10_3DMODEL_DIR')
    gold, white, glass = (0.8, 0.7, 0.3), (0.92, 0.92, 0.88), (0.03, 0.03, 0.05)
    wrl_box(os.path.join(sh, 'SK6812MINI-E.wrl'), [(0, 0, -1.3, 3.2, 2.8, 1.8, white)] + [(sx*2.1, sy*0.75, 0.02, 1.4, 0.6, 0.15, gold) for sx in (-1, 1) for sy in (-1, 1)])
    wrl_box(os.path.join(sh, 'OLED_0.91in_glass_FPC.wrl'), [(24.5, 0, 0.05, 30.0, 11.5, 1.2, glass), (4.25, 0, 0.05, 10.5, 9.1, 0.12, (0.75, 0.45, 0.1))])
    b = pcbnew.LoadBoard(path)
    for f in b.GetFootprints():
        r, v = f.GetReference(), f.GetValue()
        m = ('${KIPRJMOD}/panels.3dshapes/SK6812MINI-E.wrl' if r.startswith('LED') else '${KIPRJMOD}/panels.3dshapes/OLED_0.91in_glass_FPC.wrl' if r == 'DS1' else
             lib + 'Diode_SMD.3dshapes/D_SOD-323.step' if 'SOD-323' in v else lib + 'Resistor_SMD.3dshapes/R_0603_1608Metric.step' if r[0] == 'R' and '0603' in v else
             lib + 'Capacitor_SMD.3dshapes/C_0603_1608Metric.step' if r[0] == 'C' and '0603' in v else None)
        if m is None or f.Models().size(): continue
        x = pcbnew.FP_3DMODEL(); x.m_Filename = m; x.m_Scale = pcbnew.VECTOR3D(1, 1, 1); x.m_Rotation = pcbnew.VECTOR3D(0, 0, 0); x.m_Offset = pcbnew.VECTOR3D(0, 0, 0)
        f.Models().push_back(x)
    pcbnew.SaveBoard(path, b)

class Panel:
    def __init__(self, name):
        self.name = name; self.b = pcbnew.BOARD(); self.nets = {}
        self.b.SetCopperLayerCount(2); self.b.GetDesignSettings().SetBoardThickness(mm(2.0))
        self.net('')
    def net(self, n):
        if n not in self.nets:
            it = pcbnew.NETINFO_ITEM(self.b, n); self.b.Add(it); self.nets[n] = it
        return self.nets[n]
    def seg(self, p1, p2, layer, w=0.1):
        s = pcbnew.PCB_SHAPE(self.b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(layer); s.SetWidth(mm(w))
        s.SetStart(V(*p1)); s.SetEnd(V(*p2)); self.b.Add(s); return s
    def arc(self, c, start, deg, layer=pcbnew.Edge_Cuts, w=0.1):
        s = pcbnew.PCB_SHAPE(self.b); s.SetShape(pcbnew.SHAPE_T_ARC); s.SetLayer(layer); s.SetWidth(mm(w))
        s.SetCenter(V(*c)); s.SetStart(V(*start)); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(deg, pcbnew.DEGREES_T)); self.b.Add(s)
    def rrect(self, cx, cy, w, h, r, layer=pcbnew.Edge_Cuts, lw=0.1):
        """rounded rectangle (centre, size, corner radius) as segments + arcs"""
        x0, y0, x1, y1 = cx - w/2, cy - h/2, cx + w/2, cy + h/2
        if r <= 0:
            for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))): self.seg(a, b, layer, lw)
            return
        for a, b in (((x0 + r, y0), (x1 - r, y0)), ((x1, y0 + r), (x1, y1 - r)), ((x1 - r, y1), (x0 + r, y1)), ((x0, y1 - r), (x0, y0 + r))): self.seg(a, b, layer, lw)
        for c, st in (((x1 - r, y0 + r), (x1 - r, y0)), ((x1 - r, y1 - r), (x1, y1 - r)), ((x0 + r, y1 - r), (x0 + r, y1)), ((x0 + r, y0 + r), (x0, y0 + r))):
            self.arc(c, st, 90, layer, lw)
    def outline(self): self.rrect(PW/2, PH/2, PW, PH, CORNER_R)
    def fp(self, ref, x, y):
        f = pcbnew.FOOTPRINT(self.b); f.SetReference(ref); f.Reference().SetVisible(False); f.Value().SetVisible(False)
        f.SetPosition(V(x, y)); self.b.Add(f); return f
    def npth(self, ref, x, y, d):
        f = self.fp(ref, x, y); p = pcbnew.PAD(f)
        p.SetShape(pcbnew.PAD_SHAPE_CIRCLE); p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
        p.SetSize(V(d, d)); p.SetDrillSize(V(d, d)); p.SetLayerSet(pcbnew.LSET.AllCuMask()); f.Add(p); p.SetPosition(V(x, y))
    def pth_gnd(self, ref, x, y, d, pad):
        f = self.fp(ref, x, y); p = pcbnew.PAD(f)
        p.SetShape(pcbnew.PAD_SHAPE_CIRCLE); p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        p.SetSize(V(pad, pad)); p.SetDrillSize(V(d, d)); p.SetLayerSet(pcbnew.LSET.AllCuMask()); p.SetNumber('1')
        p.SetNet(self.net('GND')); p.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL); f.Add(p); p.SetPosition(V(x, y))
    def smd(self, ref, x, y, pads, value='', layer=pcbnew.B_Cu, attr_smd=True):
        """pads = [(number, dx, dy, w, h, net)] (offsets in panel coordinates, seen from outside)"""
        f = self.fp(ref, x, y); f.SetValue(value)
        if layer == pcbnew.B_Cu: f.SetLayer(pcbnew.B_Cu)          # bottom-side part (for the CPL); pads are drawn explicitly
        f.SetAttributes(pcbnew.FP_SMD if attr_smd else pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
        mask = pcbnew.B_Mask if layer == pcbnew.B_Cu else pcbnew.F_Mask
        paste = pcbnew.B_Paste if layer == pcbnew.B_Cu else pcbnew.F_Paste
        for n, dx, dy, w, h, nt in pads:
            p = pcbnew.PAD(f); p.SetShape(pcbnew.PAD_SHAPE_RECT); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            p.SetSize(V(w, h)); p.SetNumber(str(n))
            ls = pcbnew.LSET(); ls.AddLayer(layer); ls.AddLayer(mask)
            if attr_smd: ls.AddLayer(paste)
            p.SetLayerSet(ls); p.SetNet(self.net(nt)); f.Add(p); p.SetPosition(V(x + dx, y + dy)); p.SetPos0(V(dx, dy))
        return f
    def track(self, pts, net, w=0.4, layer=pcbnew.B_Cu):
        for a, b in zip(pts[:-1], pts[1:]):
            t = pcbnew.PCB_TRACK(self.b); t.SetStart(V(*a)); t.SetEnd(V(*b)); t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(self.net(net)); self.b.Add(t)
    def via(self, x, y):
        v = pcbnew.PCB_VIA(self.b); v.SetPosition(V(x, y)); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetNet(self.net('GND')); self.b.Add(v)
    def text(self, t, x, y, size, layer=pcbnew.F_SilkS, just='C', thick=None):
        tx = pcbnew.PCB_TEXT(self.b); tx.SetText(t); tx.SetLayer(layer); tx.SetPosition(V(x, y))
        tx.SetTextSize(V(size, size)); tx.SetTextThickness(mm(thick or (0.15 if size < 1.6 else 0.22)))
        tx.SetHorizJustify({'C': pcbnew.GR_TEXT_H_ALIGN_CENTER, 'L': pcbnew.GR_TEXT_H_ALIGN_LEFT, 'R': pcbnew.GR_TEXT_H_ALIGN_RIGHT}[just])
        if layer in (pcbnew.B_SilkS, pcbnew.B_Fab): tx.SetMirrored(True)
        self.b.Add(tx); return tx
    def logo(self, x, y, w):
        lg = json.load(open(LOGO_JSON)); k = w / lg['w']
        for c in lg['contours']:
            if c['hole']: continue
            ps = pcbnew.SHAPE_POLY_SET(); ps.NewOutline()
            for p in c['pts']: ps.Append(mm(x + p[0]*k), mm(y + p[1]*k), 0)
            for h in lg['contours']:
                if h['hole'] and h['parent'] == c['id']:
                    hi = ps.NewHole(0)
                    for p in h['pts']: ps.Append(mm(x + p[0]*k), mm(y + p[1]*k), 0, hi)
            sh = pcbnew.PCB_SHAPE(self.b); sh.SetShape(pcbnew.SHAPE_T_POLY); sh.SetFilled(True)
            sh.SetLayer(pcbnew.F_SilkS); sh.SetWidth(0); sh.SetPolyShape(ps); self.b.Add(sh)
        return w * lg['h'] / lg['w']
    def common(self, skip=()):
        self.outline()
        for i, (x, y, d) in enumerate(SCREW_HOLES, 1): self.pth_gnd('S%d' % i, x, y, d, SCREW_PAD)
        n = int((PW - 6) // 7)                    # GND stitching vias along the long edges (join the F and B pours)
        for i in range(n + 1):
            x = 3.0 + i * (PW - 6) / n
            for y in (1.6, PH - 1.6):
                if all(math.hypot(x - sx, y - sy) > 5.0 for sx, sy, _ in SCREW_HOLES) and all(math.hypot(x - sx, y - sy) > 2.0 for sx, sy in skip): self.via(x, y)
    def pours(self, layers=(pcbnew.F_Cu, pcbnew.B_Cu)):
        for lay in layers:
            z = pcbnew.ZONE(self.b); z.SetLayer(lay); z.SetNet(self.net('GND')); o = z.Outline(); o.NewOutline()
            for x, y in ((0, 0), (PW, 0), (PW, PH), (0, PH)): o.Append(mm(x), mm(y))
            z.SetMinThickness(mm(0.2)); z.SetLocalClearance(mm(CL)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.3)); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            self.b.Add(z)
    def save(self):
        out = os.path.join(OUT, 'panel_%s.kicad_pcb' % self.name)
        ds = self.b.GetDesignSettings(); ds.m_CopperEdgeClearance = mm(CL); ds.m_MinClearance = mm(0.2)
        self.b.BuildConnectivity(); pcbnew.SaveBoard(out, self.b)
        b2 = pcbnew.LoadBoard(out); zs = b2.Zones(); pcbnew.ZONE_FILLER(b2).Fill(zs); pcbnew.SaveBoard(out, b2)
        add_models(out); add_stackup(out)
        pro = os.path.join(OUT, 'panel_%s.kicad_pro' % self.name)
        json.dump({'meta': {'filename': os.path.basename(pro), 'version': 1}, 'board': {'design_settings': {'rules': {
            'min_copper_edge_clearance': CL, 'min_clearance': 0.2, 'min_hole_clearance': 0.25, 'min_hole_to_hole': 0.5}}}},
            open(pro, 'w'), indent=2)
        print('saved', out)
        return out

# ---------------------------------------------------------------- front panel
# 0.91in 128x32 OLED glass (SSD1315, 14-pin solder FPC NFP1315-185AY, 0.62 mm pitch) glued straight behind the window,
# no module board. Pin order measured on the module: 1 C2P, 2 C2N, 3 C1P, 4 C1N, 5 VBAT, 6 NC, 7 VSS, 8 VDD, 9 RES#,
# 10 SCL, 11 SDA, 12 IREF, 13 VCOMH, 14 VCC. Glass 30.0 x 11.5 x 1.2 mm, cap glass 26.6 mm starting 3.4 mm from the
# FPC end, viewing area 24.38 x 7.58 mm (assumed centred on the cap), FPC 9 mm wide, 10.5 mm from the glass edge to its end.
OLED_PINS = {1: 'C2P', 2: 'C2N', 3: 'C1P', 4: 'C1N', 5: '3V3', 6: '', 7: 'GND', 8: '3V3', 9: 'RES', 10: 'SCL', 11: 'SDA',
             12: 'IREF', 13: 'VCOMH', 14: 'VCC'}
FR_JAR = os.environ.get('FR_JAR', os.path.expanduser('~/freerouting-1.9.0.jar'))
TOOLS = os.path.join(HERE, '..', 'tools')

def keepout(p, x0, y0, x1, y1, pour=False):
    """no tracks / vias on both copper layers (rectangle), e.g. around cut-outs so the router stays clear"""
    z = pcbnew.ZONE(p.b); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowCopperPour(not pour); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): o.Append(mm(x), mm(y))
    p.b.Add(z)

def route(p, name):
    """route the B side with Freerouting (F.Cu = GND plane), then add the B-side GND pour"""
    import subprocess, re, shutil, tempfile
    T = tempfile.mkdtemp(); src = os.path.join(T, name + '.kicad_pcb'); pcbnew.SaveBoard(src, p.b)
    b = pcbnew.LoadBoard(src); dsn = os.path.join(T, 'p.dsn'); pcbnew.ExportSpecctraDSN(b, dsn)
    s = open(dsn).read().replace('(layer F.Cu\n      (type signal)', '(layer F.Cu\n      (type power)', 1)
    open(dsn, 'w').write(s)
    subprocess.run(['xvfb-run', '-a', 'java', '-jar', FR_JAR, '-de', dsn, '-do', os.path.join(T, 'p.ses'), '-mp', '30'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = os.path.join(T, 'r.kicad_pcb')
    r = subprocess.run([sys.executable, os.path.join(TOOLS, 'import_ses.py'), src, os.path.join(T, 'p.ses'), out], capture_output=True, text=True)
    print(name, 'routing:', r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:])
    p.b = pcbnew.LoadBoard(out); p.nets = {n: p.b.FindNet(n) for n in ('GND', '')}
    seen = set()                               # the SES repeats the vias that were already on the board
    for v in [t_ for t_ in p.b.GetTracks() if t_.Type() == pcbnew.PCB_VIA_T]:
        k = (round(v.GetPosition().x / 2e4), round(v.GetPosition().y / 2e4))   # 0.02 mm grid
        if k in seen: p.b.RemoveNative(v)
        else: seen.add(k)
    shutil.rmtree(T)

def card_line(p):
    """inside silk: top surface of the main PCB (z = 8.6 mm), broken at the J6 pads; the name sits below it, behind the card edge"""
    y = zy(PCB_TOP_Z); fx0, fx1 = 62.2, 82.5        # clear of the six solder pads (x 62.9 ... 81.8)
    ex = X0 + ENC_BX                                # and of the encoder lug slot
    for x0, x1 in ((6.0, fx0), (fx1, ex - 1.9), (ex + 1.9, PW - 6.0)): p.seg((x0, y), (x1, y), pcbnew.B_SilkS, 0.15)
    p.text('MAIN PCB TOP', 46.3, y + 0.95, 0.8, pcbnew.B_SilkS)

def polarity_marks(p):
    """inside silk: LED orientation and diode cathode. SK6812MINI-E: the lead with the cut (45 deg) corner is GND
    (datasheet pin 3; same corner is marked in the foostan/kbd and marbastlib footprints); D1: bar at the cathode (pad 1)"""
    x = X0 + 71.5 - 2.65                            # GND pad column (seen from outside: upper left pad)
    for ref, y in (('LED1', 6.0), ('LED2', 10.5)):
        t = pcbnew.PCB_SHAPE(p.b); t.SetShape(pcbnew.SHAPE_T_POLY); t.SetLayer(pcbnew.B_SilkS); t.SetFilled(True); t.SetWidth(0)
        t.SetPolyPoints([V(x - 1.4, y - 1.6), V(x - 0.35, y - 1.6), V(x - 1.4, y - 0.55)]); p.b.Add(t)
        p.text('GND', x - 3.1, y - 1.1, 0.8, pcbnew.B_SilkS); p.text(ref, x - 3.4, y + 0.6, 0.8, pcbnew.B_SilkS)
    p.seg((10.5, 6.6), (10.5, 7.8), pcbnew.B_SilkS, 0.25); p.text('D1', 9.1, 7.2, 0.8, pcbnew.B_SilkS)

def front():
    p = Panel('front'); p.common()
    fx = lambda bx: X0 + bx                    # main-board x -> panel x (front, seen from the front)
    lg = json.load(open(LOGO_JSON)); lh = 28.0 * lg['h'] / lg['w']
    p.logo(5.5, (PH - lh) / 2 - 0.8, 28.0)     # HamREF by OH2LAK, left
    # ---- OLED glass, display side against the panel, FPC to the left lying flat on the inside of the panel
    WX, WY = 48.0, 9.4                         # window centre = viewing-area centre; glass bottom edge about 2.2 mm above the main PCB
    GX0 = WX - (3.4 + 26.6 / 2)                # glass edge at the FPC end (left)
    p.rrect(WX, WY, 25.4, 8.6, 0.8)            # window: viewing area 24.38 x 7.58 + 0.5 mm each side (inside the 25.9 mm polariser)
    keepout(p, WX - 13.2, WY - 4.8, WX + 13.2, WY + 4.8)
    p.rrect(GX0 + 15.0, WY, 30.0, 11.5, 0.0, pcbnew.B_SilkS, 0.12)               # glass outline (glue guide)
    FX1 = GX0 - 10.5                           # FPC end
    p.rrect((FX1 + GX0) / 2, WY, 10.5, 9.0, 0.0, pcbnew.B_SilkS, 0.12)          # FPC outline
    p.text('OLED: display side to panel, pin 1 down', GX0 + 15.0, WY + 6.9, 0.8, pcbnew.B_SilkS)
    # FPC pads: 14 x 0.35 mm at 0.62 mm pitch, 4 mm long (1 mm past the FPC end for the iron); pin 1 at the bottom
    pads = [(i, 0, (7.5 - i) * 0.62, 4.0, 0.35, OLED_PINS[i]) for i in range(1, 15)]
    p.smd('DS1', FX1 + 1.0, WY, pads, 'OLED 0.91in FPC', attr_smd=False)
    p.text('1', FX1 - 1.6, WY + 6.5 * 0.62, 0.8, pcbnew.B_SilkS); p.text('14', FX1 - 1.6, WY - 6.5 * 0.62, 0.8, pcbnew.B_SilkS)
    # SSD1315 external parts (internal charge pump, I2C), 0603 on the inside; values from the glass maker's reference circuit
    R2 = lambda a, b: [(1, 0.825, 0, 0.8, 0.95, a), (2, -0.825, 0, 0.8, 0.95, b)]
    CA, CB = FX1 - 4.4, FX1 - 8.4              # two part columns left of the FPC pads
    OLED_PARTS = [('C8', CA, 3.2, R2('VCC', 'GND'), '2.2uF 16V X5R 0603', 'C23630'),
                  ('C9', CB, 3.2, R2('VCC', 'GND'), '100nF 50V X7R 0603', 'C14663'),
                  ('C7', CA, 5.2, R2('VCOMH', 'GND'), '4.7uF 16V X5R 0603', 'C19666'),
                  ('R1', CA, 7.2, R2('IREF', 'GND'), '560k 1% 0603 (IREF)', 'C23203'),
                  ('D1', CB, 7.2, [(1, -1.15, 0, 0.7, 0.6, '3V3'), (2, 1.15, 0, 0.7, 0.6, 'RES')], '1N4148WS SOD-323 (K = pad 1)', 'C2128'),
                  ('R2', CA, 9.2, R2('RES', '3V3'), '4.7k 1% 0603', 'C23162'),
                  ('C10', CB, 9.2, R2('RES', 'GND'), '1uF 50V X5R 0603', 'C15849'),
                  ('C5', CA, 11.2, R2('3V3', 'GND'), '4.7uF 16V X5R 0603 (VBAT)', 'C19666'),
                  ('C6', CB, 11.2, R2('3V3', 'GND'), '1uF 50V X5R 0603 (VDD)', 'C15849'),
                  ('C4', CA, 13.2, R2('C1P', 'C1N'), '1uF 50V X5R 0603', 'C15849'),
                  ('C3', CA, 15.2, R2('C2P', 'C2N'), '1uF 50V X5R 0603', 'C15849')]
    for ref, x, y, pd, val, _ in OLED_PARTS: p.smd(ref, x, y, pd, val)
    # ---- two SK6812MINI-E reverse-mount RGB LEDs (body in a 3.5 x 3.2 mm cut-out, light out of the front).
    # Land pattern from the Adafruit NeoKey board: pads 1.2 x 0.9 mm at x +-2.65, y +-0.75 (seen from the light side).
    # Data chain: edge pad DIN -> LED2 (NTP, index 0) -> LED1 (GPSDO, index 1)
    LX = fx(71.5); L1Y, L2Y = 6.0, 10.5
    for ref, y, din, dout in (('LED1', L1Y, 'LED12', ''), ('LED2', L2Y, 'DIN', 'LED12')):
        p.rrect(LX, y, 3.5, 3.2, 0.0); keepout(p, LX - 2.0, y - 1.85, LX + 2.0, y + 1.85)
        p.smd(ref, LX, y, [(1, 2.65, 0.75, 1.2, 0.9, '5V'), (2, 2.65, -0.75, 1.2, 0.9, dout),
                           (3, -2.65, -0.75, 1.2, 0.9, 'GND'), (4, -2.65, 0.75, 1.2, 0.9, din)], 'SK6812MINI-E')
    p.text('GPSDO', LX + 3.6, L1Y, 1.2, just='L'); p.text('NTP', LX + 3.6, L2Y, 1.2, just='L')
    LED_PARTS = [('C1', LX + 5.4, L1Y + 0.75, R2('5V', 'GND'), '100nF 50V X7R 0603', 'C14663'),
                 ('C2', LX + 5.4, L2Y + 0.75, R2('5V', 'GND'), '100nF 50V X7R 0603', 'C14663')]
    for ref, x, y, pd, val, _ in LED_PARTS:
        p.smd(ref, x, y, [(n, -dx, dy, w, h, nt) for n, dx, dy, w, h, nt in pd], val)    # pad 1 (5V) towards the LED
    # ---- solder pads to the main PCB edge pads J6 (3V3 / SCL / SDA / DIN / 5V / GND, main-board x 61.6 ... 78.1, 3.3 mm pitch)
    PAD_H = 3.0
    card_line(p); polarity_marks(p)
    PY = zy(PCB_TOP_Z) - PAD_H / 2             # pad spans z = 8.6 ... 11.6 mm: right-angle fillet with the main-PCB pad
    for k, nt in enumerate(('3V3', 'SCL', 'SDA', 'DIN', '5V', 'GND')):
        p.smd('PAD_' + nt, fx(61.6 + 3.3 * k), PY, [(1, 0, 0, 2.4, PAD_H, nt)], attr_smd=False)
    # keep parts and tracks off the band where the main PCB edge meets the panel (z 7.0 ... 8.6 mm), except the pads
    keepout(p, 6.0, zy(PCB_TOP_Z) + 0.05, PW - 6.0, zy(6.6), pour=True)
    # ---- encoder: Bourns PEC09-2320F-S0015 right-angle (main PCB, SW1): M7 x 0.75 bushing through the panel, washer + nut outside.
    # Datasheet REV. 09/19: shaft centre 6.5 mm above the main PCB; locating lug 2.0 x 0.8 mm, 6.0 mm below the shaft centre
    EX, EY = fx(ENC_BX), zy(PCB_TOP_Z + ENC_SHAFT_Z)
    p.npth('H_ENC', EX, EY, 7.5); keepout(p, EX - 4.3, EY - 4.3, EX + 4.3, EY + 4.3)
    p.rrect(EX, EY + ENC_LUG, 2.6, 1.4, 0.6); keepout(p, EX - 1.8, EY + 4.3, EX + 1.8, EY + ENC_LUG + 1.2)   # lug slot, hidden by the knob
    # ---- hand-routed (locked) I2C and 3V3 from the FPC pads to the edge pads: under the glass, below the window, then over
    # the edge-pad row from above. The 0.62 mm FPC pitch is too tight for the autorouter. y of FPC pin i: WY + (7.5 - i) * 0.62
    py = lambda i: WY + (7.5 - i) * 0.62
    xr = FX1 + 3.0                             # right end of the FPC pads
    xe = lambda k: fx(61.6 + 3.3 * k)          # edge pad k centre
    W2 = 0.2
    def lt(pts, net):
        for a_, b_ in zip(pts[:-1], pts[1:]):
            tr = pcbnew.PCB_TRACK(p.b); tr.SetStart(V(*a_)); tr.SetEnd(V(*b_)); tr.SetWidth(mm(W2)); tr.SetLayer(pcbnew.B_Cu)
            tr.SetNet(p.net(net)); tr.SetLocked(True); p.b.Add(tr)
    lt([(xr, py(11)), (xr + 2.2, py(11)), (xr + 2.2, 15.0), (61.8, 15.0), (61.8, 13.3), (xe(2), 13.3), (xe(2), PY)], 'SDA')
    lt([(xr, py(10)), (xr + 1.6, py(10)), (xr + 1.6, 15.6), (62.4, 15.6), (62.4, 13.9), (xe(1), 13.9), (xe(1), PY)], 'SCL')
    lt([(xr, py(8)), (xr + 0.8, py(8)), (xr + 0.8, 16.2), (xe(0), 16.2)], '3V3')
    lt([(xr, py(5)), (xr + 0.8, py(5))], '3V3')
    lt([(FX1 - 1.0, py(7)), (FX1 - 1.8, py(7))], 'GND')
    v = pcbnew.PCB_VIA(p.b); v.SetPosition(V(FX1 - 1.8, py(7))); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(p.net('GND')); v.SetLocked(True); p.b.Add(v)
    def gvia(x, y, px):                        # GND via next to a GND pad (F.Cu is the GND plane), short locked stub
        lt([(px, y), (x, y)], 'GND')
        v_ = pcbnew.PCB_VIA(p.b); v_.SetPosition(V(x, y)); v_.SetWidth(mm(0.6)); v_.SetDrill(mm(0.3)); v_.SetNet(p.net('GND')); v_.SetLocked(True); p.b.Add(v_)
    for ref, x, y, pd, val, _ in OLED_PARTS:
        if pd[-1][-1] == 'GND': gvia(x - 0.825 - 1.1, y, x - 0.825)
    for ref, x, y, pd, val, _ in LED_PARTS: gvia(x + 0.825 + 1.1, y, x + 0.825)
    # ---- route, pours, save
    p.pours(layers=(pcbnew.F_Cu,))
    route(p, 'front')
    p.pours(layers=(pcbnew.B_Cu,))
    out = p.save()
    # JLCPCB assembly files (bottom side = inside of the panel). CPL in Gerber coordinates (y up, as KiCad exports them).
    allp = [('LED1', LX, L1Y, 'SK6812MINI-E reverse-mount RGB LED', 'C5149201'), ('LED2', LX, L2Y, 'SK6812MINI-E reverse-mount RGB LED', 'C5149201')] + \
           [(r, x, y, v, l) for r, x, y, _, v, l in LED_PARTS + OLED_PARTS]
    with open(os.path.join(OUT, 'CPL_front.csv'), 'w') as f:
        f.write('Designator,Mid X,Mid Y,Layer,Rotation\n')
        for r, x, y, *_ in allp: f.write('%s,%.2fmm,%.2fmm,Bottom,0\n' % (r, x, -y))
    import collections
    g = collections.OrderedDict()
    for r, x, y, v, l in allp: g.setdefault((v.split(' (')[0], l), []).append(r)
    with open(os.path.join(OUT, 'BOM_front.csv'), 'w') as f:
        f.write('Comment,Designator,Footprint,LCSC Part #\n')
        for (v, l), refs in g.items():
            fp_ = 'SK6812MINI-E reverse mount' if l == 'C5149201' else ('SOD-323' if l == 'C2128' else ('R_0603' if v[0].isdigit() and ('k' in v.split()[0]) else 'C_0603'))
            f.write('%s,"%s",%s,%s\n' % (v, ','.join(refs), fp_, l))
    return out

# ---------------------------------------------------------------- rear panel
def dhole_pts(x, y, d, flat, n=96):
    """single-flat D outline: circle of diameter d, flat on the +x side, flat-to-opposite-arc distance = flat"""
    r = d / 2.0; xf = -r + flat; a = math.acos(xf / r); pts = []
    for i in range(n + 1):
        t = a + (2 * math.pi - 2 * a) * i / n
        pts.append((x + r * math.cos(t), y + r * math.sin(t)))
    return pts, (x + xf, y - r * math.sin(a)), (x + xf, y + r * math.sin(a))
def dcut(p, x, y, d, flat):
    pts, a, b = dhole_pts(x, y, d, flat)
    pts.append(pts[0])
    for p0, p1 in zip(pts[:-1], pts[1:]): p.seg(p0, p1, pcbnew.Edge_Cuts)
def perforate(p, ref, x, y, d, flat, hole=0.7, pitch=1.25):
    """break-out perforation along a D outline: NPTH holes whose outer edge touches the outline"""
    r = d / 2.0 - hole / 2; xf = -d / 2.0 + flat - hole / 2
    a = math.acos(xf / r)
    arc_len = r * (2 * math.pi - 2 * a); chord = 2 * r * math.sin(a)
    pts = []
    n_arc = max(2, int(round(arc_len / pitch)))
    for i in range(n_arc + 1):
        t = a + (2 * math.pi - 2 * a) * i / n_arc; pts.append((x + r * math.cos(t), y + r * math.sin(t)))
    n_fl = max(1, int(round(chord / pitch)))
    for i in range(1, n_fl):
        pts.append((x + xf, y - r * math.sin(a) + chord * i / n_fl))
    for i, (px, py) in enumerate(pts): p.npth('%s_%d' % (ref, i), px, py, hole)
    return len(pts)

SMA_D, SMA_FLAT = 6.5, 6.1     # SMA bulkhead D hole (datasheet min 6.35 / 5.97) - same as the splitter
BNC_D, BNC_FLAT = 9.7, 9.0     # BNC bulkhead D hole, 3/8-32 UNEF thread (typ. 9.6-9.8 / 8.9-9.1): CHECK against the chosen pigtail
def rear():
    p = Panel('rear'); p.common(skip=[(38.5, PH - 1.6)])      # no stitching via under the AUX text
    rx = lambda bx: X0 + BOARD_W - bx          # main-board x -> panel x (rear, seen from behind)
    SY = 10.0                                  # connector axis: z = 16 mm (7.4 mm above the main PCB)
    p.text('GNSS ANT', rx(14.0), 20.6, 1.4); p.text('3.3V DC', rx(14.0), 22.7, 1.0)   # antenna bias from LEA-M8S VCC_RF through 10 ohm (R5): no 5 V antennas
    dcut(p, rx(14.0), SY, SMA_D, SMA_FLAT)
    nperf = 0
    for bx, lab in ((30.0, '10MHz'), (47.0, '1PPS'), (64.0, 'AUX RF out')):
        x = rx(bx); dcut(p, x, SY, SMA_D, SMA_FLAT)
        nperf += perforate(p, 'P%d' % int(bx), x, SY, BNC_D, BNC_FLAT)
        p.text(lab, x, 20.6, 1.4)
    p.text('2.5kHz-200MHz', rx(64.0), 22.7, 1.0); p.text('3.3V CMOS', rx(64.0), 24.3, 1.0)   # Si5351C CLK0; open-circuit level
    # USB-C (RP2350-Plus module): receptacle centre about 2.2 mm above the main PCB (module 1.0 mm + 1.17 mm, Waveshare STEP)
    UX, UY = rx(82.0), zy(PCB_TOP_Z + 2.17)
    p.rrect(UX, UY, 12.6, 7.0, 2.0)            # room for the plug overmould (USB-C spec max 12.35 x 6.5 mm): the receptacle face is 2.3 mm behind the outer surface
    p.text('POWER / HOST', UX, 20.6, 1.3)
    p.text('BNC: break out the ring and file to the 9.7 mm D', rx(47.0), 24.2, 0.9, pcbnew.B_SilkS)
    p.pours(); out = p.save(); print('perforation holes', nperf); return out

if __name__ == '__main__':
    front(); rear()
