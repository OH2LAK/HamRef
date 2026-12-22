#!/bin/bash
# usage: route.sh <workdir>   (workdir has parts.json, n.net, hamref.pretty)
set -e
W=$1; HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE" && python3 build_pcb.py "$W" | tail -1
cd "$W"
export_dsn() {
python3 - "$1" <<'PY'
import pcbnew,re
b=pcbnew.LoadBoard(__import__('sys').argv[1]); pcbnew.ExportSpecctraDSN(b,'hamref.dsn')
t=open('hamref.dsn').read()
pw=['3V3','3V3_GNSS','5V_DAC','5V_EXT','5V_MAIN','5V_OCXO','5V_USB','VBUS_MOD','VSYS']
for n in pw: t=re.sub(r'(?<=\s)'+re.escape(n)+r'(?=\s)','',t,count=0) if False else t
m=re.search(r'\(class kicad_default "" ([^(]*)\(circuit',t,re.S)
names=m.group(1).split()
# clock / EFC nets: top layer only (microstrip over the In1 GND plane, no vias); the OCXO output also
# reaches the bottom-side sine-option parts, so it may use B.Cu as well
CLK=['REF_BUF','REF_OUT','OCXO_10M_BUF','OCXO_10M_3V3','AUX_CLK0','AUX_OUT','PPS_BUF','PPS_OUT','EFC','EFC_F1','DAC_OUT']
CLK2=['OCXO_OUT_RAW']
rest=[n for n in names if n not in pw and n not in CLK and n not in CLK2]; pwn=[n for n in names if n in pw]
t=t.replace(m.group(0),'(class kicad_default "" '+' '.join(rest)+'\n      (circuit',1)
t=t.replace('(class Power\n','(class Power '+' '.join(pwn)+'\n',1)
cls=''
for nm,lst,lay in (('Clock',CLK,'F.Cu'),('Clock2',CLK2,'F.Cu B.Cu')):
    lst=[n for n in lst if n in names]
    if lst: cls+='    (class %s %s\n      (circuit\n        (use_via Via[0-3]_600:300_um)\n        (use_layer %s)\n      )\n      (rule\n        (width 250)\n        (clearance 200.1)\n      )\n    )\n'%(nm,' '.join(lst),lay)
t=t.replace('    (class Power',cls+'    (class Power',1)
t=t.replace('(layer In1.Cu\n      (type signal)','(layer In1.Cu\n      (type power)',1)
open('hamref.dsn','w').write(t)
PY
}
SRC=hamref_proto_v0_1.kicad_pcb
for attempt in 1 2 3 4; do
  rm -f hamref.ses
  export_dsn $SRC   # later attempts resume from the previous partial result
  timeout 480 xvfb-run -a java -jar ${FR_JAR:-$HOME/freerouting-1.9.0.jar} -de hamref.dsn -do hamref.ses -mp 40 > fr19.log 2>&1 || true
  [ -f hamref.ses ] || { echo "attempt $attempt: Freerouting gave no result (timeout), keeping the previous one"; break; }
  R=$(python3 "$HERE/import_ses.py" hamref_proto_v0_1.kicad_pcb hamref.ses routed.kicad_pcb)
  echo "attempt $attempt: $R"
  case "$R" in *"unrouted pairs 0"*) break;; esac
  SRC=routed.kicad_pcb
done
python3 "$HERE/silk_pass.py" routed.kicad_pcb routed.kicad_pcb      # labels + designators first,
python3 "$HERE/gnd_finish.py" routed.kicad_pcb routed.kicad_pcb     # then GND pours, edge via fence and stitching (avoids the silk text)
python3 - <<'PY'
import pcbnew,re,collections
import shutil; shutil.copy('routed.kicad_pcb','drc_tmp.kicad_pcb'); shutil.copy('hamref_proto_v0_1.kicad_pro','drc_tmp.kicad_pro')   # DRC rules come from the project file
b=pcbnew.LoadBoard('drc_tmp.kicad_pcb'); pcbnew.WriteDRCReport(b,'drc.rpt',pcbnew.EDA_UNITS_MILLIMETRES,True)
t=open('drc.rpt').read()
c=collections.Counter(re.findall(r'^\[(\w+)\]',t,re.M)); print(dict(c))
PY
