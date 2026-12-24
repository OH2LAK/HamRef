import sys, json, collections
import os; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from kigen import *

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'proto-v0.1')
g = Gen('hamref_proto_v0_1', OUT)
g.powernets = {'GND','3V3','3V3_GNSS','3V3_SYN','5V_MAIN','5V_USB','5V_EXT','5V_OCXO','5V_DAC','VSYS','VBUS_MOD'}

CNT = collections.Counter()
def ref(p): CNT[p] += 1; return f'{p}{CNT[p]}'

FP = dict(
 r='Resistor_SMD:R_0402_1005Metric', r6='Resistor_SMD:R_0603_1608Metric',
 c='Capacitor_SMD:C_0402_1005Metric', c6='Capacitor_SMD:C_0603_1608Metric', c8='Capacitor_SMD:C_0805_2012Metric',
 cp='Capacitor_THT:CP_Radial_D6.3mm_P2.50mm', fb='Inductor_SMD:L_0603_1608Metric', l='Inductor_SMD:L_0402_1005Metric',
 fuse='Fuse:Fuse_1812_4532Metric', smb='Diode_SMD:D_SMB', sma='Diode_SMD:D_SMA', tp='TestPoint:TestPoint_Pad_D1.5mm',
 mh='MountingHole:MountingHole_3.2mm_M3', sot5='Package_TO_SOT_SMD:SOT-23-5',
 h2='Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical', h3='Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical',
 h4='Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical', h5='Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical',
 h7='Connector_PinHeader_2.54mm:PinHeader_1x07_P2.54mm_Vertical',
 s2='Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical_SMD_Pin1Left',   # SMD jumpers: staggered gull-wing pads, JLC places them
 s3='Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical_SMD_Pin1Left',
 ufl='Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical', enc='Rotary_Encoder:RotaryEncoder_Bourns_Horizontal_PEC09-2xxxF-Sxxxx',
 fpads='HamREF:FrontPanel_EdgePads_1x06_P3.3mm',
 lea='RF_GPS:ublox_LEA', qfn20='Package_DFN_QFN:QFN-20-1EP_4x4mm_P0.5mm_EP2.6x2.6mm', msop10='Package_SO:MSOP-10_3x3mm_P0.5mm',
 xtal='Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm', ocxo='HamREF:OCXO_OSC5A2B02_EST',
)

class S:
    """Sheet wrapper with simple grid placement for small parts."""
    def __init__(self, name, fn, gx0=30, gy0=40):
        self.sh = g.sheet(name, fn, 'A2'); self.gx0=gx0; self.gy0=gy0; self.i=0; self.name=name
    def nxt(self):
        col, row = self.i % 12, self.i // 12
        self.i += 1
        return self.gx0 + col*40, self.gy0 + row*28
    ANCHOR_LIBS = {'Power_Management','Regulator_Linear','74xGxx','RF_GPS','Oscillator','Analog_DAC','HamREF','Connector_Generic'}
    def add(self, rf, lib, sym, val, pins, fp, xy=None, near=None, **kw):
        x, y = xy or self.nxt()
        r = self.sh.add(rf, lib, sym, val, x, y, pins=pins, footprint=fp, near=(near or getattr(self,'ctx',None)), **kw)
        self.last = rf
        if lib in self.ANCHOR_LIBS and not near: self.ctx = rf
        return r
    def set(self, rf): self.ctx = rf
    def R(self, val, a, b, fp='r', **kw): return self.add(ref('R'),'Device','R',val,{'1':a,'2':b},FP[fp],**kw)
    def C(self, val, a, b, fp='c', **kw): return self.add(ref('C'),'Device','C',val,{'1':a,'2':b},FP[fp],**kw)
    def CP(self, val, a, b, **kw): return self.add(ref('C'),'Device','C_Polarized',val,{'1':a,'2':b},FP['cp'],**kw)
    def FB(self, a, b, val='BLM18PG221SN1D', **kw): return self.add(ref('FB'),'Device','FerriteBead',val,{'1':a,'2':b},FP['fb'],mpn=val,**kw)
    def TP(self, net): return self.add(ref('TP'),'Connector','TestPoint',net,{'1':net},FP['tp'])
    def HDR(self, n, nets, val, fp, rf='J', **kw):
        return self.add(ref(rf),'Connector_Generic',f'Conn_01x0{n}',val,{str(i+1):nm for i,nm in enumerate(nets) if nm},FP[fp],**kw)
    def text(self, t, x, y, size=2.0): self.sh.text(t, x, y, size)

# ===================== POWER =====================
P = S('Power','power.kicad_sch', 30, 120)
P.text('POWER: 5V_USB (VBUS) / 5V_EXT -> JP1 -> 5V_MAIN -> TVS, OCXO switch, 3V3_GNSS LDO, ferrite-filtered 5V_DAC', 30, 20, 2.5)
P.text('JP1: 1-2 = USB power, 2-3 = external 5V. Module VSYS fed from 5V_MAIN through Schottky (D2). VBUS pad is direct USB VBUS.', 30, 28, 1.6)
P.HDR(2, ['5V_EXT','GND'], '5V_EXT', 'h2')
P.add(ref('F'),'Device','Polyfuse','1.1A hold',{'1':'VBUS_MOD','2':'5V_USB'},FP['fuse'],mpn='MF-MSMF110/16-2',mfr='Bourns',note='verify package/footprint')
P.HDR(3, ['5V_USB','5V_MAIN','5V_EXT'], 'JP1 PWR SEL', 's3', rf='JP')
P.add(ref('D'),'Device','D_TVS','SMBJ5.0A',{'1':'5V_MAIN','2':'GND'},FP['smb'],mpn='SMBJ5.0A',note='unidirectional: cathode (pad 1) to 5V_MAIN')
P.add(ref('D'),'Device','D_Schottky','SS14',{'1':'VSYS','2':'5V_MAIN'},FP['sma'],mpn='SS14',note='cathode to module VSYS')
P.CP('100uF 10V','5V_MAIN','GND'); P.C('10uF 10V','5V_MAIN','GND','c8')
# OCXO power switch
P.add(ref('U'),'Power_Management','TPS2065CDBV','TPS2065C',{'1':'5V_OCXO','3':'OCXO_FLT','4':'OCXO_EN','5':'5V_MAIN'},FP['sot5'],mpn='TPS2065CDBVR',mfr='TI',note='fixed ~1A limit, active-high EN, soft start')
TPS = P.last
P.R('100k','OCXO_EN','GND',near=TPS); P.R('100k','OCXO_FLT','3V3',near=TPS)
CNT['JP'] += 1   # JP2 (OCXO force-on: 5 V straight onto GP21) removed 2026-12-22; the number stays unused so JP3 keeps its name
P.set(TPS); P.C('10uF 10V','5V_OCXO','GND','c8'); P.C('100nF','5V_OCXO','GND'); P.CP('100uF 10V','5V_OCXO','GND')
# 3V3_GNSS LDO
P.add(ref('U'),'Regulator_Linear','LP5907MFX-3.3','LP5907-3.3',{'1':'5V_MAIN','3':'5V_MAIN','5':'3V3_GNSS'},FP['sot5'],nc=('4',),mpn='LP5907MFX-3.3/NOPB',mfr='TI')
P.C('1uF','5V_MAIN','GND','c6'); P.C('1uF','3V3_GNSS','GND','c6'); P.C('100nF','3V3_GNSS','GND')
# DAC supply
P.FB('5V_MAIN','5V_DAC'); P.C('10uF 10V','5V_DAC','GND','c8'); P.C('100nF','5V_DAC','GND')
# ADC 5V monitor
P.R('100k','5V_MAIN','ADC_5V'); P.R('100k','ADC_5V','GND'); P.C('100nF','ADC_5V','GND')
for n in ['5V_MAIN','5V_OCXO','3V3_GNSS','3V3','5V_DAC','GND']: P.TP(n)
# no mounting holes: board slides into case grooves (AKG 105.26)

# ===================== GNSS =====================
N = S('GNSS','gnss.kicad_sch', 150, 40)
N.text('GNSS: u-blox LEA-M8S on 3V3_GNSS. UART to MCU, TIMEPULSE -> 74LVC1G17 -> GP6. USB not used (VDD_USB=GND).', 30, 20, 2.5)
N.text('ANT bias: VCC_RF -> 10R -> V_ANT, 10nF at V_ANT (HIM). RF_IN straight to u.FL (short 50ohm trace); u.FL-SMA pigtail to the rear panel.', 30, 28, 1.6)
N.add(ref('U'),'RF_GPS','LEA-M8S','LEA-M8S-0',
  pins={'3':'GNSS_TXD','4':'GNSS_RXD','6':'3V3_GNSS','10':'GNSS_RESET','11':'3V3_GNSS','16':'GNSS_RF','18':'VCC_RF','19':'V_ANT','20':'ANT_DET_N','24':'GND','27':'GNSS_EXTINT','28':'GNSS_TIMEPULSE'},
  nc=('1','2','5','8','9','12','21','22','23','25','26'), fp=FP['lea'], xy=(60,100), mpn='LEA-M8S-0-10', mfr='u-blox',
  note='RESET_N: drive low or hi-Z only. SDA/SCL (DDC) unused. USB unused.')
LEA = N.last
N.add(ref('J'),'Connector','Conn_Coaxial','UFL GNSS ANT',{'1':'GNSS_RF','2':'GND'},FP['ufl'],xy=(120,60),mfr='Kinghelm',mpn='KH-IPEX-K501-29',note='u.FL -> SMA bulkhead pigtail (rear panel, always SMA)')
N.set(LEA); N.R('10','VCC_RF','V_ANT'); N.C('10nF','V_ANT','GND'); N.C('100nF','VCC_RF','GND')
N.C('4.7uF','3V3_GNSS','GND','c6'); N.C('100nF','3V3_GNSS','GND'); N.C('100nF','3V3_GNSS','GND')
N.add(ref('U'),'74xGxx','74LVC1G17','74LVC1G17',{'2':'GNSS_TIMEPULSE','4':'PPS_GNSS','5':'3V3'},FP['sot5'],nc=('1',),mpn='SN74LVC1G17DBVR',mfr='TI')
N.C('100nF','3V3','GND')
N.TP('GNSS_TXD'); N.TP('GNSS_RXD'); N.TP('PPS_GNSS')
N.R('100k','GNSS_EXTINT','GND', note='keeps EXTINT0 low at boot (MCU GP10 drives it)')

# ===================== CLOCK =====================
K = S('Clock','clock.kicad_sch', 30, 160)
K.text('CLOCK: OCXO + EFC DAC, 10MHz buffers, 1PPS OUT mux, Si5351C AUX synth (CLKIN = OCXO). I2C1: DAC 0x4C. I2C0: Si5351 0x60 + OLED 0x3C (front panel).', 30, 14, 2.2)
K.text('OCXO pin geometry unverified: placeholder 1x5 header, pad N = OCXO pin N (datasheet bottom view). Verify before layout.', 30, 22, 1.6)
K.add(ref('X'),'HamREF','OCXO_OSC5A2B02','OSC5A2B02',pins={'1':'OCXO_PIN','5':'5V_OCXO','2':'GND','3':'EFC'},nc=('4',),fp=FP['ocxo'],xy=(40,60),mfr='CTI',mpn='OSC5A2B02',note='used units often salvaged: test before fitting')
OCXO = K.last
# DAC
K.add(ref('U'),'Analog_DAC','AD5693RxRM','AD5693R',pins={'1':'5V_DAC','2':'3V3','3':'3V3','4':'GND','5':'GND','6':'GND','7':'I2C1_SCL','8':'I2C1_SDA','9':'DAC_VREF','10':'DAC_OUT'},fp=FP['msop10'],xy=(110,60),mfr='ADI',mpn='AD5693RBRMZ',note='A0=GND -> 0x4C. Set gain x2 (0-5V), clamp code to ~4.0V in firmware.')
DAC = K.last
K.C('10nF','DAC_VREF','GND'); K.C('100nF','3V3','GND'); K.C('100nF','5V_DAC','GND'); K.C('10uF 10V','5V_DAC','GND','c8')
K.R('4.7k','I2C1_SDA','3V3'); K.R('4.7k','I2C1_SCL','3V3')
K.R('4.7k','DAC_OUT','EFC_F1'); K.C('10uF 10V','EFC_F1','GND','c8')
K.R('4.7k','EFC_F1','EFC'); K.C('10uF 10V','EFC','GND','c8')
K.R('470k','EFC','ADC_EFC'); K.R('470k','ADC_EFC','GND'); K.C('100nF','ADC_EFC','GND')
K.TP('EFC'); K.TP('OCXO_OUT_RAW')
# NTC
K.set(OCXO)
K.add(ref('RT'),'Device','Thermistor_NTC','NTC 10k',{'1':'ADC_NTC','2':'GND'},FP['r6'],mpn='NCP18XH103F03RB',mfr='Murata',note='place next to OCXO')
K.R('10k','3V3','ADC_NTC'); K.C('100nF','ADC_NTC','GND')
K.set(DAC)
# 3V3 input buffer
K.add(ref('U'),'74xGxx','74LVC1G17','74LVC1G17',{'2':'OCXO_OUT_RAW','4':'OCXO_10M_BUF','5':'3V3'},FP['sot5'],nc=('1',),mpn='SN74LVC1G17DBVR',mfr='TI',note='5V-tolerant input; feeds MCU GP7 + Si5351 CLKIN')
K.R('33','OCXO_10M_BUF','OCXO_10M_3V3'); K.C('100nF','3V3','GND')
# REF OUT buffer (5V_OCXO domain)
K.add(ref('U'),'74xGxx','74AHCT1G125','74AHCT1G125',{'1':'GND','2':'OCXO_OUT_RAW','4':'REF_BUF','5':'5V_OCXO'},FP['sot5'],mpn='SN74AHCT1G125DBVR',mfr='TI',note='clean REF OUT path; /OE tied low')
K.R('47','REF_BUF','REF_OUT'); K.C('100nF','5V_OCXO','GND')
K.add(ref('J'),'Connector','Conn_Coaxial','UFL REF OUT',{'1':'REF_OUT','2':'GND'},FP['ufl'],mfr='Kinghelm',mpn='KH-IPEX-K501-29',note='u.FL -> SMA or BNC bulkhead pigtail (rear panel)')
# 1PPS OUT
K.HDR(3, ['PPS_GNSS','PPS_SEL','PPS_MCU'], 'JP3 1PPS SRC (1-2 GNSS, 2-3 MCU)', 's3', rf='JP')
K.add(ref('U'),'74xGxx','74LVC1G125','74LVC1G125',{'1':'GND','2':'PPS_SEL','4':'PPS_BUF','5':'3V3'},FP['sot5'],mpn='SN74LVC1G125DBVR',mfr='TI')
K.R('47','PPS_BUF','PPS_OUT'); K.C('100nF','3V3','GND')
K.add(ref('J'),'Connector','Conn_Coaxial','UFL 1PPS OUT',{'1':'PPS_OUT','2':'GND'},FP['ufl'],mfr='Kinghelm',mpn='KH-IPEX-K501-29',note='u.FL -> SMA or BNC bulkhead pigtail (rear panel)')
# Si5351C
K.add(ref('U'),'Oscillator','Si5351C-B-GM','Si5351C-B-GM',
  pins={'1':'XA_DNP','2':'XB_DNP','3':'SYN_INTR','4':'I2C0_SCL','5':'I2C0_SDA','6':'OCXO_10M_3V3','7':'AUX_OEB','10':'3V3_SYN','11':'3V3_SYN','13':'AUX_CLK0','14':'3V3_SYN','18':'3V3_SYN','20':'3V3_SYN','21':'GND'},
  nc=('8','9','12','15','16','17','19'),fp=FP['qfn20'],xy=(170,60),mfr='Skyworks',mpn='SI5351C-B-GM',note='I2C 0x60. XA/XB wired to DNP crystal Y1 only; with CLKIN used they stay open. Verify EP size.')
K.FB('3V3','3V3_SYN','BLM18PG221SN1D'); K.C('10uF 10V','3V3_SYN','GND','c8')
for _ in range(5): K.C('100nF','3V3_SYN','GND')
K.R('10k','AUX_OEB','3V3', note='outputs disabled at boot')
K.R('10k','SYN_INTR','3V3')
K.add(ref('Y'),'Device','Crystal_GND24','25MHz',{'1':'XA_DNP','2':'GND','3':'XB_DNP','4':'GND'},FP['xtal'],dnp=True,note='DNP; footprint for optional 25 MHz crystal (XA/XB would need connecting)')
K.R('0R','AUX_CLK0','AUX_OUT', note='Si5351C output is already 50 ohm (datasheet 7.6: R = 0); place for a series resistor if EMI requires')
K.add(ref('J'),'Connector','Conn_Coaxial','UFL AUX OUT',{'1':'AUX_OUT','2':'GND'},FP['ufl'],mfr='Kinghelm',mpn='KH-IPEX-K501-29',note='u.FL -> SMA or BNC bulkhead pigtail (rear panel); 3.3V CMOS, filter for LNB/Pluto TBD')
K.TP('AUX_OUT'); K.TP('PPS_OUT')

# ===================== MCU & UI =====================
M = S('MCU_UI','mcu_ui.kicad_sch', 200, 40)
M.text('MCU + UI: Waveshare RP2350-Plus module soldered via castellated pads. GPIO map = docs v0.9 (GP16 = OCXO_FLT).', 30, 14, 2.5)
M.text('Front panel PCB via edge pads J6: 0.91in OLED glass (SSD1315, FPC soldered to the panel) + 2x SK6812MINI-E. Encoder SW1 on the front edge.', 30, 22, 1.6)
M.add(ref('A'),'HamREF','RP2350-Plus','RP2350-Plus',
  pins={'1':'GNSS_RXD','2':'GNSS_TXD','4':'I2C1_SDA','5':'I2C1_SCL','6':'I2C0_SDA','7':'I2C0_SCL','9':'PPS_GNSS','10':'OCXO_10M_3V3','11':'PPS_MCU','12':'GNSS_RESET',
        '14':'GNSS_EXTINT','15':'ENC_A','16':'ENC_B','17':'ENC_SW','19':'LED_DATA_3V3','20':'AUX_OEB','21':'OCXO_FLT','27':'OCXO_EN','29':'SYN_INTR','30':'RUN_MOD',
        '31':'ADC_5V','32':'ADC_NTC','34':'ADC_EFC','36':'3V3','39':'VSYS','40':'VBUS_MOD','22':'GP17','24':'GP18','25':'GP19','26':'GP20'},
  nc=('35','37'),fp='HamREF:RP2350-Plus_Castellated',xy=(80,110),mfr='Waveshare',mpn='RP2350-Plus',note='footprint to be drawn from STEP/drawing; see docs')
M.R('4.7k','I2C0_SDA','3V3'); M.R('4.7k','I2C0_SCL','3V3')
M.C('10uF 10V','3V3','GND','c8'); M.C('100nF','3V3','GND')
M.add(ref('SW'),'Device','RotaryEncoder_Switch','ENC PEC09 horiz',{'A':'ENC_A','B':'ENC_B','C':'GND','S1':'ENC_SW','S2':'GND'},FP['enc'],mfr='Bourns',mpn='PEC09-2320F-S0015',note='right-angle encoder on the front edge, M7 bushing with nut through the front panel; hand-soldered')
for n in ('ENC_A','ENC_B','ENC_SW'): M.C('100nF',n,'GND')
M.add(ref('U'),'74xGxx','74AHCT1G125','74AHCT1G125',{'1':'GND','2':'LED_DATA_3V3','4':'LED_DATA_BUF','5':'5V_MAIN'},FP['sot5'],mpn='SN74AHCT1G125DBVR',mfr='TI',note='3V3 -> 5V level shift for the SK6812MINI-E LEDs on the front panel PCB')
M.R('330','LED_DATA_BUF','LED_DATA'); M.C('100nF','5V_MAIN','GND')
M.HDR(6, ['3V3','I2C0_SCL','I2C0_SDA','LED_DATA','5V_MAIN','GND'], 'J FRONT PANEL', 'fpads', note='edge solder pads to the front panel PCB (OLED glass + 2x SK6812MINI-E)')
M.HDR(2, ['GNSS_RESET','GND'], 'J RESET GNSS (short=reset)', 's2')
M.HDR(2, ['RUN_MOD','GND'], 'J RUN (short=MCU reset)', 's2')
M.HDR(7, ['GP17','GP18','GP19','GP20','3V3','GND','5V_MAIN'], 'J SPARE GPIO', 'h7')
M.TP('OCXO_FLT')

# ===== OCXO output waveform option (kept last so existing reference numbers do not change) =====
# Square (HCMOS) OCXO, default: fit the 0R bypass only. Sine OCXO: remove the bypass, fit everything else.
K.text('OCXO OUTPUT OPTION. SQUARE (default): fit 0R OCXO_PIN->OCXO_OUT_RAW only. SINE: leave that 0R out, fit AC coupling, bias, clamp, Schmitt buffer and output 0R.', 30, 30, 1.6)
K.set(OCXO)
K.R('0R SQUARE','OCXO_PIN','OCXO_OUT_RAW', note='fit for square-wave OCXO only')
K.C('10nF SINE','OCXO_PIN','SQ_AC', dnp=True)
K.R('470 SINE','SQ_AC','SQ_IN', dnp=True)
K.add(ref('D'),'Diode','BAT54S','BAT54S SINE',{'1':'GND','2':'3V3','3':'SQ_IN'},'Package_TO_SOT_SMD:SOT-23',dnp=True,mpn='BAT54S',note='clamp to GND / 3V3')
K.R('10k SINE','SQ_IN','3V3', dnp=True); K.R('10k SINE','SQ_IN','GND', dnp=True)
K.add(ref('U'),'74xGxx','74LVC1G17','74LVC1G17 SINE',{'2':'SQ_IN','4':'SQ_OUT','5':'3V3'},FP['sot5'],nc=('1',),dnp=True,mpn='SN74LVC1G17DBVR',mfr='TI',note='sine to square, Schmitt input')
K.C('100nF SINE','3V3','GND', dnp=True)
K.R('0R SINE','SQ_OUT','OCXO_OUT_RAW', dnp=True)

# ===== GNSS antenna current detection (u-blox HIM UBX-15030060 figure 13), added 2026-12-22; at the end so reference numbers stay =====
N.text('ANTENNA OPEN DETECTION: antenna current through R5 (10R) pulls V_ANT below ANT_TH (VCC_RF - 18 mV) above about 1.8 mA: ANT_DET_N low = antenna draws current.', 130, 88, 1.6)
N.set(LEA)
N.add(ref('U'),'Amplifier_Operational','MCP6001-OT','TLV9001',{'1':'ANT_DET_N','2':'GND','3':'V_ANT','4':'ANT_TH','5':'VCC_RF'},FP['sot5'],mpn='TLV9001IDBVR',mfr='TI',note='antenna current comparator: rail-to-rail input, offset max 1.6 mV')
N.R('560','VCC_RF','ANT_TH'); N.R('100k','ANT_TH','GND'); N.C('100nF','VCC_RF','GND'); N.TP('ANT_DET_N')

g.write()
import shutil
shutil.copytree(os.path.join(HERE,'fplib','hamref.pretty'), OUT+'/hamref.pretty', dirs_exist_ok=True)
open(OUT+'/fp-lib-table','w').write('(fp_lib_table\n  (version 7)\n  (lib (name "HamREF")(type "KiCad")(uri "${KIPRJMOD}/hamref.pretty")(options "")(descr "HamREF project footprints"))\n)\n')
open(OUT+'/hamref_proto_v0_1.kicad_pro','w').write(json.dumps({'meta':{'filename':'hamref_proto_v0_1.kicad_pro','version':1},'sheets':[],'text_variables':{},
    # copper may run to the board edge: the case-groove strips are bare GND copper by design
    'board':{'design_settings':{'rules':{'min_copper_edge_clearance':0.0,'min_hole_clearance':0.25,'min_clearance':0.15}}}},indent=2))
json.dump([dict(p) for s in g.sheets for p in s.parts], open(OUT+'/parts.json','w'), indent=1)
print('parts:', sum(len(s.parts) for s in g.sheets))
