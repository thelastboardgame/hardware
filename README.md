# The Last Board Game — Open Hardware (`v3` Reference Kit)

[![License: CC BY-NC-SA 4.0](https://img.shields.io/badge/Hardware%20%26%20Firmware-CC%20BY--NC--SA%204.0-f0642b)](LICENSE)
[![3D CAD & PCB Inspector](https://img.shields.io/badge/3D%20CAD%20%26%20PCB%20Inspector-Live%20WebGL-1b1d3c)](https://thelastboardgame.github.io/hardware/)
[![Play Online](https://img.shields.io/badge/Game%20Library-play.thelastboardgame.com-1c489c)](https://play.thelastboardgame.com/)
[![Design Studio](https://img.shields.io/badge/Design%20Studio-create.thelastboardgame.com-4a5bae)](https://create.thelastboardgame.com/)

Open mechanical CAD, two-layer PCBs, 3D assemblies, and sync firmware for **The Last Board Game** — a tabletop game system built around **battery-free square colour e-paper tiles** and a **desktop USB-C / Bluetooth edge-socket sync tray**.

> ### [Open Interactive 3D CAD & PCB Viewer &rarr;](https://thelastboardgame.github.io/hardware/)
> Orbit, slice, and explode the watertight STL shells and routed two-layer Gerber copper traces directly in your browser via GitHub Pages (desktop & mobile, zero install):
> **[16-Slot Sync Hub](https://thelastboardgame.github.io/hardware/#hub)** &middot; **[Exploded Tile](https://thelastboardgame.github.io/hardware/#tile)** &middot; **[5-Pin Socket Cutaway](https://thelastboardgame.github.io/hardware/#cutaway)** &middot; **[Hub PCB](https://thelastboardgame.github.io/hardware/#hub_pcb)** &middot; **[Tile T-Tab PCB](https://thelastboardgame.github.io/hardware/#tile_pcb)** &middot; **[Modular Racks](https://thelastboardgame.github.io/hardware/#holder)**

- **Project Website:** [thelastboardgame.com](https://thelastboardgame.com/)
- **Game Library (Play Online):** [play.thelastboardgame.com](https://play.thelastboardgame.com/)
- **Design Studio (Create Games):** [create.thelastboardgame.com](https://create.thelastboardgame.com/)

---

## `v3` Reference Architecture *(click any view to inspect in 3D)*

| [Tabletop Set & 16-Slot Sync Hub &rarr;](https://thelastboardgame.github.io/hardware/#hub) | [Exploded 4-Layer `63 × 63 × 3 mm` Tile &rarr;](https://thelastboardgame.github.io/hardware/#tile) |
| :---: | :---: |
| [![Sync Hub & Tiles](renders/hero_table_hub_v1.png)](https://thelastboardgame.github.io/hardware/#hub) | [![Exploded Tile](renders/tile_exploded_v1.png)](https://thelastboardgame.github.io/hardware/#tile) |

| [5-Pin Dual-Beam Edge-Socket Cutaway &rarr;](https://thelastboardgame.github.io/hardware/#cutaway) | [Routed `84 × 86 mm` Hub & Stepped T-Tab PCBs &rarr;](https://thelastboardgame.github.io/hardware/#hub_pcb) |
| :---: | :---: |
| [![Socket Cutaway](renders/slot_edge_socket_cutaway_v1.png)](https://thelastboardgame.github.io/hardware/#cutaway) | [![Routed PCBs](renders/review_01_hub_and_carrier_pcbs_v2.png)](https://thelastboardgame.github.io/hardware/#hub_pcb) |

![16-Tile Loaded Sync Hub & Modular Racks Scale Reference](renders/review_02_full_16tile_box_scale_v2.png)

### Key Engineering Highlights

1. **Battery-Free `63.0 × 63.0 × 3.0 mm` Square Tile (`52.4%` Screen Fill):**
   - Houses a `2.53"` `1:1` square 4-colour BWRY active-matrix e-paper panel (`425 × 425 px`, `237 PPI`, `45.5 × 45.5 mm` active window; Good Display `GDEF0253F16` / `GDEF0253F17`) with symmetric `8.70 mm` matte-white borders on all four sides.
   - Raw active-matrix e-paper glass includes its own Chip-on-Glass (`JD79665`) controller and framebuffer SRAM, holding its image indefinitely with **0.00 mW** static power and zero batteries inside the tiles.
   - A Z-layered `13.6 × 3.0 mm` bottom edge notch tucks underneath the glass shelf so the **entire rear face remains 100% smooth unmarked white plastic** for hidden-hand and memory games.
2. **Stepped 5-Pin Dual-Use T-Tab Tile PCB (`28.0 × 16.8 × 0.8 mm`):**
   - Four moulded internal ribs in the front bezel support the glass, allowing **20 tile carrier boards to panelize onto a single `< 100 × 100 mm` sheet**.
   - Dual-use 24-pin `0.50 mm` FPC pads (`J1`) accept plug-in ZIF `GDEF0253F17` panels (populate `J1`) or hot-bar solder-tail `GDEF0253F16` panels (leave `J1` DNP).
   - Native 3-wire 9-bit SPI (`BS1 = 3V3`) + local `RC` power-on reset + low-side `1.0 Ω` shunt `BUSY` sensing reduce the tile-to-hub edge interface to **5 pins** (`3V3, CS#, SCK, MOSI, GND`).
3. **`< 100 × 100 mm` `ESP32-C3` 16-Slot Edge-Socket Sync Hub (`84.0 × 86.0 × 1.6 mm` PCB inside `138 × 94 × 28 mm` Tray):**
   - Uses standard dual-beam vertical SMD card-edge sockets — **zero pogo pins and zero foam strips**, fitting within standard `< 100 × 100 mm` two-layer PCB fabrication dimensions.
4. **Flat-Packing Interlocking 2-Tile Player Holders (`132.0 × 24.0 × 12.5 mm`):**
   - Click end to end into 4-, 6-, 8-, or 10-tile racks and pack flat inside the hub footprint.

---

## Repository Layout

| Path | Contents |
| :--- | :--- |
| [`cad/`](cad/) | Watertight binary STLs: `tile_front_bezel_sq253_v3.stl`, `tile_backplate_sq253_v3.stl`, `storage_sync_tray_16slot_sq253_v3.stl`, `player_holder_2tile_modular_sq253_v3.stl` |
| [`pcba/tile_carrier_sq253_v3/`](pcba/tile_carrier_sq253_v3/) | 2-layer `0.8 mm` FR-4 stepped T-tab Tile Carrier Gerbers (`.zip`), `BOM`, and pick-and-place `CPL` (17 nets, DRC-verified) |
| [`pcba/hub_backplane_16slot_sq253_v3/`](pcba/hub_backplane_16slot_sq253_v3/) | 2-layer `1.6 mm` FR-4 `84 × 86 mm` `ESP32-C3` Hub Backplane Gerbers (`.zip`), `BOM`, and `CPL` (34 nets, DRC-verified) |
| [`firmware/`](firmware/) | `hub_sync_16slot_sq253_v3.ino` (`ESP32-C3` firmware) + `deal_to_hub_sq253_v3.py` (host `425 × 425` 4-colour BWRY ditherer & USB uploader) |
| [`faces/`](faces/) | Sample `425 × 425` dithered faces (`.png`) and packed `45,475`-byte `JD79665` frames (`.bin`) |
| [`models/`](models/) | Full 3D kit assembly in Blender (`.blend`), `.glb`, and `.usdz` |
| [`scripts/`](scripts/) | Parametric source generators (`build_stls.py`, `generate_jlcpcb.py`, `build_3d_viewer.py`) |
| [`docs/index.html`](docs/index.html) | Zero-dependency standalone WebGL 3D CAD & routed PCB inspector |

---

## Bench Build Quickstart

1. **Displays:** Order `16` (plus 2 spares) `2.53"` `425 × 425` 4-colour BWRY square e-paper panels (`GDEF0253F17` plug-in ZIF or `GDEF0253F16` solder-tail).
2. **PCBs (`JLCPCB` / `PCBWay`):**
   - Upload `pcba/tile_carrier_sq253_v3/gerbers_tile_carrier_sq253_v3.zip` with **`0.8 mm` PCB thickness** and ENIG or HASL finish (attach `BOM` + `CPL` for turnkey SMT).
   - Upload `pcba/hub_backplane_16slot_sq253_v3/gerbers_hub_backplane_16slot_sq253_v3.zip` with **`1.6 mm` PCB thickness** (`< 100 × 100 mm`).
3. **3D Prints:** Print `cad/*.stl` in matte white PLA or PETG (`0.16 mm` or `0.20 mm` layer height, no supports required on flat orientation).
4. **Flash & Deal:**
   - Flash `firmware/hub_sync_16slot_sq253_v3.ino` onto the Hub's `ESP32-C3-MINI-1` over USB-C.
   - Run `python3 firmware/deal_to_hub_sq253_v3.py --port <SERIAL_PORT> <face.png ...>` to dither and deal artwork to all docked tiles.

### Rebuilding From Source Scripts

```bash
# 1. Regenerate all 4 watertight v3 STL enclosures & modular dovetail racks into cad/
blender --background --factory-startup --python scripts/build_stls.py

# 2. Regenerate DRC-verified 2-layer Gerbers, Drills, BOMs, CPLs & 3D PCB JSON into pcba/
python3 scripts/generate_jlcpcb.py

# 3. Generate sample 425x425 4-colour BWRY faces & 45.5 KB JD79665 binary frames into faces/
python3 firmware/deal_to_hub_sq253_v3.py --gen-demo-faces

# 4. Rebuild the standalone WebGL 3D CAD & PCB inspector at docs/index.html
python3 scripts/build_3d_viewer.py
```

---

## License & Trademarks

- **Hardware CAD, PCBA, Firmware & Documentation:** Licensed under **[Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (`CC BY-NC-SA 4.0`)](LICENSE)** — free to inspect, 3D-print, fabricate for personal/community tables, modify, and share back under the same license.
- **Trademarks:** **"The Last Board Game"** and the Full Stop logo are trademarks of **FIFTH AXIOM, d.o.o.** See [`TRADEMARKS.md`](TRADEMARKS.md).
- **Contributing:** Pull requests and improvements are welcome! See [`CONTRIBUTING.md`](CONTRIBUTING.md).
