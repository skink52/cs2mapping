// rigs.mjs: writes the two carriers cfr_ride_w and cfr_ride_e with every pose of ride.mjs as a clip of one frame, and the bar as one more joint ("cf_bar") with the attachment "bar" on it.
//   node rigs.mjs [out addon folder] [--fade 0.08] [--name-tail _x] [--fams W,E]       also writes ride_clips.json beside the addon: what the map script needs to know.      AI-generated (Claude) for skink52.
import fs from "node:fs";
import path from "node:path";
import { clips, barAt, name, STEER, LEAN, leanMax, RIDES, FAM, WORK, driver, passenger } from "./ride.mjs";
const A = "file:///C:/source1/cs2mapping/create/anim/", { SK, BIND, smdNodes, smdFrame, toLocals, IMPORT_FIX_Q } = await import(A + "rig.mjs"), { q, v3, xf } = await import(A + "m3.mjs"), { vmdlText, solidPNG } = await import(A + "rig_vmdl.mjs");
const arg = (k, d) => { const i = process.argv.indexOf("--" + k); return i < 0 ? d : process.argv[i + 1]; }, OUT = process.argv[2] && !process.argv[2].startsWith("--") ? process.argv[2] : WORK + "/addon", FADE = +arg("fade", 0.08), TAIL = arg("name-tail", "");
const n = SK.length, f5 = (v) => (Math.abs(v) < 5e-6 ? "0" : v.toFixed(5)), nodes = smdNodes().replace(/end\n$/, `${n} "cf_bar" 0\nend\n`);
const barLine = (root, bar) => { const t = xf.mul(xf.inv(root), bar), e = q.toEulerSMD(t.q); return `${n} ${[...t.p, ...e].map(f5).join(" ")}\n`; };      // under root_motion, whose own turn smdFrame mends
const bar = (bike, deg) => { const b = barAt(bike, deg); return { q: b.Q, p: b.M.steer_pivot }; };
const out = { note: "carrier per side; clips d<body>_s<00-40>_l<00-12> for the driver, p<body>_l<00-12> for the passenger; body = which body the uniform's model has", fade: FADE, steer: STEER, lean: LEAN, leanMax: "|steer| <= 14: 6, <= 24: 4, else 2", rides: RIDES, body: FAM.of, count: {} };
for (const bike of ["w", "e"]) {
  const N = `cfr_ride_${bike}${TAIL}`, dir = `models/coldfront/rider/${N}`, D = path.join(OUT, dir), mat = `materials/coldfront/rider/${N}/${N}_dot`; fs.rmSync(D, { recursive: true, force: true }); fs.mkdirSync(D + "/anims", { recursive: true }); fs.mkdirSync(path.join(OUT, path.dirname(mat)), { recursive: true });
  fs.writeFileSync(path.join(OUT, mat + "_color.png"), solidPNG(16, 16, [20, 18, 22])); fs.writeFileSync(path.join(OUT, mat + ".vmat"), `// hidden joint triangles of ${N}\nLayer0\n{\n\tshader "csgo_vertexlitgeneric.vfx"\n\tTextureColor "${mat}_color.png"\n\tTextureNormal "materials/default/default_normal.tga"\n\tTextureRoughness "materials/default/default_rough.tga"\n}\n`);
  let ref = nodes + "skeleton\n" + smdFrame(SK.map((b) => b.local), 0) + barLine(BIND[0], bar(bike, 0)) + "end\ntriangles\n";
  [...BIND.map((b) => b.p), bar(bike, 0).p].forEach((p0, i) => { ref += `${N}_dot\n`; for (const d of [[0, 0, 0], [0.04, 0, 0], [0, 0.04, 0]]) { const p = q.rotate(IMPORT_FIX_Q, v3.add(p0, d)); ref += `${i} ${p.map(f5).join(" ")} 0 0 1 0 0 1 ${i} 1\n`; } });
  fs.writeFileSync(D + `/${N}_ref.smd`, ref + "end\n"); let C = clips(bike); const only = arg("fams", ""); if (only) C = C.filter((c) => only.split(",").includes(c.name[1]));
  const deg = (c) => (c.name[0] === "d" ? (+c.name.match(/_s(\d+)/)[1] - STEER.max / STEER.step) * STEER.step : 0);
  // two equal frames: a looping clip of one frame has no length
  for (const c of C) fs.writeFileSync(`${D}/anims/${c.name}.smd`, nodes + "skeleton\n" + [0, 1].map((t) => smdFrame(toLocals(c.poses[0]), t) + barLine(c.poses[0][0], bar(bike, deg(c)))).join("") + "end\n");
  const first = `d${RIDES[bike][0]}_s20_l06`, E = C.map((c) => ({ name: c.name, loop: true, fade: FADE, idle: c.name === first, fps: 1 }));
  let t = vmdlText({ modelDir: dir, name: N, entries: E, dotMat: `${N}_dot`, material: mat + ".vmat" });
  t = t.replace('\t\t\t{\n\t\t\t\t_class = "AnimationList"', '\t\t\t{\n\t\t\t\t_class = "AttachmentList"\n\t\t\t\tchildren =\n\t\t\t\t[\n\t\t\t\t\t{\n\t\t\t\t\t\t_class = "Attachment"\n\t\t\t\t\t\tname = "bar"\n\t\t\t\t\t\tparent_bone = "cf_bar"\n\t\t\t\t\t\trelative_origin = [ 0.0, 0.0, 0.0 ]\n\t\t\t\t\t\trelative_angles = [ 0.0, 0.0, 0.0 ]\n\t\t\t\t\t\tweight = 1.0\n\t\t\t\t\t\tignore_rotation = false\n\t\t\t\t\t},\n\t\t\t\t]\n\t\t\t},\n\t\t\t{\n\t\t\t\t_class = "AnimationList"');
  if (!t.includes('"AttachmentList"')) throw new Error("no attachment written"); fs.writeFileSync(`${D}/${N}.vmdl`, t); out.count[N] = C.length; console.log(N, C.length, "clips");
}
if (!TAIL) fs.writeFileSync(WORK + "/ride_clips.json", JSON.stringify(out, null, 1));
