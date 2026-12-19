// node --test create/s2/test_kv3.mjs   (Node 22+; no CS2 files needed: every buffer is built here by hand)
// Checks kv3.mjs on binary KV3 v4 with node types 26/27 (UINT32_ZERO/ONE), raw blobs, and LZ4 blobs stored as chained frames
// (a blob longer than one 16384-byte frame, and a second blob whose only frame copies from the first blob's output).
import test from "node:test";
import assert from "node:assert/strict";
import { readKV3, readResource, lz4into } from "./kv3.mjs";

const u16 = (v) => { const b = Buffer.alloc(2); b.writeUInt16LE(v); return b; };
const i32 = (v) => { const b = Buffer.alloc(4); b.writeInt32LE(v); return b; };
const u32 = (v) => { const b = Buffer.alloc(4); b.writeUInt32LE(v >>> 0); return b; };

// one LZ4 sequence holding only literals (a valid block on its own)
function lz4Literals(data) {
  const n = data.length, head = [Math.min(n, 15) << 4];
  if (n >= 15) { let r = n - 15; while (r >= 255) { head.push(255); r -= 255; } head.push(r); }
  return Buffer.concat([Buffer.from(head), data]);
}

const BLOB1 = Buffer.from(Array.from({ length: 20000 }, (_, i) => (i * 7 + (i >> 8)) & 255));
const BLOB2 = BLOB1.subarray(BLOB1.length - 100);         // same bytes as blob 1's tail, so its frame can be one back-reference

// v4 KV3: { a: UINT32_ZERO, b: UINT32_ONE, s: "hi", blob: BLOB1, blob2: BLOB2 }
function buildV4(comp) {
  const strings = ["a", "b", "s", "hi", "blob", "blob2"];
  const b4 = Buffer.concat([strings.length, 5, 0, 1, 2, 3, 4, 5].map(i32));   // string count, member count, keys/value string ids
  const strBytes = Buffer.concat(strings.map((s) => Buffer.from(s + "\0")));
  const types = Buffer.from([9, 26, 27, 6, 7, 7]);
  let frames = [], frameSizes = Buffer.alloc(0);
  if (comp === 1) {
    frames = [lz4Literals(BLOB1.subarray(0, 16384)), lz4Literals(BLOB1.subarray(16384)),
      Buffer.from([0x0f, 100, 0, 100 - 4 - 15])];        // blob 2: no literals, copy 100 bytes from 100 back (blob 1's tail)
    frameSizes = Buffer.concat(frames.map((f) => u16(f.length)));
  }
  const buf1 = Buffer.concat([b4, strBytes, types, i32(BLOB1.length), i32(BLOB2.length), u32(0xffeedd00), frameSizes]);
  const body = comp === 1 ? lz4Literals(buf1) : buf1;
  const blobData = comp === 1 ? Buffer.concat(frames) : Buffer.concat([BLOB1, BLOB2]);
  const header = Buffer.concat([
    u32(0x4b563304), Buffer.alloc(16), u32(comp), u16(0), u16(comp === 1 ? 16384 : 0),
    i32(0), i32(8), i32(0), i32(strBytes.length + types.length), u16(1), u16(0),
    i32(buf1.length), i32(body.length), i32(2), i32(BLOB1.length + BLOB2.length), i32(0), i32(frameSizes.length),
  ]);
  return Buffer.concat([header, body, blobData, u32(0xffeedd00)]);
}

for (const comp of [0, 1]) {
  test(`v4 comp ${comp}: types 26/27 and blobs`, () => {
    const v = readKV3(buildV4(comp));
    assert.equal(v.a, 0);
    assert.equal(v.b, 1);
    assert.equal(v.s, "hi");
    assert.equal(v.blob.blob, BLOB1.length);
    assert.ok(v.blob.data.equals(BLOB1), "blob 1 bytes");
    assert.ok(v.blob2.data.equals(BLOB2), "blob 2 bytes (back-reference into blob 1)");
  });
}

test("lz4into: decodes at an offset and refuses a reference before the start", () => {
  const out = Buffer.alloc(8);
  out.write("abcd");
  assert.equal(lz4into(Buffer.from([0x00, 4, 0]), out, 4, 4), 8);   // no literals, copy 4 bytes from 4 back
  assert.equal(out.toString(), "abcdabcd");
  assert.throws(() => lz4into(Buffer.from([0x00, 9, 0]), Buffer.alloc(8), 4, 4), /bad offset/);
  assert.throws(() => lz4into(lz4Literals(Buffer.from("xyz")), Buffer.alloc(8), 0, 4), /expected 4 bytes/);
});

test("readResource: finds a block", () => {
  const kv = buildV4(0);
  const head = Buffer.concat([u32(0), u16(12), u16(0), u32(8), u32(1), Buffer.from("DATA"), u32(8), u32(kv.length)]);
  const file = Buffer.concat([head, kv]);
  file.writeUInt32LE(file.length, 0);
  const { blocks, headerVersion } = readResource(file);
  assert.equal(headerVersion, 12);
  assert.ok(blocks.DATA.equals(kv));
  assert.equal(readKV3(blocks.DATA).s, "hi");
});
