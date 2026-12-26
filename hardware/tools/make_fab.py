#!/usr/bin/python3
"""JLCPCB order files for the main board: Gerber + drill zip, top-side SMT BOM + CPL (LCSC numbers),
hand-solder list, DNP list and a list of parts to buy separately.  Usage: make_fab.py <project dir>  (KiCad 7)"""
import sys, os, csv, subprocess, tempfile, shutil, collections, re
import xml.etree.ElementTree as ET
import pcbnew
PROJ = sys.argv[1]; NAME = 'hamref_proto_v0_1'; FAB = os.path.join(PROJ, 'fab'); os.makedirs(FAB, exist_ok=True)
PCB = os.path.join(PROJ, NAME + '.kicad_pcb'); SCH = os.path.join(PROJ, NAME + '.kicad_sch')
def run(*a): subprocess.run(a, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
# Gerbers + drill
T = tempfile.mkdtemp()
run('kicad-cli', 'pcb', 'export', 'gerbers', '-l', 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts', '--subtract-soldermask', '-o', T + '/', PCB)
run('kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th', '-u', 'mm', '-o', T + '/', PCB)
z = os.path.join(FAB, NAME + '_gerbers.zip')
if os.path.exists(z): os.remove(z)
shutil.make_archive(z[:-4], 'zip', T); shutil.rmtree(T)
# parts from the schematic (value, footprint, MPN, DNP)
T = tempfile.mkdtemp(); x = os.path.join(T, 'bom.xml'); run('kicad-cli', 'sch', 'export', 'python-bom', '-o', x, SCH)
comps = {}
for c in ET.parse(x).iter('comp'):
    f = {e.get('name'): e.text or '' for e in c.iter('field')}
    comps[c.get('ref')] = dict(val=c.findtext('value'), fp=(c.findtext('footprint') or '').split(':')[-1], mpn=f.get('MPN', ''),
                               dnp=any(p.get('name') == 'dnp' for p in c.findall('property')))
shutil.rmtree(T)
b = pcbnew.LoadBoard(PCB); fps = {f.GetReference(): f for f in b.GetFootprints()}
# LCSC numbers checked against the JLC/LCSC parts list (jlcsearch) on 2026-12-21
LCSC = {('10', 'R_0402_1005Metric'): 'C25077', ('33', 'R_0402_1005Metric'): 'C25105', ('47', 'R_0402_1005Metric'): 'C25118',
        ('330', 'R_0402_1005Metric'): 'C25104', ('4.7k', 'R_0402_1005Metric'): 'C25900', ('100k', 'R_0402_1005Metric'): 'C25741', ('560', 'R_0402_1005Metric'): 'C25126', ('TLV9001', 'SOT-23-5'): 'C398363',
        ('10k', 'R_0402_1005Metric'): 'C25744', ('470k', 'R_0402_1005Metric'): 'C25790', ('0R SQUARE', 'R_0402_1005Metric'): 'C17168', ('0R', 'R_0402_1005Metric'): 'C17168',
        ('100nF', 'C_0402_1005Metric'): 'C1525', ('10nF', 'C_0402_1005Metric'): 'C15195', ('10uF 10V', 'C_0805_2012Metric'): 'C15850',
        ('1uF', 'C_0603_1608Metric'): 'C15849', ('4.7uF', 'C_0603_1608Metric'): 'C19666',
        ('SMBJ5.0A', 'D_SMB'): 'C151912', ('SS14', 'D_SMA'): 'C2480', ('1.1A hold', 'Fuse_1812_4532Metric'): 'C210834',
        ('BLM18PG221SN1D', 'L_0603_1608Metric'): 'C80165', ('NTC 10k', 'R_0603_1608Metric'): 'C13564',
        ('TPS2065C', 'SOT-23-5'): 'C353882', ('LP5907-3.3', 'SOT-23-5'): 'C80670', ('74LVC1G17', 'SOT-23-5'): 'C19829662',
        ('74AHCT1G125', 'SOT-23-5'): 'C7484', ('74LVC1G125', 'SOT-23-5'): 'C23654',
        ('AD5693R', 'MSOP-10_3x3mm_P0.5mm'): 'C650136', ('Si5351C-B-GM', 'QFN-20-1EP_4x4mm_P0.5mm_EP2.6x2.6mm'): 'C3608122'}
UFL = 'C411563'
NOTE = {'74LVC1G17': 'check manufacturer is TI in JLC preview', 'Si5351C-B-GM': 'low stock (about 30); alternative C2649375 SI5351C-B-GMR (same part on reel)',
        'AD5693R': 'AD5693RBRMZ-RL7 = same part on reel', 'u.FL': 'KH-IPEX-K501-29 (Hirose U.FL compatible): compare its land pattern with U.FL-R-SMT-1'}
CAND = {}
# SMD pin headers (jumpers JP1, JP3, reset pins J7/J8): DEALON, staggered pads, same parts as on HamREF-splitter
SMDHDR = {'PinHeader_1x02_P2.54mm_Vertical_SMD_Pin1Left': ('C5160785', 'DZ254S-11-02-48', '1x02 SMD pin header'),
          'PinHeader_1x03_P2.54mm_Vertical_SMD_Pin1Left': ('C5160786', 'DZ254S-11-03-48', '1x03 SMD pin header')}
NOT_ASSEMBLED = ('A1', 'J6', 'U3')      # RP2350-Plus module, front-panel edge pads (no part), LEA-M8S (own stock, hand-soldered)
def smt_top(r, c):
    f = fps.get(r)
    return f is not None and not f.IsFlipped() and (f.GetAttributes() & pcbnew.FP_SMD) and not c['dnp'] and not r.startswith('TP') and r not in NOT_ASSEMBLED
def key(s): m = re.match(r'([A-Z]+)(\d+)', s); return (m.group(1), int(m.group(2))) if m else (s, 0)
groups = collections.defaultdict(list)
for r, c in comps.items():
    if not smt_top(r, c): continue
    if c['fp'] in SMDHDR: groups[(SMDHDR[c['fp']][2], c['fp'], SMDHDR[c['fp']][1])].append(r)
    else: groups[('u.FL receptacle' if c['fp'].startswith('U.FL') else c['val'], c['fp'], c['mpn'])].append(r)
rows = [['Comment', 'Designator', 'Footprint', 'LCSC Part #', 'MPN', 'Qty', 'Note']]
nv = nc = nn = 0
for (v, fp, mpn), refs in sorted(groups.items(), key=lambda k: key(sorted(k[1], key=key)[0])):
    refs = sorted(refs, key=key)
    l = UFL if fp.startswith('U.FL') else SMDHDR[fp][0] if fp in SMDHDR else LCSC.get((v, fp), '')
    note = NOTE['u.FL'] if fp.startswith('U.FL') else 'shunts fitted by hand (order_extras)' if fp in SMDHDR else NOTE.get(v, '')
    if not l and (v, fp) in CAND: note = 'UNVERIFIED candidate %s - check before use' % CAND[(v, fp)]; nc += 1
    elif not l: note = 'not found / not searched'; nn += 1
    else: nv += 1
    rows.append([v, ','.join(refs), fp, l, mpn, len(refs), note])
csv.writer(open(os.path.join(FAB, 'bom_jlc_smd_top.csv'), 'w', newline='')).writerows(rows)
m = pcbnew.ToMM
with open(os.path.join(FAB, 'cpl_jlc_smd_top.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    for r in sorted([r for g in groups.values() for r in g], key=key):
        p = fps[r].GetPosition()
        w.writerow([r, '%.4fmm' % m(p.x), '%.4fmm' % -m(p.y), 'Top', '%g' % (fps[r].GetOrientationDegrees() % 360)])
def simple(path, sel, extra=()):
    g = collections.defaultdict(list)
    for r, c in comps.items():
        if sel(r, c): g[(c['val'], c['fp'], c['mpn'])].append(r)
    rr = [['Comment', 'Designator', 'Footprint', 'MPN', 'Qty']]
    for (v, fp, mpn), refs in sorted(g.items(), key=lambda k: key(sorted(k[1], key=key)[0])): rr.append([v, ','.join(sorted(refs, key=key)), fp, mpn, len(refs)])
    csv.writer(open(os.path.join(FAB, path), 'w', newline='')).writerows(rr + list(extra))
simple('bom_hand_solder.csv', lambda r, c: r in fps and not c['dnp'] and not r.startswith('TP') and r != 'J6' and (not (fps[r].GetAttributes() & pcbnew.FP_SMD) or r in ('A1', 'U3')))
simple('bom_dnp.csv', lambda r, c: c['dnp'])
with open(os.path.join(FAB, 'order_extras.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['Item', 'Part', 'Source / LCSC', 'Qty per unit', 'Notes'])
    w.writerow(['GNSS ANT pigtail', 'KH-SMAKW-IPEX-RG1.78-50 (u.FL gen 1 to SMA female bulkhead, 50 mm, RG1.78)', 'LCSC C7541956', 1, 'J2 to the rear panel; always SMA'])
    w.writerow(['Output pigtails, SMA option', 'KH-SMAKW-IPEX-RG1.78-50', 'LCSC C7541956', 3, 'J3 10 MHz, J4 1PPS, J5 AUX (same part as the splitter)'])
    w.writerow(['Output BNC option, connector', 'HL2-BNC-50KY (BNC female bulkhead, 3/8-32 UNEF thread, solder pin, with nut, washer and ground lug)', 'LCSC C22468765', 3, 'instead of the SMA option; fits the 9.7 mm / 9.0 mm D hole by its drawing, not yet tried'])
    w.writerow(['Output BNC option, cable', 'KHA-(RG1.13)-TX80-IPEX-221 (u.FL gen 1 to open end, 80 mm, RG1.13)', 'LCSC C7501991', 3, 'solder to the BNC pin and ground lug. A ready-made u.FL to BNC female pigtail also works if its thread is 3/8-32 (small bulkhead); the common 1/2-28 type does not fit: its inner flange hits the main PCB'])
    w.writerow(['Encoder', 'Bourns PEC09-2320F-S0015 (right-angle PC pins, M7 bushing with nut and washer, 30 detents / 15 pulses, push switch 0.5 mm, 20 mm flatted 6 mm shaft)', 'Mouser / DigiKey', 1, 'SW1, hand-soldered after the nut is tightened on the front panel; any PEC09-2x20F-S00xx fits (not the -T or -N versions)'])
    w.writerow(['Shunt jumpers', 'DEALON M254D-02-135-B, 2.54 mm, open top with grip tab', 'LCSC C2998929', 2, 'JP1, JP3; J7/J8 reset pins are shorted with tweezers'])
    w.writerow(['Knob', 'knob for 6 mm D shaft, 13.5-14 mm diameter', '-', 1, 'covers the encoder nut (12.7 mm) and the lug slot, clear of the panel screw heads'])
    w.writerow(['OLED glass', '0.91in 128x32 I2C OLED glass, 14-pin solder FPC 0.62 mm pitch (SSD1306/SSD1315), e.g. HS91L02W2C01 or N091-2832TSWFG02-H14', 'LCSC C5248081 / C2890599 (check pin order)', 1, 'glued behind the front-panel window, FPC hand-soldered to the panel (DS1); or taken off a 0.91in module'])
    w.writerow(['Front panel PCB', 'panel_front (2.0 mm, matte black, white silk) bare board', 'JLCPCB', 1, 'hardware/panels; its 15 parts (BOM_front.csv) are hand-soldered'])
    w.writerow(['Rear panel PCB', 'panel_rear (2.0 mm, matte black, white silk)', 'JLCPCB', 1, 'hardware/panels'])
print('fab: BOM rows', len(rows) - 1, 'verified', nv, 'candidates', nc, 'none', nn)
