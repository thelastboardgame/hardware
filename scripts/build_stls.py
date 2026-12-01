"""Generate watertight 3D-printable STL meshes (in millimetres) for Prototype v3:
Hybrid Cost-Optimized Large-Screen Symmetric 1:1 Square (`63.0 x 63.0 x 3.0 mm`) 16-Tile Kit
combining v1's crisp `2.53"` `425 x 425 px` (`237 PPI`) 4-color BWRY display (`GDEF0253F16`/`F17`)
with v2's ultra-low-cost 5-pin bottom T-tab PCB, dual-beam edge-socket Hub (`84 x 86 mm`,
strictly `< 100 x 100 mm` Tier-1 PCB!), and flat-packing modular dovetail player racks.

Key Industrial Design & DFM Mechanics:
  1. Symmetric `63.0 x 63.0 x 3.0 mm` Tile (`R=4.5 mm`, `8.70 mm` equal borders, `52.4%` screen fill):
     - Centered `45.60 x 45.60 mm` window around the `45.48 x 45.48 mm` active area (`50.88 x 55.38 x 0.93 mm`
       raw glass spanning `x = -25.44..+25.44`, `y = -29.94..+25.44 mm`).
     - Z-layered bottom card-edge notch (`13.6 x 3.0 mm`, `y = -31.50..-28.50 mm`, `z = 0.00..1.47 mm`)
       tucks cleanly underneath the bottom `1.65 mm` of the glass shelf (`z = 1.52..2.45 mm`), shrinking
       the symmetric outer square from `65.0 mm` (`v1`) to `63.0 mm` while keeping a `1.35 mm` solid,
       100% unbroken upper perimeter wall around all 4 sides (`z = 1.47..3.00 mm`).
     - Four molded internal glass-backing ribs (`y = -14.0..+25.4 mm`) replace 84% of the FR-4 backer board
       so 20 stepped T-tab Tile PCBs (`28.0 x 16.8 x 0.8 mm`) still panelize onto ONE `< 100 x 100 mm` sheet.
     - Backplate (`63.0 x 63.0 x 0.65 mm`) keeps the rear face 100% smooth blank matte white (zero pogo holes).
  2. 16-Slot Zero-Foam Edge-Socket Sync Tray (`138.0 x 94.0 x 28.0 mm`):
     - Houses an `84.0 x 86.0 x 1.6 mm` (`< 100 x 100 mm`!) 2-layer `ESP32-C3` Hub PCB with 16 vertical
       dual-beam 5-pin SMD card-edge sockets at `cx = ±33.00 mm` (`col_pitch = 66.0 mm`, `row_pitch = 8.5 mm`).
     - Flanking slot guide cheeks contact only the outer `8.70 mm` plastic bezels (`|x - cx| >= 24.00 mm`),
       maintaining a `1.20 mm` protective air gap across the entire `45.60 mm` e-paper window.
  3. Modular Interlocking 2-Tile Player Holder (`132.0 x 24.0 x 12.5 mm`):
     - End-to-end dovetail tenon & mortise join segments into 4-, 6-, 8-, or 10-tile racks while packing
       flat inside the `138.0 x 94.0 mm` Hub footprint.
"""

from __future__ import annotations
import math
from pathlib import Path
import bmesh
import bpy

OUT_DIR = Path(__file__).resolve().parent.parent / "cad"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Symmetric 63.0 x 63.0 x 3.0 mm 2.53" Square Tile constants
TILE_S = 63.00
TILE_T = 3.00
R_OUT = 4.50

WIN_S = 45.60          # 45.48 mm active area -> 8.70 mm equal 4-side bezel (52.4% screen-to-body!)
R_WIN = 1.80
FRONT_LIP_T = 0.50     # z = 2.50..3.00 mm
BACKPLATE_T = 0.65     # z = 0.00..0.65 mm

# Glass pocket (GDEF0253F16/F17: 50.88 x 55.38 x 0.93 mm; top=+25.44, bottom=-29.94)
GLASS_POCKET_W = 51.70
GLASS_POCKET_Y0 = -30.15
GLASS_POCKET_Y1 = 25.85
GLASS_FLOOR_Z = 1.52   # Glass sits z = 1.52..2.45 mm (+0.05 mm PSA/tolerance to 2.50 mm front lip)

# Z-layered recessed bottom-edge notch (z_tile = 0.00..1.47 mm, tucked cleanly under z=1.52 mm glass shelf)
NOTCH_W = 13.60
NOTCH_H = 3.00         # y = -31.50..-28.50 mm


def clear_all():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def rounded_rect_prism(name: str, w: float, h: float, z0: float, z1: float, r: float, seg: int = 12) -> bpy.types.Object:
    bm = bmesh.new()
    hw, hh = w / 2 - r, h / 2 - r
    centres = [(hw, -hh), (hw, hh), (-hw, hh), (-hw, -hh)]
    pts = []
    for k, (cx, cy) in enumerate(centres):
        a0 = -math.pi / 2 + k * math.pi / 2
        for i in range(seg):
            a = a0 + (math.pi / 2) * i / seg
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    vb = [bm.verts.new((x, y, z0)) for x, y in pts]
    vt = [bm.verts.new((x, y, z1)) for x, y in pts]
    n = len(pts)
    bm.faces.new(list(reversed(vb)))
    bm.faces.new(vt)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def box_obj(name: str, cx: float, cy: float, cz: float, sx: float, sy: float, sz: float) -> bpy.types.Object:
    bm = bmesh.new()
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def profile_extrude_x(name: str, x0: float, x1: float, yz_pts: list[tuple[float, float]]) -> bpy.types.Object:
    bm = bmesh.new()
    vl = [bm.verts.new((x0, y, z)) for y, z in yz_pts]
    vr = [bm.verts.new((x1, y, z)) for y, z in yz_pts]
    n = len(yz_pts)
    bm.faces.new(list(reversed(vl)))
    bm.faces.new(vr)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vl[i], vl[j], vr[j], vr[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def profile_extrude_z(name: str, z0: float, z1: float, xy_pts: list[tuple[float, float]]) -> bpy.types.Object:
    bm = bmesh.new()
    vb = [bm.verts.new((x, y, z0)) for x, y in xy_pts]
    vt = [bm.verts.new((x, y, z1)) for x, y in xy_pts]
    n = len(xy_pts)
    bm.faces.new(list(reversed(vb)))
    bm.faces.new(vt)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vb[i], vl_next := vb[(i + 1) % n], vt[j], vt[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def apply_bool(target: bpy.types.Object, cutter: bpy.types.Object, op: str = "DIFFERENCE"):
    mod = target.modifiers.new("Bool", "BOOLEAN")
    mod.operation = op
    mod.solver = "EXACT"
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def verify_manifold(obj: bpy.types.Object) -> tuple[bool, int]:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return (non_manifold == 0, non_manifold)


def export_stl(obj: bpy.types.Object, filename: str):
    ok, nm = verify_manifold(obj)
    if not ok:
        raise RuntimeError(f"Non-manifold mesh in {filename}: {nm} non-manifold edges!")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    out_path = OUT_DIR / filename
    if hasattr(bpy.ops.wm, "stl_export"):
        bpy.ops.wm.stl_export(filepath=str(out_path), export_selected_objects=True)
    else:
        bpy.ops.export_mesh.stl(filepath=str(out_path), use_selection=True)
    print(f"Exported {filename}: {out_path.stat().st_size:,} bytes, polygons={len(obj.data.polygons)}, watertight={ok}")


def build_tile_front_bezel():
    clear_all()
    shell_h = TILE_T - BACKPLATE_T  # 2.35 mm (local z = 0.00..2.35 -> tile z = 0.65..3.00 mm)
    glass_shelf_local_z = GLASS_FLOOR_Z - BACKPLATE_T  # 0.87 mm

    bezel = rounded_rect_prism("TileFrontBezelSq253V3", TILE_S, TILE_S, 0.0, shell_h, R_OUT)

    # 1. Centered 45.60 x 45.60 mm display window
    win = rounded_rect_prism("WinCut", WIN_S, WIN_S, shell_h - FRONT_LIP_T - 0.25, shell_h + 0.5, R_WIN)
    apply_bool(bezel, win, "DIFFERENCE")

    # 2. Glass & electronics cavity (local z = -0.2..1.85 mm)
    gp_h = GLASS_POCKET_Y1 - GLASS_POCKET_Y0
    gp_cy = 0.5 * (GLASS_POCKET_Y0 + GLASS_POCKET_Y1)
    gp = rounded_rect_prism("GlassPocket", GLASS_POCKET_W, gp_h, -0.2, shell_h - FRONT_LIP_T, 1.2)
    gp.location.y = gp_cy
    apply_bool(bezel, gp, "DIFFERENCE")

    # 3. Four molded glass-backing support ribs in upper zone (y = -13.6..+25.4 mm, local z = 0.0..0.87 mm)
    # Supports the 50.88 mm wide glass directly while leaving y = -30.15..-14.20 mm open for the T-tab micro-PCB!
    rib_y0, rib_y1 = -13.60, 25.40
    for rx in (-18.60, -6.20, 6.20, 18.60):
        rib = box_obj(f"GlassRib_{rx}", rx, 0.5 * (rib_y0 + rib_y1), 0.5 * glass_shelf_local_z + 0.02,
                      3.40, rib_y1 - rib_y0, glass_shelf_local_z + 0.04)
        apply_bool(bezel, rib, "UNION")

    # 4. Z-layered bottom-edge notch (y = -31.50..-28.50 mm, local z = -0.20..0.82 mm -> tile z <= 1.47 mm):
    # Stays strictly below the z = 1.52 mm glass shelf so the upper 1.53 mm perimeter wall (y = -31.50..-30.15 mm)
    # remains 100% solid and unbroken around all 4 sides!
    notch_h_z = glass_shelf_local_z - 0.05  # 0.82 mm
    notch = box_obj("BottomNotch", 0.0, -TILE_S / 2 + NOTCH_H / 2 - 0.1, notch_h_z / 2 - 0.1,
                    NOTCH_W, NOTCH_H + 0.2, notch_h_z + 0.2)
    apply_bool(bezel, notch, "DIFFERENCE")

    export_stl(bezel, "tile_front_bezel_sq253_v3.stl")


def build_tile_backplate():
    clear_all()
    plate = rounded_rect_prism("TileBackplateSq253V3", TILE_S, TILE_S, 0.0, BACKPLATE_T, R_OUT)

    # Snap-fit perimeter registration lip into cavity
    lip = rounded_rect_prism("SnapLip", GLASS_POCKET_W - 0.40, GLASS_POCKET_Y1 - GLASS_POCKET_Y0 - 0.40,
                             BACKPLATE_T - 0.05, BACKPLATE_T + 0.42, 1.0)
    lip.location.y = 0.5 * (GLASS_POCKET_Y0 + GLASS_POCKET_Y1)
    apply_bool(plate, lip, "UNION")

    lip_inner = rounded_rect_prism("SnapInner", GLASS_POCKET_W - 2.80, GLASS_POCKET_Y1 - GLASS_POCKET_Y0 - 2.80,
                                   BACKPLATE_T + 0.01, BACKPLATE_T + 0.85, 0.6)
    lip_inner.location.y = 0.5 * (GLASS_POCKET_Y0 + GLASS_POCKET_Y1)
    apply_bool(plate, lip_inner, "DIFFERENCE")

    for rx in (-18.60, -6.20, 6.20, 18.60):
        rcut = box_obj(f"RibClear_{rx}", rx, 5.90, BACKPLATE_T + 0.32, 3.80, 40.0, 0.65)
        apply_bool(plate, rcut, "DIFFERENCE")

    # Clear bottom lip across PCB tongue exit
    tcut = box_obj("TongueLipClear", 0.0, -29.80, BACKPLATE_T + 0.32, 14.00, 3.00, 0.65)
    apply_bool(plate, tcut, "DIFFERENCE")

    # Matching bottom-edge notch (y = -31.50..-28.50 mm); rear face above y = -28.50 mm is 100% blank white!
    notch = box_obj("BackBottomNotch", 0.0, -TILE_S / 2 + NOTCH_H / 2 - 0.1, BACKPLATE_T / 2,
                    NOTCH_W, NOTCH_H + 0.2, BACKPLATE_T + 1.0)
    apply_bool(plate, notch, "DIFFERENCE")

    export_stl(plate, "tile_backplate_sq253_v3.stl")


def make_v3_slot_cutter(name: str, cx: float, slot_w: float, center_y: float,
                        leg_floor_z: float, tray_h: float) -> bpy.types.Object:
    """Loose-fit vertical slot cavity (`5.40 mm` wide across window for `>= 1.20 mm` front+rear screen air gap)
    with flared `32°` top entry funnel. Zero foam channels needed!"""
    pts = [
        (center_y - 2.70, leg_floor_z),
        (center_y + 1.90, leg_floor_z),
        (center_y + 1.90, tray_h - 1.60),
        (center_y + 2.65, tray_h),
        (center_y + 2.65, tray_h + 1.50),
        (center_y - 3.45, tray_h + 1.50),
        (center_y - 3.45, tray_h),
        (center_y - 2.70, tray_h - 1.60),
    ]
    return profile_extrude_x(name, cx - slot_w / 2, cx + slot_w / 2, pts)


def make_bezel_guide_pair(name: str, x0: float, x1: float, center_y: float,
                          leg_floor_z: float, tray_h: float, is_front: bool) -> bpy.types.Object:
    """Precision guide ribs strictly on the outer 8.70 mm plastic bezels (`|x - cx| >= 24.00 mm`, leaving
    48.0 mm centered clearance for the 45.6 mm window!) to center the 3.00 mm tile (`±1.50 mm` + `0.25 mm` slip)."""
    if is_front:
        pts = [
            (center_y - 2.85, leg_floor_z - 0.20),
            (center_y - 1.75, leg_floor_z - 0.20),
            (center_y - 1.75, tray_h - 1.90),
            (center_y - 2.85, tray_h - 0.40),
        ]
    else:
        pts = [
            (center_y + 1.75, leg_floor_z - 0.20),
            (center_y + 2.05, leg_floor_z - 0.20),
            (center_y + 2.05, tray_h - 0.40),
            (center_y + 1.75, tray_h - 1.90),
        ]
    return profile_extrude_x(name, x0, x1, pts)


def build_storage_sync_tray_16slot():
    """`138.0 x 94.0 x 28.0 mm` 16-Slot Storage & Sync Tray housing an `< 100 x 100 mm` `84.0 x 86.0 mm` Hub PCB:
      - 2 columns (`cx = ±33.00 mm`, `col_pitch = 66.00 mm`) x 8 rows (`row_pitch = 8.50 mm`).
      - Underside PCB bay (`84.6 x 86.6 mm`) keeps Hub fabrication at `$2` Tier-1 `< 100 x 100 mm` pricing!"""
    clear_all()
    cols, rows = 2, 8
    col_pitch = 66.00
    row_pitch = 8.50
    tray_w = 138.00
    tray_l = 94.00
    tray_h = 28.00

    leg_floor_z = 3.20
    socket_top_z = 6.10

    tray = rounded_rect_prism("StorageSyncTray16Sq253V3", tray_w, tray_l, 0.0, tray_h, 4.8)

    # 1. Underside recess for 84.0 x 86.0 x 1.6 mm Hub Backplane PCB
    pcb_cy = -1.50
    pcb_bay = rounded_rect_prism("PcbBay84x86", 84.60, 86.60, -0.2, 1.85, 2.0)
    pcb_bay.location.y = pcb_cy
    apply_bool(tray, pcb_bay, "DIFFERENCE")

    # 2. Front MCU / electronics component headroom cavity
    mcu_cav = rounded_rect_prism("McuHeadroom", 80.00, 15.50, 1.75, 6.20, 1.5)
    mcu_cav.location.y = -36.50
    apply_bool(tray, mcu_cav, "DIFFERENCE")

    # 3. Front USB-C cable cutout
    usb = box_obj("UsbCut", 0.0, -tray_l / 2 + 3.0, 3.20, 12.60, 10.0, 6.60)
    apply_bool(tray, usb, "DIFFERENCE")

    # 4. Side finger-grip scoops
    for sx in (-tray_w / 2, tray_w / 2):
        scoop = box_obj(f"SideScoop_{sx}", sx, 4.50, tray_h, 9.5, tray_l - 26.0, 11.0)
        apply_bool(tray, scoop, "DIFFERENCE")

    slot_w = TILE_S + 0.60  # 63.60 mm
    y_first = -23.50

    for c in range(cols):
        cx = (-0.5 + c) * col_pitch  # -33.00, +33.00
        for r in range(rows):
            cy = y_first + r * row_pitch
            slot = make_v3_slot_cutter(f"Slot_{c}_{r}", cx, slot_w, cy, leg_floor_z, tray_h)
            apply_bool(tray, slot, "DIFFERENCE")

            # Guide ribs strictly outside ±24.00 mm (leaving 48.0 mm clear window for 45.6 mm screen)
            for side_sign in (-1.0, 1.0):
                rx0, rx1 = (cx - slot_w / 2 - 0.10, cx - 24.00) if side_sign < 0 else (cx + 24.00, cx + slot_w / 2 + 0.10)
                f_rib = make_bezel_guide_pair(f"FRib_{c}_{r}_{side_sign}", rx0, rx1, cy, leg_floor_z, tray_h, True)
                apply_bool(tray, f_rib, "UNION")
                r_rib = make_bezel_guide_pair(f"RRib_{c}_{r}_{side_sign}", rx0, rx1, cy, leg_floor_z, tray_h, False)
                apply_bool(tray, r_rib, "UNION")

            sock_well = box_obj(f"SockWell_{c}_{r}", cx, cy, 0.5 * (1.75 + socket_top_z + 0.15),
                                14.40, 5.60, socket_top_z + 0.15 - 1.75)
            apply_bool(tray, sock_well, "DIFFERENCE")

    export_stl(tray, "storage_sync_tray_16slot_sq253_v3.stl")


def build_player_holder_modular():
    """Modular interlocking 2-tile segment (`132.0 x 24.0 x 12.5 mm` body + male/female dovetail):
      - Packs flat inside the `138.0 x 94.0 mm` Hub footprint!
      - `5.4 mm` front lip conceals the `3.0 mm` bottom notch while staying `3.3 mm` clear below the `8.7 mm` bezel."""
    clear_all()
    seg_w = 2 * (TILE_S + 1.50) + 3.00  # 132.00 mm
    seg_d = 24.00
    seg_h = 12.50
    rack = rounded_rect_prism("PlayerHolder2TileModSq253V3", seg_w, seg_d, 0.0, seg_h, 3.2)

    hw = seg_w / 2
    tenon_pts = [
        (hw - 0.80, -2.80),
        (hw + 4.40, -3.90),
        (hw + 4.40,  3.90),
        (hw - 0.80,  2.80),
    ]
    tenon = profile_extrude_z("DovetailMale", 0.0, 8.00, tenon_pts)
    apply_bool(rack, tenon, "UNION")

    mortise_pts = [
        (-hw - 0.40, -3.02),
        (-hw + 4.65, -4.12),
        (-hw + 4.65,  4.12),
        (-hw - 0.40,  3.02),
    ]
    mortise = profile_extrude_z("DovetailFemale", -0.20, 8.35, mortise_pts)
    apply_bool(rack, mortise, "DIFFERENCE")

    slot = box_obj("RackSlot", 2.0, 0.60, 10.00, seg_w + 12.0, 3.35, 13.50)
    slot.rotation_euler = (math.radians(10.0), 0.0, 0.0)
    apply_bool(rack, slot, "DIFFERENCE")

    export_stl(rack, "player_holder_2tile_modular_sq253_v3.stl")


if __name__ == "__main__":
    build_tile_front_bezel()
    build_tile_backplate()
    build_storage_sync_tray_16slot()
    build_player_holder_modular()
