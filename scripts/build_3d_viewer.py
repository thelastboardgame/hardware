"""Build standalone WebGL viewer/interactive_3d_cad_viewer.html for Prototype v3:
  1. Exact binary STL meshes in cad/*.stl (63x63x3.0mm 2.53" tile with 4 molded glass-backing ribs &
     Z-layered bottom notch, 100% blank white backplate, 138x94x28mm 16-slot zero-foam tray,
     and snap-together dovetail 2-tile modular player racks)
  2. Exact routed 2-layer PCB copper traces, pads, vias, keep-outs & 3D SMD components from
     pcba/pcba_3d_geometry.json (28x16.8mm Dual-Use T-tab Tile PCB + 84x86mm <100x100mm ESP32-C3 Hub PCB)!
"""

from __future__ import annotations
import base64
import json
from pathlib import Path

PROTO = Path(__file__).resolve().parent.parent
CAD_DIR = PROTO / "cad"
PCBA_JSON = PROTO / "pcba" / "pcba_3d_geometry.json"
OUT_HTML = PROTO / "docs" / "index.html"
OUT_HTML.parent.mkdir(parents=True, exist_ok=True)


def b64_stl(filename: str) -> str:
    return base64.b64encode((CAD_DIR / filename).read_bytes()).decode("ascii")


def main():
    stls = {
        "bezel": b64_stl("tile_front_bezel_sq253_v3.stl"),
        "back":  b64_stl("tile_backplate_sq253_v3.stl"),
        "tray":  b64_stl("storage_sync_tray_16slot_sq253_v3.stl"),
        "rack":  b64_stl("player_holder_2tile_modular_sq253_v3.stl"),
    }
    pcba = json.loads(PCBA_JSON.read_text())

    def round_pcb(d: dict) -> dict:
        return {
            "w": d["width"], "h": d["height"], "r": d["corner_r"],
            "ko": d["keepouts"],
            "opt": d.get("outline_pts"),
            "drc": d["drc"],
            "pads": [[p["layer"][0], round(p["x"], 2), round(p["y"], 2), round(p["w"], 2), round(p["h"], 2),
                      1 if p["shape"] == "circle" else 0, round(p["drill"], 2)] for p in d["pads"]],
            "tr": [[t["layer"][0], round(t["x1"], 2), round(t["y1"], 2), round(t["x2"], 2), round(t["y2"], 2),
                    round(t["w"], 2)] for t in d["traces"]],
            "cm": [[c["ref"], c["layer"][0], round(c["x"], 2), round(c["y"], 2),
                    round(c["sx"], 2), round(c["sy"], 2), round(c["sz"], 2), c["kind"]] for c in d["comps3d"]],
        }

    pcb_compact = {
        "tile": round_pcb(pcba["tile_carrier"]),
        "hub":  round_pcb(pcba["hub_backplane"]),
    }

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>The Last Board Game · v3 Open Hardware 3D CAD &amp; PCB Inspector</title>
  <style>
    :root {{
      --bg: #f6f3ec; --card: #ffffff; --border: rgba(27, 29, 60, 0.14);
      --fg: #1b1d3c; --muted: #5b5e7a; --primary: #f0642b;
      --primary-fg: #ffffff; --secondary: #ece8df; --secondary-fg: #1b1d3c;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; padding: 16px; background: var(--bg); color: var(--fg); font: 14px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; -webkit-font-smoothing: antialiased; user-select: none; }}
    .shell {{ max-width: 1160px; margin: 0 auto; display: grid; gap: 12px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 12px 14px; box-shadow: 0 10px 26px -18px rgba(10, 26, 74, 0.35); }}
    .top-row {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }}
    .title-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }}
    .back-link {{ display: inline-flex; align-items: center; gap: 5px; font-size: 12px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; text-decoration: none; color: var(--primary); padding: 5px 10px; border-radius: 999px; background: rgba(240, 100, 43, 0.1); }}
    .back-link:hover {{ background: rgba(240, 100, 43, 0.18); }}
    .title {{ font-size: 15px; font-weight: 700; }}
    .sub {{ font-size: 12px; color: var(--muted); margin-top: 2px; }}
    .modes {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    button {{ font: inherit; font-size: 12px; font-weight: 600; border: 0; border-radius: 8px; padding: 7px 11px; cursor: pointer; transition: background 0.15s, color 0.15s; }}
    .mode-btn {{ background: var(--secondary); color: var(--secondary-fg); }}
    .mode-btn.active {{ background: var(--primary); color: var(--primary-fg); }}
    .controls {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; align-items: center; font-size: 12px; }}
    .ctrl {{ display: flex; flex-direction: column; gap: 5px; }}
    .ctrl-head {{ display: flex; justify-content: space-between; color: var(--muted); font-weight: 600; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-variant-numeric: tabular-nums; color: var(--fg); }}
    input[type="range"] {{ width: 100%; accent-color: var(--primary); cursor: pointer; }}
    .checks {{ display: flex; flex-wrap: wrap; align-items: center; gap: 14px; }}
    .checks label {{ display: inline-flex; align-items: center; gap: 6px; cursor: pointer; font-weight: 500; }}
    .checks input {{ accent-color: var(--primary); }}
    .stage {{ position: relative; padding: 0; overflow: hidden; }}
    #glCanvas {{ width: 100%; height: min(68vh, 560px); display: block; cursor: grab; touch-action: none; }}
    #glCanvas:active {{ cursor: grabbing; }}
    .legend {{ position: absolute; left: 12px; bottom: 12px; background: rgba(246, 243, 236, 0.92); backdrop-filter: blur(8px); border: 1px solid var(--border); border-radius: 10px; padding: 8px 12px; font-size: 11.5px; pointer-events: none; max-width: calc(100% - 24px); }}
    .legend-title {{ font-weight: 600; margin-bottom: 4px; }}
    .legend-items {{ display: flex; flex-wrap: wrap; gap: 10px; color: var(--muted); }}
    .swatch {{ display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }}
    .cam-btns {{ position: absolute; top: 12px; right: 12px; display: flex; flex-wrap: wrap; gap: 6px; }}
    .cam-btns button {{ background: rgba(246, 243, 236, 0.92); border: 1px solid var(--border); color: var(--fg); padding: 6px 10px; }}
    .cam-btns button:hover {{ background: var(--secondary); }}
  </style>
</head>
<body>
  <div class="shell">
    <div class="card top-row">
      <div>
        <div class="title-row">
          <a class="back-link" href="https://github.com/thelastboardgame/hardware">&larr; GitHub Repo</a>
          <span class="title">Open Hardware v3 3D Inspector — 63&times;63 mm Battery-Free Tile (45.5 mm 4-Colour E-Paper) + ESP32-C3 Edge-Socket Hub</span>
        </div>
        <div class="sub">8.7 mm equal borders &middot; Zero batteries &middot; Zero pogos &middot; Stepped 5-pin T-tab Tile PCB &middot; &lt;100&times;100 mm Hub PCB (84&times;86 mm) &middot; CC BY-NC-SA 4.0</div>
      </div>
      <div class="modes">
        <button data-mode="hub" class="mode-btn active">1. 16-Slot Edge-Socket Hub</button>
        <button data-mode="hub_pcb" class="mode-btn">2. Hub PCB (34 Nets, 84&times;86 mm)</button>
        <button data-mode="tile_pcb" class="mode-btn">3. Tile T-Tab PCB (17 Nets)</button>
        <button data-mode="tile" class="mode-btn">4. Tile Exploded (4 Ribs + T-Tab)</button>
        <button data-mode="holder" class="mode-btn">5. Modular Dovetail Racks</button>
      </div>
    </div>

    <div class="card controls">
      <label class="ctrl">
        <div class="ctrl-head">
          <span id="actionLabel">Tile Insertion Height</span>
          <span id="actionVal" class="mono">Docked (0.0 mm)</span>
        </div>
        <input id="actionSlider" type="range" min="0" max="100" value="0" />
      </label>

      <label class="ctrl">
        <div class="ctrl-head">
          <span>X Cross-Section Slicer</span>
          <span id="clipVal" class="mono">Off (Full Model)</span>
        </div>
        <input id="clipSlider" type="range" min="-75" max="75" value="75" />
      </label>

      <div class="checks">
        <label><input type="checkbox" id="chkShell" checked /><span>STL Shells</span></label>
        <label><input type="checkbox" id="chkTraces" checked /><span>Copper Traces</span></label>
        <label><input type="checkbox" id="chkPCB" checked /><span>PCBs &amp; Sockets</span></label>
      </div>
    </div>

    <div class="card stage">
      <canvas id="glCanvas" width="1040" height="560"></canvas>
      <div class="legend">
        <div class="legend-title">Watertight STL + DRC-Verified 2-Layer Gerber Geometry (1 unit = 1.00 mm &middot; Drag to orbit, scroll/pinch to zoom)</div>
        <div class="legend-items">
          <span><i class="swatch" style="background:#EAE8E3;border:1px solid #999"></i>Matte White Shell</span>
          <span><i class="swatch" style="background:#D96B27"></i>Top Copper (GTL)</span>
          <span><i class="swatch" style="background:#2E86C1"></i>Bottom Copper (GBL)</span>
          <span><i class="swatch" style="background:#E5B54F"></i>5-Pin Edge Tab &amp; Dual-Beam Contacts</span>
        </div>
      </div>
      <div class="cam-btns">
        <button id="btnFlipView">Flip Top / Underside</button>
        <button id="btnCutPreset">5-Pin Edge Socket Cutaway</button>
        <button id="btnResetCam">Reset Camera</button>
      </div>
    </div>
  </div>

  <script>
    const STL_B64 = {json.dumps(stls)};
    const PCB_DATA = {json.dumps(pcb_compact)};

    function parseBinarySTL(b64) {{
      const bin = atob(b64);
      const buf = new ArrayBuffer(bin.length);
      const u8 = new Uint8Array(buf);
      for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
      const dv = new DataView(buf);
      const nTri = dv.getUint32(80, true);
      const verts = new Float32Array(nTri * 9);
      let off = 84;
      for (let i = 0; i < nTri; i++) {{
        off += 12;
        for (let k = 0; k < 9; k++) {{ verts[i * 9 + k] = dv.getFloat32(off, true); off += 4; }}
        off += 2;
      }}
      return verts;
    }}

    const STL_MESHES = {{
      bezel: parseBinarySTL(STL_B64.bezel),
      back:  parseBinarySTL(STL_B64.back),
      tray:  parseBinarySTL(STL_B64.tray),
      rack:  parseBinarySTL(STL_B64.rack),
    }};

    const canvas = document.getElementById('glCanvas');
    const gl = canvas.getContext('webgl', {{ antialias: true, alpha: false }});
    gl.getExtension('OES_element_index_uint');

    const VS = `
      attribute vec3 aPos, aNorm, aCol;
      uniform mat4 uProj, uView;
      varying vec3 vNorm, vCol, vWorld;
      void main() {{
        vNorm = aNorm; vCol = aCol; vWorld = aPos;
        gl_Position = uProj * uView * vec4(aPos, 1.0);
      }}
    `;
    const FS = `
      precision mediump float;
      varying vec3 vNorm, vCol, vWorld;
      uniform float uClipX;
      void main() {{
        if (vWorld.x < uClipX) discard;
        vec3 n = normalize(vNorm);
        if (!gl_FrontFacing) n = -n;
        vec3 l1 = normalize(vec3(-0.42, 0.78, 0.52));
        vec3 l2 = normalize(vec3(0.55, -0.45, -0.50));
        float diff = max(dot(n, l1), 0.0) * 0.66 + max(dot(n, l2), 0.0) * 0.24 + 0.30;
        gl_FragColor = vec4(vCol * diff, 1.0);
      }}
    `;
    function compile(type, src) {{
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s;
    }}
    const prog = gl.createProgram();
    gl.attachShader(prog, compile(gl.VERTEX_SHADER, VS));
    gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(prog); gl.useProgram(prog);

    const locPos = gl.getAttribLocation(prog, 'aPos');
    const locNorm = gl.getAttribLocation(prog, 'aNorm');
    const locCol = gl.getAttribLocation(prog, 'aCol');
    const uProj = gl.getUniformLocation(prog, 'uProj');
    const uView = gl.getUniformLocation(prog, 'uView');
    const uClipX = gl.getUniformLocation(prog, 'uClipX');

    const vboPos = gl.createBuffer(), vboNorm = gl.createBuffer(), vboCol = gl.createBuffer();

    class MeshBuilder {{
      constructor() {{ this.pos = []; this.norm = []; this.col = []; }}
      tri(ax,ay,az, bx,by,bz, cx,cy,cz, r,g,b) {{
        const ux=bx-ax, uy=by-ay, uz=bz-az, vx=cx-ax, vy=cy-ay, vz=cz-az;
        let nx=uy*vz-uz*vy, ny=uz*vx-ux*vz, nz=ux*vy-uy*vx;
        const len = Math.hypot(nx,ny,nz) || 1;
        nx/=len; ny/=len; nz/=len;
        this.pos.push(ax,ay,az, bx,by,bz, cx,cy,cz);
        for(let i=0;i<3;i++){{ this.norm.push(nx,ny,nz); this.col.push(r,g,b); }}
      }}
      addSTL(verts, col, mapFn) {{
        for (let i = 0; i < verts.length; i += 9) {{
          const p0 = mapFn(verts[i], verts[i+1], verts[i+2]);
          const p1 = mapFn(verts[i+3], verts[i+4], verts[i+5]);
          const p2 = mapFn(verts[i+6], verts[i+7], verts[i+8]);
          this.tri(p0[0],p0[1],p0[2], p1[0],p1[1],p1[2], p2[0],p2[1],p2[2], col[0],col[1],col[2]);
        }}
      }}
      quad(p0,p1,p2,p3, c) {{
        this.tri(p0[0],p0[1],p0[2], p1[0],p1[1],p1[2], p2[0],p2[1],p2[2], c[0],c[1],c[2]);
        this.tri(p0[0],p0[1],p0[2], p2[0],p2[1],p2[2], p3[0],p3[1],p3[2], c[0],c[1],c[2]);
      }}
      box(cx,cy,cz, sx,sy,sz, c, tx=null) {{
        const hx=sx/2, hy=sy/2, hz=sz/2;
        const pts = [
          [-hx,-hy,-hz],[hx,-hy,-hz],[hx,hy,-hz],[-hx,hy,-hz],
          [-hx,-hy, hz],[hx,-hy, hz],[hx,hy, hz],[-hx,hy, hz]
        ].map(p => tx ? tx(p[0]+cx, p[1]+cy, p[2]+cz) : [p[0]+cx, p[1]+cy, p[2]+cz]);
        for(const f of [[0,3,2,1],[4,5,6,7],[0,1,5,4],[2,3,7,6],[1,2,6,5],[3,0,4,7]])
          this.quad(pts[f[0]],pts[f[1]],pts[f[2]],pts[f[3]], c);
      }}
      tBoard(zc, thick, c, tx) {{
        this.box(0, 1.60, zc, 28.0, 13.6, thick, c, tx);
        this.box(0, -6.80, zc, 11.2, 3.2, thick, c, tx);
      }}
      traceSeg(x1,y1, x2,y2, w, zc, hz, c, tx) {{
        const dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy);
        if (len < 1e-4) return;
        const nx = (-dy / len) * (w / 2), ny = (dx / len) * (w / 2);
        const ex = (dx / len) * (w / 2),  ey = (dy / len) * (w / 2);
        const ax = x1 - ex, ay = y1 - ey, bx = x2 + ex, by = y2 + ey;
        const pts = [
          tx(ax-nx, ay-ny, zc-hz), tx(bx-nx, by-ny, zc-hz), tx(bx+nx, by+ny, zc-hz), tx(ax+nx, ay+ny, zc-hz),
          tx(ax-nx, ay-ny, zc+hz), tx(bx-nx, by-ny, zc+hz), tx(bx+nx, by+ny, zc+hz), tx(ax+nx, ay+ny, zc+hz),
        ];
        for(const f of [[0,3,2,1],[4,5,6,7],[0,1,5,4],[2,3,7,6],[1,2,6,5],[3,0,4,7]])
          this.quad(pts[f[0]],pts[f[1]],pts[f[2]],pts[f[3]], c);
      }}
    }}

    const COL = {{
      shell: [0.92, 0.91, 0.89], shell2: [0.86, 0.85, 0.83],
      pcbG: [0.10, 0.34, 0.23], pcbB: [0.13, 0.16, 0.20],
      cuTop: [0.86, 0.44, 0.16], cuBot: [0.20, 0.54, 0.78],
      gold: [0.92, 0.73, 0.28], glass: [0.84, 0.87, 0.86],
      scrW: [0.78, 0.76, 0.73], scrR: [0.58, 0.17, 0.14], scrY: [0.79, 0.56, 0.11], scrK: [0.16, 0.16, 0.18],
      kapton: [0.78, 0.43, 0.14], dark: [0.18, 0.19, 0.21], steel: [0.76, 0.79, 0.81], keepout: [0.62, 0.24, 0.24]
    }};

    function cad2gl(x, y, z) {{ return [x, z, -y]; }}

    function addRoutedPCB(mb, pcb, boardThick, baseCol, opts) {{
      const fn = opts.map || cad2gl;
      const showTraces = opts.showTraces !== false;
      const showParts = opts.showParts !== false;
      const zTop = boardThick / 2, zBot = -boardThick / 2;

      if (showParts || showTraces) {{
        if (opts.isTTab) mb.tBoard(0.0, boardThick, baseCol, fn);
        else mb.box(0, 0, 0.0, pcb.w, pcb.h, boardThick, baseCol, fn);
        for (const [kx0, ky0, kx1, ky1] of pcb.ko) {{
          if (!opts.isTTab) {{
            mb.box((kx0+kx1)/2, (ky0+ky1)/2, zTop + 0.02, kx1-kx0, ky1-ky0, 0.03, COL.keepout, fn);
            mb.box((kx0+kx1)/2, (ky0+ky1)/2, zBot - 0.02, kx1-kx0, ky1-ky0, 0.03, COL.keepout, fn);
          }}
        }}
      }}
      if (showTraces) {{
        for (const [L, x1, y1, x2, y2, w] of pcb.tr) {{
          const isTop = (L === 'T');
          mb.traceSeg(x1, y1, x2, y2, w, isTop ? zTop + 0.03 : zBot - 0.03, 0.025, isTop ? COL.cuTop : COL.cuBot, fn);
        }}
        for (const [L, px, py, pw, ph] of pcb.pads) {{
          if (L === 'T' || L === 'B') mb.box(px, py, (L==='T') ? zTop+0.04 : zBot-0.04, pw, ph, 0.04, COL.gold, fn);
          else mb.box(px, py, 0.0, pw, ph, boardThick + 0.08, COL.gold, fn);
        }}
      }}
      if (showParts) {{
        for (const [ref, L, cx, cy, sx, sy, sz, kind] of pcb.cm) {{
          const sgn = (L === 'T') ? 1 : -1, zBase = (L === 'T') ? zTop : zBot;
          if (kind === 'sock') {{
            mb.box(cx, cy - 1.55, zBase + 2.1, sx, 1.4, 4.2, COL.dark, fn);
            mb.box(cx, cy + 1.55, zBase + 2.1, sx, 1.4, 4.2, COL.dark, fn);
            mb.box(cx - 5.9, cy, zBase + 2.1, 1.4, 4.6, 4.2, COL.dark, fn);
            mb.box(cx + 5.9, cy, zBase + 2.1, 1.4, 4.6, 4.2, COL.dark, fn);
            for (let p=0; p<5; p++) {{
              const px = cx + (p - 2) * 2.0;
              mb.box(px, cy - 0.65, zBase + 2.2, 0.55, 0.45, 3.4, COL.gold, fn);
              mb.box(px, cy + 0.65, zBase + 2.2, 0.55, 0.45, 3.4, COL.gold, fn);
            }}
          }} else if (kind === 'esp32') {{
            mb.box(cx, cy, zBase + sgn * 0.4, sx, sy, 0.8, COL.pcbG, fn);
            mb.box(cx, cy - 2.0, zBase + sgn * 1.5, 11.8, 11.2, 1.6, COL.steel, fn);
          }} else if (kind === 'usbc' || kind === 'btn') {{
            mb.box(cx, cy, zBase + sgn * (sz/2), sx, sy, sz, COL.steel, fn);
          }} else if (kind === 'zif') {{
            mb.box(cx, cy, zBase + sgn * (sz/2), sx, sy, sz, COL.shell, fn);
            mb.box(cx, cy + 0.9, zBase + sgn * (sz*0.75), sx - 2.0, 1.0, sz*0.5, COL.dark, fn);
          }} else if (kind === 'pass' || kind === 'ind') {{
            mb.box(cx, cy, zBase + sgn * (sz/2), sx, sy, sz, COL.kapton, fn);
          }} else {{
            mb.box(cx, cy, zBase + sgn * (sz/2), sx, sy, sz, COL.dark, fn);
          }}
        }}
      }}
    }}

    function addV3Tile(mb, opts) {{
      const ex = opts.explode || 0;
      const showShell = opts.showShell !== false, showPCB = opts.showPCB !== false, showTraces = opts.showTraces !== false;
      const fn = opts.map || cad2gl;
      if (showShell) {{
        mb.addSTL(STL_MESHES.back, COL.shell2, (x,y,z) => fn(x, y, z - ex*1.1));
        mb.addSTL(STL_MESHES.bezel, COL.shell, (x,y,z) => fn(x, y, z + 0.65 + ex*2.1));
      }}
      if (showPCB) {{
        addRoutedPCB(mb, PCB_DATA.tile, 0.80, COL.pcbG, {{
          isTTab: true, showTraces: showTraces && opts.detailTraces, showParts: true,
          map: (x,y,z) => fn(x, y - 22.90, z + 1.08 - ex*0.25)
        }});
        if (!opts.detailTraces) {{
          for (let i=0;i<5;i++) mb.box((i-2)*2.0, -29.75, 1.08, 1.1, 2.5, 0.88, COL.gold, fn);
        }}
      }}
      if (showPCB || showShell) {{
        const zg = 1.98 + ex*0.95;
        mb.box(0, -2.25, zg, 50.88, 55.38, 0.93, COL.glass, fn);
        mb.box(0, -26.5, zg + 0.52, 22.0, 1.8, 0.35, COL.dark, fn);
        mb.box(0, -29.0, zg - 0.35, 12.6, 3.6, 0.16, COL.kapton, fn);
        mb.box(0, 0, zg + 0.49, 45.4, 45.4, 0.08, COL.scrW, fn);
        mb.box(0, 16.2, zg + 0.54, 39.2, 7.2, 0.08, opts.bannerCol || COL.scrK, fn);
        mb.box(0, -3.0, zg + 0.54, 21.0, 21.0, 0.08, COL.scrY, fn);
        mb.box(0, -3.0, zg + 0.58, 11.0, 11.0, 0.08, COL.scrR, fn);
      }}
    }}

    let mode = 'hub', sliderVal = 0, clipXVal = 75;
    let showShell = true, showTraces = true, showPCB = true, vertCount = 0;

    function rebuildGeometry() {{
      const mb = new MeshBuilder();
      if (mode === 'hub_pcb') {{
        addRoutedPCB(mb, PCB_DATA.hub, 1.60, COL.pcbB, {{ showTraces, showParts: showPCB, map: cad2gl }});
      }} else if (mode === 'tile_pcb') {{
        addRoutedPCB(mb, PCB_DATA.tile, 0.80, COL.pcbG, {{ isTTab: true, showTraces, showParts: showPCB, map: cad2gl }});
      }} else if (mode === 'tile') {{
        addV3Tile(mb, {{ explode: (sliderVal / 100) * 18.0, showShell, showPCB, showTraces, detailTraces: true }});
      }} else if (mode === 'holder') {{
        const sep = (sliderVal / 100) * 20.0;
        if (showShell) {{
          mb.addSTL(STL_MESHES.rack, COL.shell, (x,y,z) => cad2gl(x - 66.0 - sep, y - 24.0, z));
          mb.addSTL(STL_MESHES.rack, COL.shell, (x,y,z) => cad2gl(x + 66.0 + sep, y - 24.0, z));
          mb.addSTL(STL_MESHES.rack, COL.shell, (x,y,z) => cad2gl(-x - 66.0, -y + 30.0, z));
          mb.addSTL(STL_MESHES.rack, COL.shell, (x,y,z) => cad2gl(-x + 66.0, -y + 30.0, z));
        }}
        const cols = [COL.scrK, COL.scrR, COL.scrY, COL.scrK];
        for (let k=0;k<4;k++) {{
          const segOff = (k < 2) ? -sep : sep;
          const rx = (-1.5 + k) * 65.0 + segOff;
          const a = 80 * Math.PI/180;
          addV3Tile(mb, {{
            showShell, showPCB, showTraces: false, bannerCol: cols[k],
            map: (x,y,z) => cad2gl(x + rx, -23.5 + y*Math.cos(a) - (z-1.5)*Math.sin(a), 3.6 + (y+31.5)*Math.sin(a) + (z-1.5)*Math.cos(a))
          }});
          addV3Tile(mb, {{
            showShell, showPCB, showTraces: false, bannerCol: cols[(k+1)%4],
            map: (x,y,z) => cad2gl(-x + (-1.5 + k)*65.0, 29.5 - y*Math.cos(a) + (z-1.5)*Math.sin(a), 3.6 + (y+31.5)*Math.sin(a) + (z-1.5)*Math.cos(a))
          }});
        }}
      }} else {{
        const lift = (sliderVal / 100) * 32.0;
        if (showShell) mb.addSTL(STL_MESHES.tray, COL.shell, cad2gl);
        if (showPCB || showTraces) {{
          addRoutedPCB(mb, PCB_DATA.hub, 1.60, COL.pcbB, {{
            showTraces, showParts: showPCB,
            map: (x,y,z) => cad2gl(x, y - 1.50, z + 1.00)
          }});
        }}
        const rowPitch = 8.50, yFirst = -23.50;
        addV3Tile(mb, {{
          showShell, showPCB, showTraces: false, bannerCol: COL.scrK,
          map: (x,y,z) => cad2gl(x - 33.00, (yFirst + 1*rowPitch) - (z - 1.50), 3.20 + (y + 31.5) + lift)
        }});
        for (const [c,r,bc] of [[0,3,COL.scrR],[0,5,COL.scrY],[0,7,COL.scrK],[1,1,COL.scrK],[1,3,COL.scrR],[1,5,COL.scrY],[1,7,COL.scrK]]) {{
          const cx = (-0.5 + c) * 66.0, cy = yFirst + r * rowPitch;
          addV3Tile(mb, {{
            showShell, showPCB, showTraces: false, bannerCol: bc,
            map: (x,y,z) => cad2gl(x + cx, cy - (z - 1.50), 3.20 + (y + 31.5))
          }});
        }}
      }}
      vertCount = mb.pos.length / 3;
      gl.bindBuffer(gl.ARRAY_BUFFER, vboPos); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(mb.pos), gl.STATIC_DRAW);
      gl.bindBuffer(gl.ARRAY_BUFFER, vboNorm); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(mb.norm), gl.STATIC_DRAW);
      gl.bindBuffer(gl.ARRAY_BUFFER, vboCol); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(mb.col), gl.STATIC_DRAW);
    }}

    let yaw = -0.58, pitch = 0.52, dist = 215, panX = 0, panY = 22;
    function resetCam() {{
      if (mode === 'tile') {{ yaw = -0.62; pitch = 0.50; dist = 132; panX = 0; panY = 4; }}
      else if (mode === 'tile_pcb') {{ yaw = -0.25; pitch = 0.95; dist = 52; panX = 0; panY = 0; }}
      else if (mode === 'hub_pcb') {{ yaw = 0.25; pitch = -0.92; dist = 142; panX = 0; panY = 0; }}
      else if (mode === 'holder') {{ yaw = -0.35; pitch = 0.42; dist = 295; panX = 0; panY = 18; }}
      else {{ yaw = -0.58; pitch = 0.52; dist = 215; panX = 0; panY = 22; }}
    }}

    function persp(fov, aspect, near, far) {{
      const f = 1 / Math.tan(fov / 2), nf = 1 / (near - far);
      return new Float32Array([f/aspect,0,0,0, 0,f,0,0, 0,0,(far+near)*nf,-1, 0,0,2*far*near*nf,0]);
    }}
    function lookAt(ex,ey,ez, tx,ty,tz) {{
      let zx=ex-tx, zy=ey-ty, zz=ez-tz, zl=Math.hypot(zx,zy,zz)||1; zx/=zl; zy/=zl; zz/=zl;
      let xx=zz, xy=0, xz=-zx, xl=Math.hypot(xx,xy,xz)||1; xx/=xl; xy/=xl; xz/=xl;
      let yx=zy*xz-zz*xy, yy=zz*xx-zx*xz, yz=zx*xy-zy*xx;
      return new Float32Array([xx,yx,zx,0, xy,yy,zy,0, xz,yz,zz,0, -(xx*ex+xy*ey+xz*ez),-(yx*ex+yy*ey+yz*ez),-(zx*ex+zy*ey+zz*ez),1]);
    }}

    function draw() {{
      const rect = canvas.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
      if (canvas.width !== Math.round(rect.width * dpr) || canvas.height !== Math.round(rect.height * dpr)) {{
        canvas.width = Math.round(rect.width * dpr); canvas.height = Math.round(rect.height * dpr);
      }}
      gl.viewport(0, 0, canvas.width, canvas.height);
      const isLight = document.documentElement.classList.contains('light');
      gl.clearColor(isLight ? 0.94 : 0.11, isLight ? 0.93 : 0.12, isLight ? 0.91 : 0.14, 1.0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);
      const ex = panX + dist * Math.cos(pitch) * Math.sin(yaw), ey = panY + dist * Math.sin(pitch), ez = dist * Math.cos(pitch) * Math.cos(yaw);
      gl.uniformMatrix4fv(uProj, false, persp(0.68, canvas.width / canvas.height, 1.5, 1600.0));
      gl.uniformMatrix4fv(uView, false, lookAt(ex, ey, ez, panX, panY, 0));
      gl.uniform1f(uClipX, clipXVal >= 74 ? -9999.0 : clipXVal);
      gl.bindBuffer(gl.ARRAY_BUFFER, vboPos); gl.enableVertexAttribArray(locPos); gl.vertexAttribPointer(locPos, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, vboNorm); gl.enableVertexAttribArray(locNorm); gl.vertexAttribPointer(locNorm, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, vboCol); gl.enableVertexAttribArray(locCol); gl.vertexAttribPointer(locCol, 3, gl.FLOAT, false, 0, 0);
      gl.drawArrays(gl.TRIANGLES, 0, vertCount);
    }}

    let dragging = false, panMode = false, lx = 0, ly = 0, pinchDist = 0;
    canvas.addEventListener('contextmenu', e => e.preventDefault());
    canvas.addEventListener('mousedown', e => {{ dragging = true; panMode = (e.button === 2 || e.shiftKey); lx = e.clientX; ly = e.clientY; }});
    window.addEventListener('mouseup', () => dragging = false);
    window.addEventListener('mousemove', e => {{
      if (!dragging) return;
      const dx = e.clientX - lx, dy = e.clientY - ly; lx = e.clientX; ly = e.clientY;
      if (panMode) {{ panX -= dx * (dist * 0.0014); panY += dy * (dist * 0.0014); }}
      else {{ yaw -= dx * 0.0075; pitch = Math.max(-1.52, Math.min(1.52, pitch + dy * 0.0075)); }}
      draw();
    }});
    canvas.addEventListener('touchstart', e => {{
      if (e.touches.length === 1) {{ dragging = true; lx = e.touches[0].clientX; ly = e.touches[0].clientY; }}
      else if (e.touches.length === 2) {{
        dragging = false;
        pinchDist = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
      }}
    }}, {{ passive: true }});
    canvas.addEventListener('touchmove', e => {{
      e.preventDefault();
      if (e.touches.length === 1 && dragging) {{
        const dx = e.touches[0].clientX - lx, dy = e.touches[0].clientY - ly;
        lx = e.touches[0].clientX; ly = e.touches[0].clientY;
        yaw -= dx * 0.0075; pitch = Math.max(-1.52, Math.min(1.52, pitch + dy * 0.0075));
        draw();
      }} else if (e.touches.length === 2 && pinchDist > 0) {{
        const d = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
        dist = Math.max(20, Math.min(680, dist * (pinchDist / Math.max(1, d))));
        pinchDist = d;
        draw();
      }}
    }}, {{ passive: false }});
    canvas.addEventListener('touchend', () => {{ dragging = false; pinchDist = 0; }}, {{ passive: true }});
    canvas.addEventListener('wheel', e => {{ e.preventDefault(); dist = Math.max(20, Math.min(680, dist * (1 + e.deltaY * 0.0011))); draw(); }}, {{ passive: false }});

    const actionSlider = document.getElementById('actionSlider'), actionLabel = document.getElementById('actionLabel'), actionVal = document.getElementById('actionVal');
    const clipSlider = document.getElementById('clipSlider'), clipVal = document.getElementById('clipVal');
    function updateLabels() {{
      if (mode === 'tile') {{ actionLabel.textContent = 'Explode 4-Rib Tile & T-Tab'; actionVal.textContent = `${{(sliderVal * 0.18).toFixed(1)}} mm`; }}
      else if (mode === 'holder') {{ actionLabel.textContent = 'Separate Dovetail Segments'; actionVal.textContent = `${{(sliderVal * 0.40).toFixed(1)}} mm`; }}
      else if (mode === 'hub') {{ actionLabel.textContent = 'Tile Insertion Height'; actionVal.textContent = sliderVal === 0 ? 'Docked (0.0 mm)' : `+${{(sliderVal * 0.32).toFixed(1)}} mm`; }}
      else {{ actionLabel.textContent = 'PCB Orbit Inspection'; actionVal.textContent = mode === 'hub_pcb' ? '34 Nets · 0 DRC Errors' : '17 Nets · 0 DRC Errors'; }}
      clipVal.textContent = clipXVal >= 74 ? 'Off (Full Model)' : `Slice X < ${{clipXVal}} mm`;
    }}
    actionSlider.addEventListener('input', e => {{ sliderVal = +e.target.value; updateLabels(); rebuildGeometry(); draw(); }});
    clipSlider.addEventListener('input', e => {{ clipXVal = +e.target.value; updateLabels(); draw(); }});
    document.getElementById('chkShell').addEventListener('change', e => {{ showShell = e.target.checked; rebuildGeometry(); draw(); }});
    document.getElementById('chkTraces').addEventListener('change', e => {{ showTraces = e.target.checked; rebuildGeometry(); draw(); }});
    document.getElementById('chkPCB').addEventListener('change', e => {{ showPCB = e.target.checked; rebuildGeometry(); draw(); }});
    document.getElementById('btnFlipView').addEventListener('click', () => {{ pitch = -pitch || -0.95; draw(); }});
    function applyPreset(key, pushHash = true) {{
      if (key === 'cutaway') {{
        mode = 'hub'; sliderVal = 0; actionSlider.value = 0; clipXVal = -33; clipSlider.value = -33;
        yaw = -1.50; pitch = 0.14; dist = 88; panX = -33; panY = 14;
        document.querySelectorAll('.mode-btn').forEach(x => x.classList.toggle('active', x.dataset.mode === 'hub'));
      }} else {{
        const valid = ['hub', 'hub_pcb', 'tile_pcb', 'tile', 'holder'];
        mode = valid.includes(key) ? key : 'hub';
        sliderVal = (mode === 'tile') ? 45 : 0; actionSlider.value = sliderVal;
        clipXVal = 75; clipSlider.value = 75;
        document.querySelectorAll('.mode-btn').forEach(x => x.classList.toggle('active', x.dataset.mode === mode));
        resetCam();
      }}
      if (pushHash) history.replaceState(null, '', '#' + key);
      updateLabels(); rebuildGeometry(); draw();
    }}
    document.getElementById('btnCutPreset').addEventListener('click', () => applyPreset('cutaway'));
    document.getElementById('btnResetCam').addEventListener('click', () => {{ clipXVal = 75; clipSlider.value = 75; resetCam(); updateLabels(); draw(); }});
    document.querySelectorAll('.mode-btn').forEach(b => {{
      b.addEventListener('click', () => applyPreset(b.dataset.mode));
    }});
    window.addEventListener('hashchange', () => applyPreset(location.hash.slice(1) || 'hub', false));
    window.addEventListener('resize', draw);
    applyPreset(location.hash.slice(1) || 'hub', false);
  </script>
</body>
</html>
"""
    OUT_HTML.write_text(html)
    print(f"Built v3 3D STL + Routed PCB viewer -> {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
