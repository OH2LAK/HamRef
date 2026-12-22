"""Wide copper for the OCXO 5 V supply path (about 0.6 A during warm-up): USB VBUS -> F1 -> JP1 -> 5V_MAIN -> TPS2065C -> OCXO.
Follows the routed tracks between the listed pads, lays same-net zones over them (they fill whatever room the other nets
leave, the 0.5 mm track stays as the core) and adds parallel vias at the layer changes. Refill the zones afterwards.
Usage: power_pours.py <in.kicad_pcb> <out.kicad_pcb>"""
import sys, math, heapq, pcbnew
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
from pcbnew import FromMM as mm
PATHS = [('VBUS_MOD', 'A1.40', 'F1.1', 1.0), ('5V_USB', 'F1.2', 'JP1.1', 1.0), ('5V_EXT', 'J1.1', 'JP1.3', 1.0), ('5V_MAIN', 'JP1.2', 'U1.5', 1.0),
         ('5V_OCXO', 'U1.1', 'X1.5', 0.9), ('5V_OCXO', 'X1.5', 'C5.1', 0.75)]     # net, from, to, half width of the band
N_VIAS = 3                       # vias in parallel at each layer change (the routed one included)
b = pcbnew.LoadBoard(sys.argv[1])
LAY = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
V = lambda v: (v.x/1e6, v.y/1e6)
class It: pass
def items(net):
    out = []
    for t in b.GetTracks():
        if t.GetNetname() != net: continue
        i = It(); i.o = t
        if t.GetClass() == 'PCB_VIA': i.g = Point(V(t.GetPosition())).buffer(t.GetWidth()/2e6); i.l = set(LAY); i.c = 0.3
        else:
            i.line = LineString([V(t.GetStart()), V(t.GetEnd())]) if t.GetLength() > 0 else Point(V(t.GetStart())); i.g = i.line.buffer(t.GetWidth()/2e6 - 0.02); i.l = {t.GetLayer()}; i.c = t.GetLength()/1e6
        i.pad = None; out.append(i)
    for f in b.Footprints():
        for p in f.Pads():
            if p.GetNetname() != net: continue
            i = It(); i.o = p; bb = p.GetBoundingBox(); i.g = box(bb.GetLeft()/1e6, bb.GetTop()/1e6, bb.GetRight()/1e6, bb.GetBottom()/1e6)
            i.l = {l for l in LAY if p.IsOnLayer(l)}; i.c = 0.5; i.pad = f.GetReference() + '.' + p.GetNumber(); out.append(i)
    return out
def path(net, a, c):
    it = items(net); s = next(k for k, i in enumerate(it) if i.pad == a); e = next(k for k, i in enumerate(it) if i.pad == c)
    dist, prev, q = {s: 0}, {}, [(0, s)]
    while q:
        d, k = heapq.heappop(q)
        if k == e: break
        if d > dist[k]: continue
        for m, j in enumerate(it):
            if m != k and it[k].l & j.l and it[k].g.intersects(j.g) and d + j.c < dist.get(m, 1e9):
                dist[m] = d + j.c; prev[m] = k; heapq.heappush(q, (d + j.c, m))
    r = [e]
    while r[-1] != s: r.append(prev[r[-1]])
    return [it[k] for k in r[::-1]]
def foreign(net):
    """copper of the other nets (all layers) and all drills, for the extra vias"""
    cu, dr = [], []
    for t in b.GetTracks():
        g = Point(V(t.GetPosition())) if t.GetClass() == 'PCB_VIA' else LineString([V(t.GetStart()), V(t.GetEnd())]) if t.GetLength() > 0 else Point(V(t.GetStart()))
        if t.GetNetname() != net: cu.append(g.buffer(t.GetWidth()/2e6))
        if t.GetClass() == 'PCB_VIA': dr.append(g.buffer(t.GetDrill()/2e6))
    for f in b.Footprints():
        for p in f.Pads():
            bb = p.GetBoundingBox(); cu.append(box(bb.GetLeft()/1e6, bb.GetTop()/1e6, bb.GetRight()/1e6, bb.GetBottom()/1e6))   # no via in any pad
            if p.GetDrillSize().x: dr.append(Point(V(p.GetPosition())).buffer(p.GetDrillSize().x/2e6))
        for z in f.Zones():
            if z.GetIsRuleArea() and z.GetDoNotAllowVias():
                bb = z.GetBoundingBox(); cu.append(box(bb.GetLeft()/1e6, bb.GetTop()/1e6, bb.GetRight()/1e6, bb.GetBottom()/1e6))
    for z in b.Zones():
        if z.GetIsRuleArea() and z.GetDoNotAllowVias():
            bb = z.GetBoundingBox(); cu.append(box(bb.GetLeft()/1e6, bb.GetTop()/1e6, bb.GetRight()/1e6, bb.GetBottom()/1e6))
    for d in b.GetDrawings():                       # keep the silk texts readable
        if d.GetClass() == 'PCB_TEXT' and d.GetLayer() == pcbnew.F_SilkS:
            bb = d.GetBoundingBox(); cu.append(box(bb.GetLeft()/1e6, bb.GetTop()/1e6, bb.GetRight()/1e6, bb.GetBottom()/1e6).buffer(-0.15))
    return unary_union(cu), unary_union(dr)
bands = {}
for net, a, c, hw in PATHS:
    p = path(net, a, c); print(net, a, '->', c, 'routed %.1f mm' % sum(i.c for i in p if not i.pad and i.o.GetClass() != 'PCB_VIA'))
    seg = [i for i in p if not i.pad and i.o.GetClass() != 'PCB_VIA']
    for i in seg: bands.setdefault((net, i.o.GetLayer()), []).append(i.line.buffer(hw))
    for i in p:
        if i.pad and i.o.GetAttribute() == pcbnew.PAD_ATTRIB_SMD: bands.setdefault((net, pcbnew.F_Cu), []).append(i.g.buffer(0.05))
        if i.pad or i.o.GetClass() != 'PCB_VIA': continue
        x0, y0 = V(i.o.GetPosition()); r = i.o.GetWidth()/2e6; dr = i.o.GetDrill()/2e6; n = 1
        cu, drl = foreign(net)
        cand = sorted((math.hypot(dx/10, dy/10), x0 + dx/10, y0 + dy/10) for dx in range(-22, 23) for dy in range(-22, 23))
        for d, x, y in cand:
            if n >= N_VIAS or d > 2.2: break
            pt = Point(x, y)
            if d < 0.95 or cu.distance(pt) < r + 0.22 or drl.distance(pt) < dr + 0.3: continue
            v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y))); v.SetWidth(i.o.GetWidth()); v.SetDrill(i.o.GetDrill()); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(b.FindNet(net)); v.SetLocked(True); b.Add(v); drl = unary_union([drl, pt.buffer(dr)]); n += 1
            for (k, l), lst in bands.items():
                pass
            for j in seg:
                if j.g.distance(Point(x0, y0)) < 0.5: bands[(net, j.o.GetLayer())].append(LineString([(x0, y0), (x, y)]).buffer(max(hw*0.8, 0.6)))
        print('   via at %.2f,%.2f: %d in parallel' % (x0 - 50, y0 - 40, n))
for (net, layer), gs in bands.items():
    u = unary_union(gs); u = u.buffer(0.3).buffer(-0.3).simplify(0.01)
    for g in (u.geoms if hasattr(u, 'geoms') else [u]):
        z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(b.FindNet(net)); z.SetZoneName('PWR_' + net); z.SetAssignedPriority(10)
        o = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in list(g.exterior.coords)[:-1]: o.Append(mm(x), mm(y))
        o.SetClosed(True); z.Outline().AddOutline(o)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL); z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.8))
        z.SetLocalClearance(mm(0.2)); z.SetMinThickness(mm(0.3)); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); b.Add(z)
b.Save(sys.argv[2]); print('power pours added:', len(bands))
