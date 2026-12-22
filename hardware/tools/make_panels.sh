#!/bin/bash
# Regenerate the front and rear panel PCBs and their JLCPCB Gerber zips (KiCad 7: pcbnew python + kicad-cli).
set -e
D=$(cd "$(dirname "$0")/../panels" && pwd)
/usr/bin/python3 "$D/panels.py" "$D"
for s in front rear; do
  T=$(mktemp -d)
  kicad-cli pcb export gerbers -l F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts --subtract-soldermask -o "$T/" "$D/panel_$s.kicad_pcb" >/dev/null
  kicad-cli pcb export drill --format excellon --excellon-separate-th -u mm -o "$T/" "$D/panel_$s.kicad_pcb" >/dev/null
  rm -f "$D/panel_${s}_gerber_JLCPCB.zip"; (cd "$T" && zip -q "$D/panel_${s}_gerber_JLCPCB.zip" *); rm -rf "$T"
done
echo "panels done"
