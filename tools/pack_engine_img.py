"""Pack ResetGeneration-Win32-Web.dll into a non-PE data image (RGIM) for Android/native builds.

The statically recompiled engine executes no x86 code from the original DLL; it only reads
static data (.rdata, .data), switch jump tables embedded in .text, and the export/import
tables at startup. Shipping a raw Windows PE DLL inside an Android APK archive triggers
Microsoft Defender heuristic false positives (Trojan:Win32/Wacatac.H!ml) when players
download the APK on Windows.

This script strips the MZ/PE headers, .reloc, and all decoded x86 instruction bytes (from
decompiled/native/pcode.txt), emitting a compact non-PE binary loaded by rt_load_image().

Usage:
    py -I tools/pack_engine_img.py <dll> <pcode.txt> <out.img>
"""
import struct
import sys

MAGIC = b'RGIM'
VERSION = 1


def u16(d, o):
    return struct.unpack_from('<H', d, o)[0]


def u32(d, o):
    return struct.unpack_from('<I', d, o)[0]


def cstr(buf, off):
    end = buf.index(0, off)
    return buf[off:end].decode('ascii')


def read_instr_ranges(pcode_path):
    ranges = []
    with open(pcode_path, encoding='utf-8', errors='replace') as f:
        for line in f:
            if line.startswith('I '):
                parts = line.split(' ', 3)
                ranges.append((int(parts[1], 16), int(parts[2])))
    return ranges


def pack(dll_path, pcode_path, out_path):
    with open(dll_path, 'rb') as f:
        d = f.read()

    if d[:2] != b'MZ':
        raise ValueError(f'{dll_path}: missing MZ header')
    pe = u32(d, 0x3c)
    if d[pe:pe + 4] != b'PE\x00\x00':
        raise ValueError(f'{dll_path}: missing PE signature')

    nsec = u16(d, pe + 6)
    optsz = u16(d, pe + 20)
    opt = pe + 24
    base = u32(d, opt + 28)
    image_size = u32(d, opt + 56)
    entry = base + u32(d, opt + 16)

    # Map PE sections into a virtual image buffer (headers left zeroed)
    mem = bytearray(image_size)
    sections = []
    for i in range(nsec):
        s = opt + optsz + 40 * i
        name = d[s:s + 8].rstrip(b'\0').decode('ascii', 'replace')
        vsize, va, rsize, rptr = struct.unpack_from('<IIII', d, s + 8)
        sections.append((name, va, vsize, rptr, rsize))
        if name == '.reloc':
            continue
        n = min(rsize, vsize)
        mem[va:va + n] = d[rptr:rptr + n]

    # Parse exports from the mapped virtual image (before stripping anything)
    exports = []
    exp_rva = u32(d, pe + 24 + 96)
    if exp_rva:
        nnames = u32(mem, exp_rva + 24)
        funcs = u32(mem, exp_rva + 28)
        names = u32(mem, exp_rva + 32)
        ords = u32(mem, exp_rva + 36)
        for i in range(nnames):
            nm = cstr(mem, u32(mem, names + 4 * i))
            ord_idx = u16(mem, ords + 2 * i)
            addr = base + u32(mem, funcs + 4 * ord_idx)
            exports.append((addr, nm))

    # Parse imports (IAT slot guest VA -> import name)
    imports = []
    imp_rva = u32(d, pe + 24 + 104)
    if imp_rva:
        desc = imp_rva
        while u32(mem, desc + 12):
            ilt = u32(mem, desc) or u32(mem, desc + 16)
            iat = u32(mem, desc + 16)
            k = 0
            while True:
                ent = u32(mem, ilt + 4 * k)
                if not ent:
                    break
                nm = 'ordinal' if (ent & 0x80000000) else cstr(mem, ent + 2)
                imports.append((base + iat + 4 * k, nm))
                k += 1
            desc += 20

    # Zero out decoded x86 instruction bytes in .text (preserving all jump tables & inline data)
    text_sec = next((s for s in sections if s[0] == '.text'), None)
    if not text_sec:
        raise ValueError(f'{dll_path}: missing .text section')
    text_va, text_end = text_sec[1], text_sec[1] + text_sec[2]
    stripped = 0
    for addr, length in read_instr_ranges(pcode_path):
        rva = addr - base
        if text_va <= rva and rva + length <= text_end:
            for k in range(length):
                if mem[rva + k]:
                    mem[rva + k] = 0
                    stripped += 1

    # Emit contiguous non-zero chunks (bridging zero gaps smaller than 32 bytes)
    chunks = []
    i = 0
    n = len(mem)
    while i < n:
        if mem[i] == 0:
            i += 1
            continue
        start = i
        last_nz = i
        i += 1
        while i < n:
            if mem[i] != 0:
                last_nz = i
                i += 1
            elif i - last_nz >= 32:
                break
            else:
                i += 1
        end = last_nz + 1
        chunks.append((base + start, bytes(mem[start:end])))

    out = bytearray()
    out += struct.pack(
        '<4s7I',
        MAGIC,
        VERSION,
        base,
        image_size,
        entry,
        len(chunks),
        len(exports),
        len(imports),
    )
    for va, data in chunks:
        out += struct.pack('<II', va, len(data))
        out += data
    for addr, nm in exports:
        b = nm.encode('ascii')
        out += struct.pack('<IH', addr, len(b))
        out += b
    for iat_addr, nm in imports:
        b = nm.encode('ascii')
        out += struct.pack('<IH', iat_addr, len(b))
        out += b

    with open(out_path, 'wb') as f:
        f.write(out)

    print(
        f'Packed {out_path}: {len(out):,} bytes '
        f'({len(chunks)} chunks, {len(exports)} exports, {len(imports)} imports, '
        f'stripped {stripped:,} non-zero x86 bytes from .text)'
    )


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('usage: pack_engine_img.py <dll> <pcode.txt> <out.img>')
    pack(sys.argv[1], sys.argv[2], sys.argv[3])
