# HamREF logo (silkscreen source)

`hamref_logo.json` is the silk-polygon source used by `../build_pcb.py` (scaled to `LOGO_W` mm).
It is generated from the master logo in the HamREF-splitter repository
(`hardware/kicad/logo.json`, scripts `make_clock.py`, `compose_logo_left.py`), widened by about
0.09 mm total so thin strokes survive the silkscreen process.

The vector artwork is in `hamref_logo.svg` (full logo) and `hamref_logo_symbol.svg` (symbol only).
`hamref_logo_preview.png` is a black-on-white preview of the silk polygons.

The older `make_logo.py` traced the logo from the enclosure mockup photo; it is kept for history only.
