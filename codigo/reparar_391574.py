# Repara el archivo truncado articles-391574_recurso.xlsb (primer curso hasta 2013):
# la hoja (sheet1.bin) está completa; solo falta el final de la tabla de textos compartidos.
import struct, zlib, zipfile, io, sys
src = sys.argv[1]; dst = sys.argv[2]; dst_str = sys.argv[3]
f = open(src, 'rb').read()
i = 0; ent = []
while True:
    j = f.find(b'PK\x03\x04', i)
    if j < 0: break
    fl, comp, _, _, crc, cs, us, nl, el = struct.unpack('<HHHHIIIHH', f[j+6:j+30])
    name = f[j+30:j+30+nl].decode('latin1'); ini = j+30+nl+el
    ent.append((name, ini, cs, us)); i = j+4
with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
    for name, ini, cs, us in ent:
        d = zlib.decompressobj(-15)
        data = d.decompress(f[ini:ini+cs])
        completo = len(data) == us
        print(name, 'completo' if completo else f'PARCIAL {len(data)}/{us}')
        if name == 'xl/sharedStrings.bin':
            open(dst_str, 'wb').write(data)
            continue
        if name == 'xl/_rels/workbook.bin.rels':
            pass
        z.writestr(name, data)
