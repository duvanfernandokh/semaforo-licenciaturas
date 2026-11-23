import sys, struct
from pyxlsb import open_workbook
def strings(path):
    b = open(path, 'rb').read(); p = 0; out = []
    def varint(p, maxb):
        v = 0
        for k in range(maxb):
            x = b[p]; p += 1; v |= (x & 0x7F) << (7*k) if maxb == 4 else (x & 0x7F) << (7*k)
            if not x & 0x80: break
        return v, p
    while p < len(b):
        try:
            # record id: up to 2 bytes, each with continuation bit
            x = b[p]; p += 1; rid = x & 0x7F
            if x & 0x80: y = b[p]; p += 1; rid |= (y & 0x7F) << 7
            size, p = varint(p, 4)
            if p + size > len(b): break
            if rid == 19:
                cch = struct.unpack('<I', b[p+1:p+5])[0]
                out.append(b[p+5:p+5+2*cch].decode('utf-16-le'))
            p += size
        except IndexError: break
    return out
if __name__ == '__main__':
    s = strings(sys.argv[2]); print('textos recuperados', len(s), s[:15])
    with open_workbook(sys.argv[1]) as wb:
        print(wb.sheets, wb.stringtable)
        with wb.get_sheet(1) as sh:
            for i, r in enumerate(sh.rows()):
                if 5 <= i < 12: print(i, [c.v for c in r])
                if i > 12: break
