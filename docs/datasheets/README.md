# Datasheets and part documents

Reference copies used for the HamREF design. They belong to their manufacturers or sellers and are **not** covered by the
licences of this repository (see `LICENSE-DOCS.md`). Check the manufacturer's site for the current revision.

| Folder | Part | Content |
|---|---|---|
| `Bourns_encoders/` | Encoder SW1 | `PEC09.pdf` (REV. 09/19): **the part in use, PEC09-2320F-S0015**; shaft 6.5 mm and top 11.35 mm above the PCB. `PEC12R.pdf`: the earlier choice PEC12R-2220F-S0024, does not fit the case (shaft 10.0 mm, top about 16.7 mm). [Bourns PEC09](https://www.bourns.com/docs/product-datasheets/pec09.pdf), [Bourns PEC12R](https://www.bourns.com/docs/product-datasheets/pec12r.pdf) |
| `CTI_OSC5A2B02_10MHz_OCXO/` | OCXO X1 | Manufacturer datasheets |
| `CTI_OSC5A2B04_10MHz_OCXO/` | OCXO X1, variant bought for the prototype | Seller's dimension drawing (source of the X1 footprint, pins 19.05 mm square), photo and specification in Chinese. Not a manufacturer datasheet: measure your own part |
| `OLED_0.91_I2C_proto/` | OLED DS1 | Seller's pictures of the 0.91in module; `own_photos/`: the actual prototype module and its flex (NFP1315-185AY), source of the measured 14-pin order in `hardware/panels/README.md` |
| `RPi_Pico_2/` | RP2350 | Datasheet, hardware design guide, minimal KiCad design |
| `Waveshare_RP2350-Plus/` | MCU module A1 | Schematic, STEP model |
| `uBlox/` | GNSS module U3 | LEA-M8S datasheet, hardware integration manual, protocol specification, application notes |
| `../../enclosure/` | Fischer AKG 105 26 | Enclosure drawing: card slot 7.0 mm above the case bottom, 22 mm inner height |

## Not copied here

- **SK6812MINI-E** (LED1, LED2, LCSC C5149201): [LCSC datasheet](https://datasheet.lcsc.com/lcsc/2305101623_OPSCO-Optoelectronics-SK6812MINI-E_C5149201.pdf),
  [Rev. 04](https://akizukidenshi.com/goodsaffix/sk6812mini-e.pdf). The lead with the cut corner is GND. Pin numbers differ
  between revisions (older: 1 = VDD, 3 = GND; newer: 1 = GND), so go by the cut corner.
- The other ICs and passives: see the LCSC numbers in `hardware/proto-v0.1/fab/bom_jlc_smd_top.csv`.
