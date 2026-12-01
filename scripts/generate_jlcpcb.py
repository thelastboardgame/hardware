"""Generate complete, 2-layer routed & DRC-verified JLCPCB/PCBWay manufacturing packages
(RS-274X Gerbers, Excellon Drills, BOM.csv, CPL.csv, plus 3D trace/component geometry JSON)
for Prototype v3 — Hybrid `63 x 63 mm` `2.53"` Square (`GDEF0253F16`/`F17`, `425 x 425 px` BWRY) Kit:

  1. tile_carrier_sq253_v3/         (28.00 x 16.80 x 0.80 mm stepped T-tab micro-PCB; 84% smaller than v1,
                                     20 tiles panelize onto ONE < 100 x 100 mm sheet! Dual-use 24-pin 0.50 mm
                                     SMT ZIF / hot-bar solder-tail J1 pads for GDEF0253F17 or GDEF0253F16,
                                     5-pin 2.00 mm card-edge tab, 3-wire 9-bit SPI [BS1=3V3], local RC POR,
                                     and single BAT54S dual Schottky JD79665 booster)
  2. hub_backplane_16slot_sq253_v3/ (84.00 x 86.00 x 1.60 mm 2-layer PCB — STILL strictly < 100 x 100 mm
                                     ESP32-C3-MINI-1-N4 native USB-C/Wi-Fi/BLE, P-FET switched 3V3_EPD rail,
                                     ADC1_CH0 1.0R shunt current-drop BUSY detector, 2x 74HC595 CS# expanders,
                                     and 16x 5-pin dual-beam vertical SMD card-edge sockets at cx = ±33.0 mm)
"""

from __future__ import annotations
import csv
import heapq
import json
import math
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "pcba"


def mm(val: float) -> int:
    return int(round(val * 1_000_000))


@dataclass
class Pad:
    layer: str
    x: float
    y: float
    w: float
    h: float
    shape: str
    net: str
    paste: bool = True
    mask: bool = True
    drill: float = 0.0


@dataclass
class Trace:
    layer: str
    x1: float
    y1: float
    x2: float
    y2: float
    w: float
    net: str


@dataclass
class Component3D:
    ref: str
    layer: str
    x: float
    y: float
    sx: float
    sy: float
    sz: float
    rot: float
    kind: str


class PCBDesign:
    def __init__(self, name: str, width: float, height: float, corner_r: float = 1.6,
                 keepouts: list[tuple[float, float, float, float]] | None = None,
                 outline_pts: list[tuple[float, float]] | None = None):
        self.name = name
        self.width = width
        self.height = height
        self.corner_r = corner_r
        self.keepouts = keepouts or []
        self.outline_pts = outline_pts
        self.pads: list[Pad] = []
        self.traces: list[Trace] = []
        self.vias: list[tuple[float, float, float, float, str]] = []
        self.comps3d: list[Component3D] = []
        self.cpl: list[list[str]] = [["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]]
        self.bom: list[list[str]] = [["Comment", "Designator", "Footprint", "LCSC Part #"]]

    def add_pad(self, layer: str, x: float, y: float, w: float, h: float, net: str,
                shape: str = "rect", paste: bool = True, mask: bool = True, drill: float = 0.0):
        self.pads.append(Pad(layer, round(x, 4), round(y, 4), round(w, 4), round(h, 4), shape, net, paste, mask, drill))

    def add_via(self, x: float, y: float, net: str, drill: float = 0.28, outer_d: float = 0.56):
        for vx, vy, _, _, vnet in self.vias:
            if vnet == net and math.hypot(vx - x, vy - y) < 0.05:
                return
        self.vias.append((round(x, 4), round(y, 4), drill, outer_d, net))
        self.add_pad("Both", x, y, outer_d, outer_d, net, shape="circle", paste=False, mask=False, drill=drill)

    def add_poly_trace(self, layer: str, pts: list[tuple[float, float]], w: float, net: str):
        clean = [pts[0]]
        for pt in pts[1:]:
            if math.hypot(pt[0] - clean[-1][0], pt[1] - clean[-1][1]) < 1e-5:
                continue
            if len(clean) >= 2:
                ax, ay = clean[-2]
                bx, by = clean[-1]
                cx, cy = pt
                if abs((bx - ax) * (cy - by) - (by - ay) * (cx - bx)) < 1e-5 and (
                    (bx - ax) * (cx - bx) + (by - ay) * (cy - by) >= 0
                ):
                    clean[-1] = pt
                    continue
            clean.append(pt)
        for (x1, y1), (x2, y2) in zip(clean, clean[1:]):
            self.traces.append(Trace(layer, round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4), round(w, 4), net))

    def add_0603(self, ref: str, layer: str, cx: float, cy: float, net1: str, net2: str,
                 vertical: bool = False, kind: str = "pass") -> tuple[tuple[float, float], tuple[float, float]]:
        dx, dy = (0.0, 0.80) if vertical else (0.80, 0.0)
        pw, ph = (0.90, 0.85) if vertical else (0.85, 0.90)
        p1, p2 = (cx - dx, cy - dy), (cx + dx, cy + dy)
        self.add_pad(layer, p1[0], p1[1], pw, ph, net1)
        self.add_pad(layer, p2[0], p2[1], pw, ph, net2)
        rot = 90 if vertical else 0
        self.cpl.append([ref, f"{cx:0.2f}mm", f"{cy:0.2f}mm", layer, str(rot)])
        sx, sy = (0.9, 1.7) if vertical else (1.7, 0.9)
        self.comps3d.append(Component3D(ref, layer, cx, cy, sx, sy, 0.75, rot, kind))
        return p1, p2

    def add_0805(self, ref: str, layer: str, cx: float, cy: float, net1: str, net2: str,
                 vertical: bool = False, kind: str = "pass") -> tuple[tuple[float, float], tuple[float, float]]:
        dx, dy = (0.0, 0.95) if vertical else (0.95, 0.0)
        pw, ph = (1.30, 1.05) if vertical else (1.05, 1.30)
        p1, p2 = (cx - dx, cy - dy), (cx + dx, cy + dy)
        self.add_pad(layer, p1[0], p1[1], pw, ph, net1)
        self.add_pad(layer, p2[0], p2[1], pw, ph, net2)
        rot = 90 if vertical else 0
        self.cpl.append([ref, f"{cx:0.2f}mm", f"{cy:0.2f}mm", layer, str(rot)])
        sx, sy = (1.3, 2.1) if vertical else (2.1, 1.3)
        self.comps3d.append(Component3D(ref, layer, cx, cy, sx, sy, 0.95, rot, kind))
        return p1, p2

    def add_sot23(self, ref: str, layer: str, cx: float, cy: float,
                  net_p1: str, net_p2: str, net_p3: str) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
        p1 = (cx - 0.95, cy - 1.00)
        p2 = (cx + 0.95, cy - 1.00)
        p3 = (cx,        cy + 1.05)
        self.add_pad(layer, p1[0], p1[1], 0.65, 0.75, net_p1)
        self.add_pad(layer, p2[0], p2[1], 0.65, 0.75, net_p2)
        self.add_pad(layer, p3[0], p3[1], 0.65, 0.75, net_p3)
        self.cpl.append([ref, f"{cx:0.2f}mm", f"{cy:0.2f}mm", layer, "0"])
        self.comps3d.append(Component3D(ref, layer, cx, cy, 2.9, 1.6, 1.0, 0, "ic"))
        return p1, p2, p3

    @staticmethod
    def _seg_dist(ax: float, ay: float, bx: float, by: float,
                  cx: float, cy: float, dx: float, dy: float) -> float:
        def pt_seg(px, py, x1, y1, x2, y2):
            vx, vy = x2 - x1, y2 - y1
            l2 = vx * vx + vy * vy
            if l2 < 1e-12:
                return math.hypot(px - x1, py - y1)
            t = max(0.0, min(1.0, ((px - x1) * vx + (py - y1) * vy) / l2))
            return math.hypot(px - (x1 + t * vx), py - (y1 + t * vy))

        def ccw(x1, y1, x2, y2, x3, y3):
            return (y3 - y1) * (x2 - x1) > (y2 - y1) * (x3 - x1)

        if (ccw(ax, ay, cx, cy, dx, dy) != ccw(bx, by, cx, cy, dx, dy) and
                ccw(ax, ay, bx, by, cx, cy) != ccw(ax, ay, bx, by, dx, dy)):
            return 0.0
        return min(
            pt_seg(ax, ay, cx, cy, dx, dy),
            pt_seg(bx, by, cx, cy, dx, dy),
            pt_seg(cx, cy, ax, ay, bx, by),
            pt_seg(dx, dy, ax, ay, bx, by),
        )

    def run_drc(self, min_clearance_mm: float = 0.14) -> dict:
        for (kxmin, kymin, kxmax, kymax) in self.keepouts:
            for t in self.traces:
                if (min(t.x1, t.x2) < kxmax and max(t.x1, t.x2) > kxmin and
                        min(t.y1, t.y2) < kymax and max(t.y1, t.y2) > kymin):
                    raise AssertionError(f"[{self.name}] Trace {t.net} on {t.layer} violates keep-out!")
            for p in self.pads:
                if kxmin < p.x < kxmax and kymin < p.y < kymax:
                    raise AssertionError(f"[{self.name}] Pad {p.net} at ({p.x},{p.y}) violates keep-out!")

        violations = []
        min_seen = 999.0
        for layer in ("Top", "Bottom"):
            caps = []
            for p in self.pads:
                active_net = f"_NC_{id(p)}" if (not p.net or p.net.startswith("NC")) else p.net
                if p.layer in (layer, "Both"):
                    if p.shape == "circle" or abs(p.w - p.h) < 1e-4:
                        caps.append((p.x, p.y, p.x, p.y, p.w / 2.0, active_net, f"Pad({p.x},{p.y})"))
                    elif p.w > p.h:
                        d = (p.w - p.h) / 2.0
                        caps.append((p.x - d, p.y, p.x + d, p.y, p.h / 2.0, active_net, f"Pad({p.x},{p.y})"))
                    else:
                        d = (p.h - p.w) / 2.0
                        caps.append((p.x, p.y - d, p.x, p.y + d, p.w / 2.0, active_net, f"Pad({p.x},{p.y})"))
            for t in self.traces:
                if t.layer == layer:
                    caps.append((t.x1, t.y1, t.x2, t.y2, t.w / 2.0, t.net, f"Trace({t.x1},{t.y1}->{t.x2},{t.y2})"))

            n = len(caps)
            for i in range(n):
                ax, ay, bx, by, r1, net1, desc1 = caps[i]
                ix0, ix1 = min(ax, bx) - r1 - 0.5, max(ax, bx) + r1 + 0.5
                iy0, iy1 = min(ay, by) - r1 - 0.5, max(ay, by) + r1 + 0.5
                for j in range(i + 1, n):
                    cx, cy, dx, dy, r2, net2, desc2 = caps[j]
                    if net1 == net2:
                        continue
                    if max(cx, dx) + r2 < ix0 or min(cx, dx) - r2 > ix1:
                        continue
                    if max(cy, dy) + r2 < iy0 or min(cy, dy) - r2 > iy1:
                        continue
                    gap = self._seg_dist(ax, ay, bx, by, cx, cy, dx, dy) - (r1 + r2)
                    if gap < min_seen:
                        min_seen = gap
                    if gap < min_clearance_mm:
                        violations.append((layer, round(gap, 3), net1, desc1, net2, desc2))

        if violations:
            preview = "\n  ".join(str(v) for v in violations[:12])
            raise AssertionError(f"[{self.name}] {len(violations)} DRC clearance violations (< {min_clearance_mm} mm):\n  {preview}")

        net_items: dict[str, list[tuple[str, float, float, float, float, float]]] = defaultdict(list)
        for p in self.pads:
            if p.net and not p.net.startswith("NC"):
                r = min(p.w, p.h) / 2.0
                dx = max(0.0, (p.w - p.h) / 2.0) if p.shape != "circle" else 0.0
                dy = max(0.0, (p.h - p.w) / 2.0) if p.shape != "circle" else 0.0
                net_items[p.net].append((p.layer, p.x - dx, p.y - dy, p.x + dx, p.y + dy, r))
        for t in self.traces:
            net_items[t.net].append((t.layer, t.x1, t.y1, t.x2, t.y2, t.w / 2.0))

        disconnected = []
        for net, items in net_items.items():
            m = len(items)
            if m <= 1:
                continue
            parent = list(range(m))

            def find(u):
                while parent[u] != u:
                    parent[u] = parent[parent[u]]
                    u = parent[u]
                return u

            for i in range(m):
                l1, ax, ay, bx, by, r1 = items[i]
                for j in range(i + 1, m):
                    l2, cx, cy, dx, dy, r2 = items[j]
                    if l1 != l2 and "Both" not in (l1, l2):
                        continue
                    if self._seg_dist(ax, ay, bx, by, cx, cy, dx, dy) <= (r1 + r2 + 0.03):
                        parent[find(i)] = find(j)
            roots = {find(i) for i in range(m)}
            if len(roots) > 1:
                rep_coords = [(items[r][0], round(items[r][1], 2), round(items[r][2], 2)) for r in roots]
                disconnected.append((net, len(roots), rep_coords))

        if disconnected:
            preview = "\n  ".join(str(d) for d in disconnected[:10])
            raise AssertionError(f"[{self.name}] {len(disconnected)} open/unconnected nets:\n  {preview}")

        return {"nets_verified": len(net_items), "min_clearance_mm": round(min_seen, 3), "traces": len(self.traces), "vias": len(self.vias)}

    def _outline_gerber(self) -> str:
        lines = [f"G04 {self.name} Board Outline GKO*", "%FSLAX46Y46*%", "%MOMM*%", "%LPD*%", "%ADD10C,0.200000*%", "D10*"]
        if self.outline_pts:
            pts = list(self.outline_pts)
        else:
            hw, hh, r = self.width / 2, self.height / 2, self.corner_r
            pts = []
            seg = 8
            centres = [(hw - r, -hh + r), (hw - r, hh - r), (-hw + r, hh - r), (-hw + r, -hh + r)]
            for k, (cx, cy) in enumerate(centres):
                a0 = -math.pi / 2 + k * math.pi / 2
                for i in range(seg + 1):
                    a = a0 + (math.pi / 2) * i / seg
                    pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        x0, y0 = pts[0]
        lines.append(f"X{mm(x0)}Y{mm(y0)}D02*")
        for x, y in pts[1:] + [pts[0]]:
            lines.append(f"X{mm(x)}Y{mm(y)}D01*")
        lines.append("M02*")
        return "\n".join(lines) + "\n"

    def _layer_gerber(self, layer: str, kind: str) -> str:
        lines = [f"G04 {self.name} {layer} {kind}*", "%FSLAX46Y46*%", "%MOMM*%", "%LPD*%"]
        ap_map: dict[tuple[str, float, float], int] = {}
        next_d = 10

        def get_ap(shape: str, w: float, h: float) -> int:
            nonlocal next_d
            key = (shape, round(w, 4), round(h, 4))
            if key not in ap_map:
                code = next_d
                next_d += 1
                ap_map[key] = code
                if shape == "circle":
                    lines.append(f"%ADD{code}C,{w:0.6f}*%")
                else:
                    lines.append(f"%ADD{code}R,{w:0.6f}X{h:0.6f}*%")
            return ap_map[key]

        body: list[str] = []
        cur_d = None
        for p in self.pads:
            in_layer = p.layer == layer or (p.layer == "Both" and kind != "paste")
            if not in_layer:
                continue
            if kind == "mask" and not p.mask:
                continue
            if kind == "paste" and not p.paste:
                continue
            grow = 0.12 if kind == "mask" else (-0.06 if kind == "paste" else 0.0)
            w = max(0.12, p.w + grow)
            h = max(0.12, p.h + grow)
            dcode = get_ap(p.shape, w, h)
            if cur_d != dcode:
                body.append(f"D{dcode}*")
                cur_d = dcode
            body.append(f"X{mm(p.x)}Y{mm(p.y)}D03*")

        if kind == "copper":
            for t in self.traces:
                if t.layer != layer:
                    continue
                dcode = get_ap("circle", t.w, t.w)
                if cur_d != dcode:
                    body.append(f"D{dcode}*")
                    cur_d = dcode
                body.append(f"X{mm(t.x1)}Y{mm(t.y1)}D02*")
                body.append(f"X{mm(t.x2)}Y{mm(t.y2)}D01*")

        body.append("M02*")
        return "\n".join(lines + body) + "\n"

    def _drill_excellon(self) -> str:
        drills_by_d: dict[float, list[tuple[float, float]]] = defaultdict(list)
        for p in self.pads:
            if p.drill > 0:
                drills_by_d[round(p.drill, 3)].append((p.x, p.y))
        lines = ["M48", "METRIC,TZ"]
        tmap = {}
        for idx, d in enumerate(sorted(drills_by_d.keys()), start=1):
            tname = f"T{idx:02d}"
            tmap[d] = tname
            lines.append(f"{tname}C{d:0.4f}")
        lines.extend(["%", "G90", "G05"])
        for d, pts in sorted(drills_by_d.items()):
            lines.append(tmap[d])
            for x, y in pts:
                lines.append(f"X{x:0.4f}Y{y:0.4f}")
        lines.append("M30")
        return "\n".join(lines) + "\n"

    def export_package(self, folder_name: str) -> dict:
        stats = self.run_drc()
        out = BASE / folder_name
        out.mkdir(parents=True, exist_ok=True)
        zip_path = out / f"gerbers_{folder_name}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("Gerber_BoardOutlineLayer.GKO", self._outline_gerber())
            zf.writestr("Gerber_TopLayer.GTL", self._layer_gerber("Top", "copper"))
            zf.writestr("Gerber_TopSolderMaskLayer.GTS", self._layer_gerber("Top", "mask"))
            zf.writestr("Gerber_TopPasteMaskLayer.GTP", self._layer_gerber("Top", "paste"))
            zf.writestr("Gerber_BottomLayer.GBL", self._layer_gerber("Bottom", "copper"))
            zf.writestr("Gerber_BottomSolderMaskLayer.GBS", self._layer_gerber("Bottom", "mask"))
            zf.writestr("Gerber_BottomPasteMaskLayer.GBP", self._layer_gerber("Bottom", "paste"))
            zf.writestr("Drill_PTH_Through.DRL", self._drill_excellon())

        with open(out / f"BOM_{folder_name}.csv", "w", newline="") as f:
            csv.writer(f).writerows(self.bom)
        with open(out / f"CPL_{folder_name}.csv", "w", newline="") as f:
            csv.writer(f).writerows(self.cpl)
        print(f"Verified & exported {folder_name}: {stats}")
        return {
            "name": self.name,
            "width": self.width,
            "height": self.height,
            "corner_r": self.corner_r,
            "keepouts": self.keepouts,
            "outline_pts": self.outline_pts,
            "pads": [p.__dict__ for p in self.pads],
            "traces": [t.__dict__ for t in self.traces],
            "vias": [{"x": x, "y": y, "drill": d, "outer": od, "net": n} for x, y, d, od, n in self.vias],
            "comps3d": [c.__dict__ for c in self.comps3d],
            "drc": stats,
        }


class GridAutorouter:
    def __init__(self, pcb: PCBDesign, step: float = 0.50, margin: float = 1.50):
        self.pcb = pcb
        self.step = step
        half_nx = int(math.floor((pcb.width / 2 - margin) / step))
        half_ny = int(math.floor((pcb.height / 2 - margin) / step))
        self.x0 = -half_nx * step
        self.y0 = -half_ny * step
        self.nx = 2 * half_nx + 1
        self.ny = 2 * half_ny + 1
        self.occ: list[list[list[set[str]]]] = [
            [[set() for _ in range(self.ny)] for _ in range(self.nx)] for _ in range(2)
        ]
        self._rasterize_initial()

    def _gx(self, x: float) -> int:
        return max(0, min(self.nx - 1, int(round((x - self.x0) / self.step))))

    def _gy(self, y: float) -> int:
        return max(0, min(self.ny - 1, int(round((y - self.y0) / self.step))))

    def _wx(self, ix: int) -> float:
        return round(self.x0 + ix * self.step, 4)

    def _wy(self, iy: int) -> float:
        return round(self.y0 + iy * self.step, 4)

    def _mark_box(self, li: int, xmin: float, ymin: float, xmax: float, ymax: float, net: str, halo: float):
        ix0 = max(0, int(math.ceil((xmin - halo - self.x0) / self.step - 1e-9)))
        ix1 = min(self.nx - 1, int(math.floor((xmax + halo - self.x0) / self.step + 1e-9)))
        iy0 = max(0, int(math.ceil((ymin - halo - self.y0) / self.step - 1e-9)))
        iy1 = min(self.ny - 1, int(math.floor((ymax + halo - self.y0) / self.step + 1e-9)))
        grid = self.occ[li]
        for ix in range(ix0, ix1 + 1):
            col = grid[ix]
            for iy in range(iy0, iy1 + 1):
                col[iy].add(net)

    def _rasterize_initial(self):
        for (kx0, ky0, kx1, ky1) in self.pcb.keepouts:
            for li in (0, 1):
                self._mark_box(li, kx0, ky0, kx1, ky1, "_KEEPOUT_", halo=0.40)
        for p in self.pcb.pads:
            net = f"_NC_{id(p)}" if (not p.net or p.net.startswith("NC")) else p.net
            layers = [0, 1] if p.layer == "Both" else ([0] if p.layer == "Top" else [1])
            for li in layers:
                self._mark_box(li, p.x - p.w / 2, p.y - p.h / 2, p.x + p.w / 2, p.y + p.h / 2, net, halo=0.26)
        for t in self.pcb.traces:
            li = 0 if t.layer == "Top" else 1
            self._mark_box(li, min(t.x1, t.x2) - t.w / 2, min(t.y1, t.y2) - t.w / 2,
                           max(t.x1, t.x2) + t.w / 2, max(t.y1, t.y2) + t.w / 2, t.net, halo=0.26)

    def _free(self, li: int, ix: int, iy: int, net: str) -> bool:
        s = self.occ[li][ix][iy]
        return len(s) == 0 or (len(s) == 1 and net in s)

    def _free_via(self, ix: int, iy: int, net: str) -> bool:
        r_cells = max(2, int(math.ceil(0.56 / self.step)))
        for li in (0, 1):
            for dx in range(-r_cells, r_cells + 1):
                nx = ix + dx
                if nx < 0 or nx >= self.nx:
                    return False
                for dy in range(-r_cells, r_cells + 1):
                    if (dx * self.step) ** 2 + (dy * self.step) ** 2 > 0.62 ** 2:
                        continue
                    ny = iy + dy
                    if ny < 0 or ny >= self.ny:
                        return False
                    s = self.occ[li][nx][ny]
                    if not (len(s) == 0 or (len(s) == 1 and net in s)):
                        return False
        return True

    def _nearest_access(self, layer: str, px: float, py: float, net: str) -> tuple[int, int, int]:
        li = 0 if layer == "Top" else 1
        gx, gy = self._gx(px), self._gy(py)
        best = None
        for rad in range(0, 10):
            for dx in range(-rad, rad + 1):
                for dy in range(-rad, rad + 1):
                    ix, iy = gx + dx, gy + dy
                    if 0 <= ix < self.nx and 0 <= iy < self.ny and self._free(li, ix, iy, net):
                        d = math.hypot(self._wx(ix) - px, self._wy(iy) - py)
                        if best is None or d < best[0]:
                            best = (d, li, ix, iy)
            if best is not None:
                return best[1], best[2], best[3]
        raise RuntimeError(f"No grid access point near ({px}, {py}) on {layer} for net {net}")

    def route(self, start_layer: str, sx: float, sy: float,
              end_layer: str, ex: float, ey: float, net: str, w: float = 0.20):
        s_layers = ("Top", "Bottom") if start_layer == "Both" else (start_layer,)
        e_layers = ("Top", "Bottom") if end_layer == "Both" else (end_layer,)
        starts = [self._nearest_access(L, sx, sy, net) for L in s_layers]
        goals = {self._nearest_access(L, ex, ey, net) for L in e_layers}
        e_rep = next(iter(goals))

        pq = []
        g_score = {}
        for st in starts:
            g_score[st] = 0.0
            heapq.heappush(pq, (abs(st[1] - e_rep[1]) + abs(st[2] - e_rep[2]), 0.0, st, 0))
        came_from: dict[tuple[int, int, int], tuple[int, int, int]] = {}

        found = None
        while pq:
            _, cost, cur, prev_dir = heapq.heappop(pq)
            if cur in goals:
                found = cur
                break
            if cost > g_score.get(cur, 1e18) + 1e-6:
                continue
            li, ix, iy = cur

            for d_idx, (dx, dy) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1)), start=1):
                nix, niy = ix + dx, iy + dy
                if not (0 <= nix < self.nx and 0 <= niy < self.ny):
                    continue
                if not self._free(li, nix, niy, net):
                    continue
                wrong_dir_pen = 0.35 if ((li == 0 and dx != 0) or (li == 1 and dy != 0)) else 0.0
                bend_pen = 0.25 if (prev_dir != 0 and prev_dir != d_idx) else 0.0
                ncost = cost + 1.0 + wrong_dir_pen + bend_pen
                nxt = (li, nix, niy)
                if ncost < g_score.get(nxt, 1e18):
                    g_score[nxt] = ncost
                    came_from[nxt] = cur
                    h = min(abs(nix - g[1]) + abs(niy - g[2]) + (3 if li != g[0] else 0) for g in goals)
                    heapq.heappush(pq, (ncost + h, ncost, nxt, d_idx))

            other_li = 1 - li
            if self._free_via(ix, iy, net):
                ncost = cost + 5.5
                nxt = (other_li, ix, iy)
                if ncost < g_score.get(nxt, 1e18):
                    g_score[nxt] = ncost
                    came_from[nxt] = cur
                    h = min(abs(ix - g[1]) + abs(iy - g[2]) + (3 if other_li != g[0] else 0) for g in goals)
                    heapq.heappush(pq, (ncost + h, ncost, nxt, 0))

        if found is None:
            raise RuntimeError(f"Autorouter failed for net {net}: ({sx},{sy},{start_layer}) -> ({ex},{ey},{end_layer})")

        path = [found]
        cur = found
        while cur not in g_score or g_score[cur] > 0.0:
            if cur not in came_from:
                break
            cur = came_from[cur]
            path.append(cur)
        path.reverse()

        def stub_pts(px, py, gx_mm, gy_mm):
            if math.hypot(px - gx_mm, py - gy_mm) < 1e-4:
                return [(px, py)]
            if abs(px - gx_mm) < 1e-4 or abs(py - gy_mm) < 1e-4:
                return [(px, py), (gx_mm, gy_mm)]
            return [(px, py), (gx_mm, py), (gx_mm, gy_mm)]

        cur_li = path[0][0]
        cur_pts = stub_pts(sx, sy, self._wx(path[0][1]), self._wy(path[0][2]))

        for node in path[1:]:
            nli, nix, niy = node
            wx, wy = self._wx(nix), self._wy(niy)
            if nli != cur_li:
                lname = "Top" if cur_li == 0 else "Bottom"
                self.pcb.add_poly_trace(lname, cur_pts, w, net)
                for (ax, ay), (bx, by) in zip(cur_pts, cur_pts[1:]):
                    self._mark_box(cur_li, min(ax, bx) - w / 2, min(ay, by) - w / 2,
                                   max(ax, bx) + w / 2, max(ay, by) + w / 2, net, halo=0.25)
                vx, vy = cur_pts[-1]
                self.pcb.add_via(vx, vy, net, drill=0.28, outer_d=0.56)
                for vli in (0, 1):
                    self._mark_box(vli, vx - 0.28, vy - 0.28, vx + 0.28, vy + 0.28, net, halo=0.25)
                cur_li = nli
                cur_pts = [(wx, wy)]
            else:
                cur_pts.append((wx, wy))

        end_stub = list(reversed(stub_pts(ex, ey, self._wx(path[-1][1]), self._wy(path[-1][2]))))
        cur_pts.extend(end_stub[1:])
        lname = "Top" if cur_li == 0 else "Bottom"
        self.pcb.add_poly_trace(lname, cur_pts, w, net)
        for (ax, ay), (bx, by) in zip(cur_pts, cur_pts[1:]):
            self._mark_box(cur_li, min(ax, bx) - w / 2, min(ay, by) - w / 2,
                           max(ax, bx) + w / 2, max(ay, by) + w / 2, net, halo=0.25)


# ==============================================================================
# 1. DUAL-USE STEPPED T-TAB TILE CARRIER PCB (28.00 x 16.80 x 0.80 mm)
#    84% smaller than v1! Supports GDEF0253F17 (plug-in ZIF J1) & GDEF0253F16 (solder-tail)!
# ==============================================================================
def build_tile_carrier_sq253_v3() -> dict:
    t_outline = [
        (-5.60, -8.40), ( 5.60, -8.40),
        ( 5.60, -5.20), (14.00, -5.20),
        (14.00,  8.40), (-14.00, 8.40),
        (-14.00, -5.20), (-5.60, -5.20),
    ]
    step_keepouts = [
        (-14.20, -8.60, -5.65, -5.15),
        (  5.65, -8.60, 14.20, -5.15),
    ]
    pcb = PCBDesign("TileCarrierSq253V3", 28.00, 16.80, corner_r=0.8,
                    keepouts=step_keepouts, outline_pts=t_outline)

    edge_nets = ["3V3", "CS#", "SCK", "MOSI", "GND"]
    edge_y = -6.85
    via_y = -4.55
    for i, net in enumerate(edge_nets):
        ex = (i - 2) * 2.00
        pcb.add_pad("Top",    ex, edge_y, 1.15, 2.50, net, paste=False, mask=True)
        pcb.add_pad("Bottom", ex, edge_y, 1.15, 2.50, net, paste=False, mask=True)
        pcb.add_via(ex, via_y, net, drill=0.28, outer_d=0.56)
        tw = 0.42 if net in ("3V3", "GND") else 0.25
        pcb.add_poly_trace("Top",    [(ex, edge_y), (ex, via_y)], tw, net)
        pcb.add_poly_trace("Bottom", [(ex, edge_y), (ex, via_y)], tw, net)

    # Dual-use 24-pin 0.50 mm pitch pads (2.15 mm long for ZIF J1 OR hot-bar solder-tail GDEF0253F16)
    # Pin 8 (BS1) = 3V3 selects JD79665 native 3-wire 9-bit SPI; Pin 11 (DC#) = GND; Pin 10 = local RC RST#
    fpc_y = -1.30
    fpc_nets = {
         1: "NC_1",    2: "GDR",     3: "RESE",    4: "VGL",     5: "VGH",     6: "NC_TSCL",
         7: "NC_TSDA", 8: "3V3",     9: "NC_BUSY",10: "RST#",   11: "GND",    12: "CS#",
        13: "SCK",    14: "MOSI",   15: "3V3",    16: "3V3",    17: "GND",    18: "VDD",
        19: "NC_VPP", 20: "VSH",    21: "PREVGH", 22: "VSL",    23: "PREVGL", 24: "VCOM",
    }
    fpc_x = {}
    for pin in range(1, 25):
        zx = (pin - 12.5) * 0.50
        fpc_x[pin] = zx
        pcb.add_pad("Top", zx, fpc_y, 0.25, 2.15, fpc_nets[pin], paste=True, mask=True)

    pcb.add_pad("Top", -7.55, fpc_y + 0.20, 1.50, 1.90, "NC_J1_L", paste=True, mask=True)
    pcb.add_pad("Top",  7.55, fpc_y + 0.20, 1.50, 1.90, "NC_J1_R", paste=True, mask=True)
    pcb.cpl.append(["J1", "0.00mm", f"{fpc_y + 0.40:0.2f}mm", "Top", "0"])
    pcb.comps3d.append(Component3D("J1", "Top", 0.00, fpc_y + 0.40, 16.2, 3.8, 1.0, 0, "zif"))

    pcb.add_poly_trace("Top", [(-2.00, via_y), (-2.00, -3.55), (fpc_x[12], -3.55), (fpc_x[12], fpc_y)], 0.16, "CS#")
    pcb.add_poly_trace("Top", [( 0.00, via_y), (fpc_x[13], -4.15), (fpc_x[13], fpc_y)], 0.16, "SCK")
    pcb.add_poly_trace("Top", [( 2.00, via_y), ( 2.00, -3.55), (fpc_x[14], -3.55), (fpc_x[14], fpc_y)], 0.16, "MOSI")

    pcb.add_poly_trace("Top", [(fpc_x[15], fpc_y), (fpc_x[16], fpc_y)], 0.18, "3V3")
    pcb.add_via(fpc_x[8], -2.95, "3V3", drill=0.25, outer_d=0.50)
    pcb.add_poly_trace("Top", [(fpc_x[8], fpc_y), (fpc_x[8], -2.95)], 0.18, "3V3")
    pcb.add_poly_trace("Bottom", [(-4.00, via_y), (-4.00, -2.95), (fpc_x[8], -2.95)], 0.30, "3V3")

    pcb.add_via(fpc_x[11],  0.45, "GND", drill=0.25, outer_d=0.50)
    pcb.add_poly_trace("Top", [(fpc_x[11], fpc_y), (fpc_x[11], 0.45)], 0.18, "GND")
    pcb.add_via(fpc_x[17], -2.95, "GND", drill=0.25, outer_d=0.50)
    pcb.add_poly_trace("Top", [(fpc_x[17], fpc_y), (fpc_x[17], -2.95)], 0.18, "GND")
    pcb.add_poly_trace("Bottom", [(4.00, via_y), (4.00, -3.95), (12.80, -3.95)], 0.32, "GND")
    pcb.add_poly_trace("Bottom", [(fpc_x[17], -2.95), (4.00, -2.95), (4.00, -3.95)], 0.28, "GND")
    pcb.add_poly_trace("Bottom", [(fpc_x[17], -2.95), (fpc_x[17], -1.20), (fpc_x[11], -1.20), (fpc_x[11], 0.45)], 0.24, "GND")

    gnd_top_y = 7.45
    pcb.add_poly_trace("Top", [(-12.80, gnd_top_y), (12.80, gnd_top_y)], 0.38, "GND")
    pcb.add_via(12.80, gnd_top_y, "GND", drill=0.28, outer_d=0.56)
    pcb.add_poly_trace("Bottom", [(12.80, -3.95), (12.80, gnd_top_y)], 0.38, "GND")

    rr_rst, rr_3v3 = pcb.add_0603("R_RST", "Bottom", -1.80, 2.60, "RST#", "3V3", vertical=True)
    cr_rst, cr_gnd = pcb.add_0603("C_RST", "Top",    -1.60, 5.35, "RST#", "GND", vertical=True)
    pcb.add_poly_trace("Top", [(cr_gnd[0], cr_gnd[1]), (cr_gnd[0], gnd_top_y)], 0.24, "GND")
    pcb.add_poly_trace("Top", [(fpc_x[10], fpc_y), (fpc_x[10], 1.35), (-1.60, 1.35), cr_rst], 0.18, "RST#")
    pcb.add_via(-1.80, 1.35, "RST#", drill=0.25, outer_d=0.50)
    pcb.add_poly_trace("Top",    [(-1.60, 1.35), (-1.80, 1.35)], 0.18, "RST#")
    pcb.add_poly_trace("Bottom", [(-1.80, 1.35), rr_rst], 0.20, "RST#")
    pcb.add_poly_trace("Bottom", [rr_3v3, (-1.80, 4.40), (-4.00, 4.40), (-4.00, -2.95)], 0.26, "3V3")

    cap_specs = [
        ("C1",  -6.80, "VGL",    4, 1.15),
        ("C2",  -4.20, "VGH",    5, 1.75),
        ("C3",   0.85, "3V3",   16, 1.25),
        ("C4",   3.10, "VDD",   18, 1.85),
        ("C5",   5.35, "VSH",   20, 2.45),
        ("C6",   7.60, "PREVGH",21, 1.85),
        ("C7",   9.95, "VSL",   22, 1.25),
        ("C8",  12.30, "VCOM",  24, 0.65),
    ]
    for ref, cx, net, pin, ry in cap_specs:
        p_sig, p_gnd = pcb.add_0603(ref, "Top", cx, 5.35, net, "GND", vertical=True)
        pcb.add_poly_trace("Top", [p_gnd, (cx, gnd_top_y)], 0.24, "GND")
        pcb.add_poly_trace("Top", [(fpc_x[pin], fpc_y), (fpc_x[pin], ry), (cx, ry), p_sig], 0.18, net)

    pcb.add_via(0.85, 3.65, "3V3", drill=0.25, outer_d=0.50)
    pcb.add_poly_trace("Top",    [(0.85, 4.55), (0.85, 3.65)], 0.20, "3V3")
    pcb.add_poly_trace("Bottom", [(0.85, 3.65), (0.85, 4.40), (-1.80, 4.40)], 0.26, "3V3")

    q_gdr, q_rese, q_sw = pcb.add_sot23("Q1", "Top", -10.80, 1.20, "GDR", "RESE", "BOOST_SW")
    r1_s, r1_g = pcb.add_0603("R1", "Top", -9.35, 5.35, "RESE", "GND", vertical=True)
    pcb.add_poly_trace("Top", [r1_g, (-9.35, gnd_top_y)], 0.24, "GND")

    l1_sw, l1_3v = pcb.add_0805("L1", "Bottom", -8.20, 4.40, "BOOST_SW", "3V3", vertical=False, kind="ind")
    pcb.add_poly_trace("Bottom", [l1_3v, (-4.00, 4.40)], 0.30, "3V3")

    d_pgl, d_pgh, d_sw = pcb.add_sot23("D1", "Bottom", 9.20, 2.20, "PREVGL", "PREVGH", "BOOST_SW")
    c9_gnd, c9_pgl = pcb.add_0603("C9", "Bottom", 4.20, -1.80, "GND", "PREVGL", vertical=False)

    pcb.add_poly_trace("Top", [(fpc_x[2], fpc_y), (fpc_x[2], -2.80)], 0.16, "GDR")
    pcb.add_poly_trace("Top", [(fpc_x[3], fpc_y), (fpc_x[3], -2.80)], 0.16, "RESE")
    pcb.add_poly_trace("Top", [(fpc_x[23], fpc_y), (fpc_x[23], -2.60)], 0.16, "PREVGL")

    t_router = GridAutorouter(pcb, step=0.20, margin=0.60)
    t_router.route("Top", fpc_x[2], -2.80, "Top", q_gdr[0], q_gdr[1], "GDR", w=0.18)
    t_router.route("Top", fpc_x[3], -2.80, "Top", q_rese[0], q_rese[1], "RESE", w=0.18)
    t_router.route("Top", q_rese[0], q_rese[1], "Top", r1_s[0], r1_s[1], "RESE", w=0.20)
    t_router.route("Top", q_sw[0], q_sw[1], "Bottom", l1_sw[0], l1_sw[1], "BOOST_SW", w=0.26)
    t_router.route("Bottom", l1_sw[0], l1_sw[1], "Bottom", d_sw[0], d_sw[1], "BOOST_SW", w=0.24)
    t_router.route("Top", 7.60, 4.55, "Bottom", d_pgh[0], d_pgh[1], "PREVGH", w=0.20)
    t_router.route("Top", fpc_x[23], -2.60, "Bottom", c9_pgl[0], c9_pgl[1], "PREVGL", w=0.18)
    t_router.route("Bottom", c9_pgl[0], c9_pgl[1], "Bottom", d_pgl[0], d_pgl[1], "PREVGL", w=0.20)
    t_router.route("Bottom", c9_gnd[0], c9_gnd[1], "Bottom", 4.00, -3.95, "GND", w=0.22)

    pcb.bom.extend([
        ["24-Pin 0.5mm Dual-Use SMT ZIF Connector (populate for F17 ZIF; DNP for F16 hot-bar)", "J1", "FPC-0.5-24P", "C2856812"],
        ["1uF 50V X5R 0603 MLCC (JD79665 Booster)", "C1,C2,C3,C4,C5,C6,C7,C8,C9", "0603", "C29966"],
        ["100nF 16V X7R 0603 MLCC (Local Power-On Reset)", "C_RST", "0603", "C14663"],
        ["10k 1% 0603 Resistor (Local Power-On Reset)", "R_RST", "0603", "C25804"],
        ["0.47R 1% 0603 Sense Resistor (RESE)", "R1", "0603", "C23186"],
        ["BAT54S Dual Series 30V Schottky Barrier Diode", "D1", "SOT-23", "C8598"],
        ["AO3400A 30V N-MOSFET (GDR)", "Q1", "SOT-23", "C20917"],
        ["47uH 0805 Multilayer Power Inductor", "L1", "0805", "C1046"],
    ])
    return pcb.export_package("tile_carrier_sq253_v3")


# ==============================================================================
# 2. SUB-100x100mm 16-SLOT EDGE-SOCKET HUB BACKPLANE (84.00 x 86.00 x 1.60 mm)
#    Drives 16x 63mm (2.53") tiles while staying inside $2 <100x100mm Tier-1 PCB!
# ==============================================================================
def build_hub_backplane_sq253_v3() -> dict:
    ant_keepout = [(-7.20, 38.00, 7.20, 43.20)]
    pcb = PCBDesign("HubBackplane16Sq253V3", 84.00, 86.00, corner_r=2.0, keepouts=ant_keepout)

    col_pitch = 66.00      # Col 0 at x = -33.00, Col 1 at x = +33.00 (matches 2x 63mm tiles + 3mm divider!)
    row_pitch = 8.50       # 8 rows at y = -22.00 + r * 8.50 (-22.00 .. +37.50)
    y0 = -22.00
    pin_order = ["3V3_EPD", "CS", "SCK", "MOSI", "GND_EPD"]

    slot_cs_vias: dict[int, tuple[float, float]] = {}
    col_bus_bottom: dict[tuple[int, str], tuple[float, float]] = {}

    for c in range(2):
        cx = (-0.5 + c) * col_pitch
        for r in range(8):
            slot = c * 8 + r
            sy = y0 + r * row_pitch
            ref = f"J_S{slot+1}"
            pcb.cpl.append([ref, f"{cx:0.2f}mm", f"{sy:0.2f}mm", "Top", "0"])
            pcb.comps3d.append(Component3D(ref, "Top", cx, sy, 13.2, 4.6, 4.2, 0, "sock"))

            for i, base_net in enumerate(pin_order):
                px = cx + (i - 2) * 2.00
                net = f"CS_{slot}" if base_net == "CS" else base_net
                pcb.add_pad("Top", px, sy - 1.85, 0.90, 1.35, net)
                pcb.add_pad("Top", px, sy + 1.85, 0.90, 1.35, net)
                pcb.add_poly_trace("Top", [(px, sy - 1.85), (px, sy + 1.85)], 0.30, net)

                if base_net in ("3V3_EPD", "SCK", "MOSI", "GND_EPD"):
                    if r > 0:
                        prev_sy = y0 + (r - 1) * row_pitch
                        tw = 0.42 if "EPD" in base_net else 0.25
                        pcb.add_poly_trace("Top", [(px, prev_sy + 1.85), (px, sy - 1.85)], tw, net)
                    if r == 0:
                        vy = sy - 3.25
                        pcb.add_via(px, vy, net, drill=0.28, outer_d=0.56)
                        pcb.add_poly_trace("Top", [(px, sy - 1.85), (px, vy)], 0.32, net)
                        col_bus_bottom[(c, net)] = (px, vy)
                else:
                    inboard_dx = 0.75 if c == 0 else -0.75
                    vy = sy + 3.00
                    vx = px + inboard_dx
                    pcb.add_via(vx, vy, net, drill=0.26, outer_d=0.52)
                    pcb.add_poly_trace("Top", [(px, sy + 1.85), (px, vy), (vx, vy)], 0.22, net)
                    slot_cs_vias[slot] = (vx, vy)

    usbc_pad_y = -35.25
    usbc_pads = [
        (-3.225, 0.60, "GND"),    (-2.450, 0.60, "VBUS"),   (-1.750, 0.30, "NC_SBU1"),
        (-1.250, 0.30, "CC2"),    (-0.750, 0.30, "USB_DP"), (-0.250, 0.30, "USB_DN"),
        ( 0.250, 0.30, "USB_DP"), ( 0.750, 0.30, "USB_DN"), ( 1.250, 0.30, "CC1"),
        ( 1.750, 0.30, "NC_SBU2"),( 2.450, 0.60, "VBUS"),   ( 3.225, 0.60, "GND"),
    ]
    for ux, uw, unet in usbc_pads:
        pcb.add_pad("Bottom", ux, usbc_pad_y, uw, 1.40, unet)
    for sx in (-4.32, 4.32):
        for sy_sh, sh, sd in ((-40.8, 1.9, 0.80), (-36.7, 1.5, 0.80)):
            pcb.add_pad("Both", sx, sy_sh, 1.10, sh, "GND", paste=False, mask=True, drill=sd)
    pcb.cpl.append(["J_USB", "0.00mm", "-39.00mm", "Bottom", "180"])
    pcb.comps3d.append(Component3D("J_USB", "Bottom", 0.00, -39.00, 8.94, 7.35, 3.16, 180, "usbc"))

    pcb.add_poly_trace("Bottom", [(-0.250, usbc_pad_y), (-0.250, -33.50), (0.750, -33.50), (0.750, usbc_pad_y)], 0.20, "USB_DN")
    pcb.add_via(-0.750, -37.00, "USB_DP", drill=0.25, outer_d=0.50)
    pcb.add_via( 0.250, -37.00, "USB_DP", drill=0.25, outer_d=0.50)
    pcb.add_poly_trace("Bottom", [(-0.750, usbc_pad_y), (-0.750, -37.00)], 0.20, "USB_DP")
    pcb.add_poly_trace("Bottom", [( 0.250, usbc_pad_y), ( 0.250, -37.00)], 0.20, "USB_DP")
    pcb.add_poly_trace("Top",    [(-0.750, -37.00), (0.250, -37.00), (1.50, -37.00)], 0.20, "USB_DP")
    pcb.add_via(1.50, -37.00, "USB_DP", drill=0.26, outer_d=0.52)

    rcc2_g, rcc2_c = pcb.add_0603("R_CC2", "Bottom", -6.50, -32.75, "GND", "CC2")
    pcb.add_poly_trace("Bottom", [(-1.250, usbc_pad_y), (-1.250, -32.75), rcc2_c], 0.20, "CC2")
    rcc1_c, rcc1_g = pcb.add_0603("R_CC1", "Bottom", +6.50, -32.75, "CC1", "GND")
    pcb.add_poly_trace("Bottom", [( 1.250, usbc_pad_y), ( 1.250, -32.75), rcc1_c], 0.20, "CC1")

    pcb.add_poly_trace("Bottom", [(-3.225, usbc_pad_y), (-3.225, -36.70), (-4.32, -36.70), (-4.32, -40.80)], 0.40, "GND")
    pcb.add_poly_trace("Bottom", [( 3.225, usbc_pad_y), ( 3.225, -36.70), ( 4.32, -36.70), ( 4.32, -40.80)], 0.40, "GND")
    pcb.add_poly_trace("Top",    [(-4.32, -40.80), (4.32, -40.80)], 0.50, "GND")

    pcb.add_via(-2.450, -38.75, "VBUS", drill=0.28, outer_d=0.56)
    pcb.add_via( 2.450, -38.75, "VBUS", drill=0.28, outer_d=0.56)
    pcb.add_poly_trace("Bottom", [(-2.450, usbc_pad_y), (-2.450, -38.75)], 0.38, "VBUS")
    pcb.add_poly_trace("Bottom", [( 2.450, usbc_pad_y), ( 2.450, -38.75)], 0.38, "VBUS")
    pcb.add_poly_trace("Top",    [(-2.450, -38.75), (2.450, -38.75)], 0.45, "VBUS")

    u2x, u2y = -15.50, -35.50
    pcb.add_pad("Bottom", u2x - 2.30, u2y - 3.10, 1.00, 1.50, "GND")
    pcb.add_pad("Bottom", u2x,        u2y - 3.10, 1.00, 1.50, "3V3")
    pcb.add_pad("Bottom", u2x + 2.30, u2y - 3.10, 1.00, 1.50, "VBUS")
    pcb.add_pad("Bottom", u2x,        u2y + 3.10, 3.30, 1.60, "3V3")
    pcb.add_poly_trace("Bottom", [(u2x, u2y - 3.10), (u2x, u2y + 3.10)], 0.60, "3V3")
    pcb.cpl.append(["U2", f"{u2x:0.2f}mm", f"{u2y:0.2f}mm", "Bottom", "0"])
    pcb.comps3d.append(Component3D("U2", "Bottom", u2x, u2y, 6.5, 3.6, 1.8, 0, "ldo"))
    cin_v, cin_g   = pcb.add_0805("C_IN",  "Bottom", -10.50, -38.50, "VBUS", "GND", vertical=True)
    cout_3, cout_g = pcb.add_0805("C_OUT", "Bottom", -21.00, -35.50, "3V3",  "GND", vertical=True)

    qp_gate, qp_3v3, qp_epd = pcb.add_sot23("Q_PWR", "Bottom", -15.50, -29.00, "EPD_PWR_EN#", "3V3", "3V3_EPD")
    rpg_g, rpg_3            = pcb.add_0603("R_PGATE", "Bottom", -15.50, -26.25, "EPD_PWR_EN#", "3V3", vertical=False)
    rsh_epd, rsh_gnd        = pcb.add_0603("R_SHUNT", "Bottom", -10.00, -29.00, "GND_EPD", "GND", vertical=True)
    cfl_is, cfl_gnd         = pcb.add_0603("C_ISNS",  "Bottom",  -7.25, -29.00, "GND_EPD", "GND", vertical=True)

    c3x, c3y = 0.00, 31.50
    pcb.cpl.append(["U1", f"{c3x:0.2f}mm", f"{c3y:0.2f}mm", "Bottom", "0"])
    pcb.comps3d.append(Component3D("U1", "Bottom", c3x, c3y + 2.2, 13.2, 16.6, 2.4, 0, "esp32"))
    pcb.add_pad("Bottom", c3x, c3y - 0.50, 4.40, 4.40, "GND")

    esp_pins: dict[str, tuple[float, float]] = {}
    bot_pads = [
        (-4.50, "GND"),
        (-3.50, "3V3"),
        (-2.50, "ESP_EN"),
        (-1.50, "GND_EPD"),
        (-0.50, "EPD_PWR_EN#"),
        ( 0.50, "USB_DN"),
        ( 1.50, "USB_DP"),
        ( 2.50, "SR_CLK"),
        ( 3.50, "SR_LATCH"),
        ( 4.50, "SR_DATA"),
    ]
    for dx, net in bot_pads:
        px, py = c3x + dx, c3y - 5.50
        pcb.add_pad("Bottom", px, py, 0.56, 1.30, net)
        pcb.add_poly_trace("Bottom", [(px, py), (px, py - 1.50)], 0.20, net)
        esp_pins[net] = (px, py - 1.50)

    right_pads = [
        (-3.00, "SCK"),
        (-1.50, "MOSI"),
        ( 0.00, "ESP_BOOT"),
        ( 1.50, "GND_C3B"),
    ]
    for dy, key in right_pads:
        net = "GND" if key == "GND_C3B" else key
        px, py = c3x + 6.00, c3y + dy
        pcb.add_pad("Bottom", px, py, 1.30, 0.56, net)
        pcb.add_poly_trace("Bottom", [(px, py), (px + 1.50, py)], 0.20, net)
        esp_pins[key] = (px + 1.50, py)

    cesp_3, cesp_g = pcb.add_0805("C_ESP", "Bottom", -10.50, 31.50, "3V3", "GND", vertical=True)
    ren_3, ren_e   = pcb.add_0603("R_EN",  "Bottom", -10.50, 27.00, "3V3", "ESP_EN", vertical=False)
    cen_e, cen_g   = pcb.add_0603("C_EN",  "Bottom", -10.50, 24.00, "ESP_EN", "GND", vertical=False)

    pcb.add_pad("Bottom", -14.50, 36.50, 1.15, 1.50, "GND")
    pcb.add_pad("Bottom", -10.50, 36.50, 1.15, 1.50, "ESP_EN")
    pcb.cpl.append(["SW_RST", "-12.50mm", "36.50mm", "Bottom", "0"])
    pcb.comps3d.append(Component3D("SW_RST", "Bottom", -12.50, 36.50, 4.2, 3.2, 1.8, 0, "btn"))

    pcb.add_pad("Bottom", 10.50, 36.50, 1.15, 1.50, "ESP_BOOT")
    pcb.add_pad("Bottom", 14.50, 36.50, 1.15, 1.50, "GND")
    pcb.cpl.append(["SW_BOOT", "12.50mm", "36.50mm", "Bottom", "0"])
    pcb.comps3d.append(Component3D("SW_BOOT", "Bottom", 12.50, 36.50, 4.2, 3.2, 1.8, 0, "btn"))

    def add_soic16_spine(ref: str, cx: float, cy: float, pin_nets: dict[int, str]) -> dict[int, tuple[float, float]]:
        coords = {}
        for i in range(8):
            p1 = i + 1
            py1 = cy + (3.5 - i) * 1.27
            n1 = pin_nets[p1]
            pcb.add_pad("Bottom", cx + 2.54, py1, 1.40, 0.55, n1)
            vx_off = 4.00 if (i % 2 == 0) else 5.25
            if not n1.startswith("NC"):
                pcb.add_poly_trace("Bottom", [(cx + 2.54, py1), (cx + vx_off, py1)], 0.20, n1)
                pcb.add_via(cx + vx_off, py1, n1, drill=0.26, outer_d=0.52)
                coords[p1] = (cx + vx_off, py1)
            p2 = 16 - i
            n2 = pin_nets[p2]
            pcb.add_pad("Bottom", cx - 2.54, py1, 1.40, 0.55, n2)
            if not n2.startswith("NC"):
                pcb.add_poly_trace("Bottom", [(cx - 2.54, py1), (cx - vx_off, py1)], 0.20, n2)
                pcb.add_via(cx - vx_off, py1, n2, drill=0.26, outer_d=0.52)
                coords[p2] = (cx - vx_off, py1)
        pcb.cpl.append([ref, f"{cx:0.2f}mm", f"{cy:0.2f}mm", "Bottom", "180"])
        pcb.comps3d.append(Component3D(ref, "Bottom", cx, cy, 4.0, 10.0, 1.5, 180, "ic"))
        return coords

    u3 = add_soic16_spine("U3", 0.00, -13.50, {
        1: "CS_1", 2: "CS_2", 3: "CS_3", 4: "CS_4", 5: "CS_5", 6: "CS_6", 7: "CS_7", 8: "GND",
        9: "SR_CASCADE", 10: "3V3", 11: "SR_CLK", 12: "SR_LATCH", 13: "GND", 14: "SR_DATA", 15: "CS_0", 16: "3V3",
    })
    u4 = add_soic16_spine("U4", 0.00, +6.50, {
        1: "CS_9", 2: "CS_10", 3: "CS_11", 4: "CS_12", 5: "CS_13", 6: "CS_14", 7: "CS_15", 8: "GND",
        9: "NC_U4Q7S", 10: "3V3", 11: "SR_CLK", 12: "SR_LATCH", 13: "GND", 14: "SR_CASCADE", 15: "CS_8", 16: "3V3",
    })

    router = GridAutorouter(pcb, step=0.25, margin=1.00)

    router.route("Bottom", 0.750, -33.50, "Bottom", esp_pins["USB_DN"][0], esp_pins["USB_DN"][1], "USB_DN", w=0.20)
    router.route("Top",    1.500, -37.00, "Bottom", esp_pins["USB_DP"][0], esp_pins["USB_DP"][1], "USB_DP", w=0.20)
    router.route("Top",   -2.450, -38.75, "Bottom", cin_v[0], cin_v[1], "VBUS", w=0.35)
    router.route("Bottom", cin_v[0], cin_v[1], "Bottom", u2x + 2.30, u2y - 3.10, "VBUS", w=0.38)

    router.route("Bottom", -4.32, -36.70, "Bottom", rcc2_g[0], rcc2_g[1], "GND", w=0.30)
    router.route("Bottom",  4.32, -36.70, "Bottom", rcc1_g[0], rcc1_g[1], "GND", w=0.30)
    router.route("Bottom", -4.32, -36.70, "Bottom", cin_g[0], cin_g[1], "GND", w=0.35)
    router.route("Bottom", cin_g[0], cin_g[1], "Bottom", u2x - 2.30, u2y - 3.10, "GND", w=0.35)
    router.route("Bottom", u2x - 2.30, u2y - 3.10, "Bottom", cout_g[0], cout_g[1], "GND", w=0.35)
    router.route("Bottom", cin_g[0], cin_g[1], "Bottom", rsh_gnd[0], rsh_gnd[1], "GND", w=0.35)
    router.route("Bottom", rsh_gnd[0], rsh_gnd[1], "Bottom", cfl_gnd[0], cfl_gnd[1], "GND", w=0.30)
    router.route("Bottom", cfl_gnd[0], cfl_gnd[1], "Both", u3[8][0], u3[8][1], "GND", w=0.28)
    router.route("Both",   u3[8][0], u3[8][1], "Both", u4[8][0], u4[8][1], "GND", w=0.28)
    router.route("Both",   u4[8][0], u4[8][1], "Bottom", cen_g[0], cen_g[1], "GND", w=0.28)
    router.route("Bottom", cen_g[0], cen_g[1], "Bottom", cesp_g[0], cesp_g[1], "GND", w=0.30)
    router.route("Bottom", cesp_g[0], cesp_g[1], "Bottom", -14.50, 36.50, "GND", w=0.28)
    router.route("Bottom", cesp_g[0], cesp_g[1], "Bottom", esp_pins["GND"][0], esp_pins["GND"][1], "GND", w=0.30)
    router.route("Bottom", esp_pins["GND"][0], esp_pins["GND"][1], "Bottom", c3x, c3y - 0.50, "GND", w=0.30)
    router.route("Bottom", c3x, c3y - 0.50, "Bottom", esp_pins["GND_C3B"][0], esp_pins["GND_C3B"][1], "GND", w=0.28)
    router.route("Bottom", esp_pins["GND_C3B"][0], esp_pins["GND_C3B"][1], "Bottom", 14.50, 36.50, "GND", w=0.28)

    router.route("Bottom", u2x, u2y + 3.10, "Bottom", cout_3[0], cout_3[1], "3V3", w=0.38)
    router.route("Bottom", u2x, u2y + 3.10, "Bottom", qp_3v3[0], qp_3v3[1], "3V3", w=0.38)
    router.route("Bottom", qp_3v3[0], qp_3v3[1], "Bottom", rpg_3[0], rpg_3[1], "3V3", w=0.26)
    router.route("Bottom", qp_3v3[0], qp_3v3[1], "Both", u3[16][0], u3[16][1], "3V3", w=0.30)
    router.route("Both",   u3[16][0], u3[16][1], "Both", u4[16][0], u4[16][1], "3V3", w=0.30)
    router.route("Both",   u4[16][0], u4[16][1], "Bottom", ren_3[0], ren_3[1], "3V3", w=0.30)
    router.route("Bottom", ren_3[0], ren_3[1], "Bottom", cesp_3[0], cesp_3[1], "3V3", w=0.30)
    router.route("Bottom", cesp_3[0], cesp_3[1], "Bottom", esp_pins["3V3"][0], esp_pins["3V3"][1], "3V3", w=0.32)

    router.route("Bottom", esp_pins["ESP_EN"][0], esp_pins["ESP_EN"][1], "Bottom", ren_e[0], ren_e[1], "ESP_EN", w=0.20)
    router.route("Bottom", ren_e[0], ren_e[1], "Bottom", cen_e[0], cen_e[1], "ESP_EN", w=0.20)
    router.route("Bottom", ren_e[0], ren_e[1], "Bottom", -10.50, 36.50, "ESP_EN", w=0.20)
    router.route("Bottom", esp_pins["ESP_BOOT"][0], esp_pins["ESP_BOOT"][1], "Bottom", 10.50, 36.50, "ESP_BOOT", w=0.20)

    router.route("Bottom", qp_gate[0], qp_gate[1], "Bottom", rpg_g[0], rpg_g[1], "EPD_PWR_EN#", w=0.20)
    router.route("Bottom", qp_gate[0], qp_gate[1], "Bottom", esp_pins["EPD_PWR_EN#"][0], esp_pins["EPD_PWR_EN#"][1], "EPD_PWR_EN#", w=0.20)

    router.route("Bottom", rsh_epd[0], rsh_epd[1], "Bottom", cfl_is[0], cfl_is[1], "GND_EPD", w=0.30)
    router.route("Bottom", cfl_is[0], cfl_is[1], "Bottom", esp_pins["GND_EPD"][0], esp_pins["GND_EPD"][1], "GND_EPD", w=0.22)

    for bnet in ("3V3_EPD", "GND_EPD", "SCK", "MOSI"):
        p0 = col_bus_bottom[(0, bnet)]
        p1 = col_bus_bottom[(1, bnet)]
        tw = 0.35 if "EPD" in bnet else 0.22
        router.route("Both", p0[0], p0[1], "Both", p1[0], p1[1], bnet, w=tw)

    router.route("Bottom", qp_epd[0], qp_epd[1], "Both", col_bus_bottom[(0, "3V3_EPD")][0], col_bus_bottom[(0, "3V3_EPD")][1], "3V3_EPD", w=0.36)
    router.route("Bottom", rsh_epd[0], rsh_epd[1], "Both", col_bus_bottom[(0, "GND_EPD")][0], col_bus_bottom[(0, "GND_EPD")][1], "GND_EPD", w=0.36)
    router.route("Bottom", esp_pins["SCK"][0],  esp_pins["SCK"][1],  "Both", col_bus_bottom[(1, "SCK")][0],  col_bus_bottom[(1, "SCK")][1],  "SCK",  w=0.22)
    router.route("Bottom", esp_pins["MOSI"][0], esp_pins["MOSI"][1], "Both", col_bus_bottom[(1, "MOSI")][0], col_bus_bottom[(1, "MOSI")][1], "MOSI", w=0.22)

    for ic in (u3, u4):
        router.route("Both", ic[16][0], ic[16][1], "Both", ic[10][0], ic[10][1], "3V3", w=0.24)
        router.route("Both", ic[8][0],  ic[8][1],  "Both", ic[13][0], ic[13][1], "GND", w=0.24)

    router.route("Bottom", esp_pins["SR_CLK"][0],   esp_pins["SR_CLK"][1],   "Both", u4[11][0], u4[11][1], "SR_CLK", w=0.20)
    router.route("Both",   u4[11][0], u4[11][1],    "Both", u3[11][0], u3[11][1], "SR_CLK", w=0.20)
    router.route("Bottom", esp_pins["SR_LATCH"][0], esp_pins["SR_LATCH"][1], "Both", u4[12][0], u4[12][1], "SR_LATCH", w=0.20)
    router.route("Both",   u4[12][0], u4[12][1],    "Both", u3[12][0], u3[12][1], "SR_LATCH", w=0.20)
    router.route("Bottom", esp_pins["SR_DATA"][0],  esp_pins["SR_DATA"][1],  "Both", u3[14][0], u3[14][1], "SR_DATA", w=0.20)
    router.route("Both",   u3[9][0],  u3[9][1],     "Both", u4[14][0], u4[14][1], "SR_CASCADE", w=0.20)

    u3_cs = {0: u3[15], 1: u3[1], 2: u3[2], 3: u3[3], 4: u3[4], 5: u3[5], 6: u3[6], 7: u3[7]}
    u4_cs = {8: u4[15], 9: u4[1], 10: u4[2], 11: u4[3], 12: u4[4], 13: u4[5], 14: u4[6], 15: u4[7]}
    for slot in range(16):
        src = u3_cs[slot] if slot < 8 else u4_cs[slot]
        dst = slot_cs_vias[slot]
        router.route("Both", src[0], src[1], "Both", dst[0], dst[1], f"CS_{slot}", w=0.20)

    pcb.bom.extend([
        ["ESP32-C3-MINI-1-N4 Wi-Fi/BLE5/Native-USB MCU", "U1", "ESP32-C3-MINI-1", "C2838502"],
        ["USB Type-C 16-Pin SMD Receptacle (HRO TYPE-C-31-M-12)", "J_USB", "USB-C-SMD-16P", "C165948"],
        ["AMS1117-3.3 1A LDO Regulator", "U2", "SOT-223", "C6186"],
        ["AO3401A 30V P-Channel MOSFET (Switched 3V3_EPD Reset/Sleep)", "Q_PWR", "SOT-23", "C15127"],
        ["74HC595D 8-Bit Shift Register (16x CS#)", "U3,U4", "SOIC-16", "C5947"],
        ["5-Pos 2.00mm Dual-Beam Vertical SMD Card-Edge Socket", "J_S1..J_S16 (16 pcs)", "CONN-EDGE-5P-2.0-SMD", "C2906241"],
        ["3x4x1.8mm SMD Tactile Pushbutton (BOOT, RESET)", "SW_BOOT,SW_RST", "SW-SMD-3x4", "C318884"],
        ["1.0R 1% 0603 Current-Sense Shunt Resistor (ADC BUSY Detect)", "R_SHUNT", "0603", "C25087"],
        ["5.1k 1% 0603 Resistor (USB-C CC1/CC2)", "R_CC1,R_CC2", "0603", "C23186"],
        ["10k 1% 0603 Pull-Up Resistor (EN, Q_PWR Gate)", "R_EN,R_PGATE", "0603", "C25804"],
        ["100nF 16V 0603 Filter Capacitor (ISENSE)", "C_ISNS", "0603", "C14663"],
        ["1uF 16V 0603 Capacitor (EN Auto-Reset RC)", "C_EN", "0603", "C15849"],
        ["10uF 16V 0805 Decoupling Capacitor", "C_IN,C_OUT,C_ESP", "0805", "C15850"],
    ])
    return pcb.export_package("hub_backplane_16slot_sq253_v3")


if __name__ == "__main__":
    tile_geom = build_tile_carrier_sq253_v3()
    hub_geom = build_hub_backplane_sq253_v3()
    geom_out = BASE / "pcba_3d_geometry.json"
    with open(geom_out, "w") as f:
        json.dump({"tile_carrier": tile_geom, "hub_backplane": hub_geom}, f)
    print(f"Wrote 3D PCB geometry -> {geom_out} ({geom_out.stat().st_size:,} bytes)")
