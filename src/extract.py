# -*- coding: utf-8 -*-
"""ดึงตารางจาก PDF (ตำแหน่งคาบ/รหัส/ห้อง) + docx (ชื่อภาษาไทยไม่เพี้ยน) แล้วตรวจไขว้กัน -> data.json"""
import pymupdf, docx, re, json, os
from docx.oxml.ns import qn
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(os.path.dirname(HERE))
TDOC = 'ตารางสอนครู เทอม 2  ปีการศึกษา 2569.docx'
SDOC = 'ตารางสอนนักเรียน เทอม 2  ปีการศึกษา 2569.docx'
TPDF, SPDF = 'ตารางสอน2_69V2.pdf', 'ตารางเรียน2_69V2.pdf'
CODE = re.compile(r'[ก-ฮI]\d{5}')
DAYS = ['จันทร์', 'อังคาร', 'พุธ', 'พฤหัสบดี', 'ศุกร์']

# จุดที่ตารางสอนขัดกับตารางเรียน: ยึดตารางเรียน (พฤหัสฯ คาบ 2 ชนกับครูชนินทร์ ค21102 ห้องเดียวกัน)
FIX = {('นางสาวนุชนาฏ มังกร', 3, 2, 'ง21102'): (3, 4)}


def txt(el):
    return ''.join(t.text or '' for t in el.iter(qn('w:t'))).strip()


def rows(tb):
    for tr in tb.findall(qn('w:tr')):
        b = tr.find(qn('w:trPr') + '/' + qn('w:gridBefore'))
        c = int(b.get(qn('w:val'))) if b is not None else 0
        out = []
        for tc in tr.findall(qn('w:tc')):
            g = tc.find(qn('w:tcPr') + '/' + qn('w:gridSpan'))
            n = int(g.get(qn('w:val'))) if g is not None else 1
            out.append((c, c + n, [x for x in (txt(p) for p in tc.findall(qn('w:p'))) if x]))
            c += n
        yield out


def from_docx(f):
    res, head = [], ''
    for el in docx.Document(os.path.join(BASE, f)).element.body:
        if el.tag == qn('w:p'):
            head += ' ' + txt(el)
        elif el.tag == qn('w:tbl'):
            X = [0]
            for x in el.find(qn('w:tblGrid')):
                X.append(X[-1] + int(x.get(qn('w:w'), 0) or 0))
            hdr, cells = {}, []
            for r in rows(el):
                if not hdr:
                    for a, b, ls in r:
                        m = re.search(r'คาบที่\s*(\d)', ' '.join(ls))
                        if m:
                            hdr[int(m[1])] = (X[a] + X[b]) / 2
                    continue
                d = next((DAYS.index(l) for a, b, ls in r[:1] for l in ls if l in DAYS), None)
                if d is None:
                    continue
                for a, b, ls in r:
                    for p, x in hdr.items():
                        if ls and X[a] <= x <= X[b]:
                            cells.append((d, p, ls))
            res.append((re.sub(r'\s+', ' ', head).strip(), cells))
            head = ''
    return res


def from_pdf(f):
    res = []
    for pg in pymupdf.open(os.path.join(BASE, f)):
        ts = pg.find_tables().tables
        if not ts:
            continue
        t = max(ts, key=lambda t: t.row_count * t.col_count)
        # อ่านระดับบรรทัด: ข้อความไทยใน PDF ถูกตัดคำผิดถ้าอ่านเป็น words
        chars = [(c['c'], tuple(pymupdf.Rect(c['bbox']) * pg.rotation_matrix), i) for i, l in enumerate(
                 l for b in pg.get_text('rawdict')['blocks'] for l in b.get('lines', []))
                 for sp in l['spans'] for c in sp['chars']]
        inside = lambda w, c: c[0] <= (w[0] + w[2]) / 2 <= c[2] and c[1] <= (w[1] + w[3]) / 2 <= c[3]

        def cell_text(c):
            out, last = '', None
            for ch, bb, i in chars:
                if inside(bb, c):
                    out += (' ' if last is not None and i != last else '') + ch
                    last = i
            return re.sub(r'\s+', ' ', out).strip()
        hdr, drows = {}, []
        for r in t.rows:
            cs = [c for c in r.cells if c]
            for c in cs:
                m = re.fullmatch(r'คาบที่\s*(\d)', cell_text(c).strip())
                if m:
                    hdr[int(m[1])] = (c[0] + c[2]) / 2
            full = ' '.join(cell_text(c) for c in cs)
            if 'โฮมรูม' in full and 'ลงชื่อ' not in full:
                drows.append(cs)
        cells = [(d, p, cell_text(c)) for d, cs in enumerate(drows) for p, x in hdr.items()
                 for c in cs if c[0] <= x <= c[2] and cell_text(c).strip()]
        res.append((len(drows), sorted(hdr), cells, re.sub(r'\s+', ' ', pg.get_text())[:150]))
    return res


def rooms_of(s):
    m = re.search(r'ม\.?\s*(\d/\d(?:\s*,\s*\d/\d)*)', s)
    return sorted(re.findall(r'\d/\d', m[1])) if m else []


def main():
    td, tp = [x for x in from_docx(TDOC) if x[1]], from_pdf(TPDF)
    sd, sp = [x for x in from_docx(SDOC) if x[1]], from_pdf(SPDF)
    print('ครู docx/pdf', len(td), len(tp), 'ห้อง docx/pdf', len(sd), len(sp))
    for nd, h, _, t in tp + sp:
        if nd != 5 or len(h) < 7:
            print('PDF?', nd, h, t)
    teachers, lessons, fixed, seen = [], [], [], set()
    for (h, cells), (_, _, pc, pt) in zip(td, tp):
        m = re.search(r'ผู้สอน\s*:\s*(.+?)\s*รวม\s*(\d+)', h)
        name, total = m[1].strip(), int(m[2])
        dk = {(d, p): (CODE.findall(' '.join(l)), rooms_of(l[-1])) for d, p, l in cells if CODE.search(' '.join(l))}
        pk = {(d, p): (CODE.findall(s), rooms_of(s)) for d, p, s in pc if CODE.search(s)}
        for k in sorted(set(dk) | set(pk)):
            if dk.get(k) != pk.get(k):
                print('DOCX≠PDF', name, k, dk.get(k), pk.get(k))
        do, po = {(d, p) for d, p, l in cells}, {(d, p) for d, p, s in pc}
        if do != po:
            print('occupied differs', name, do ^ po)
        if name in seen:
            print('หน้าซ้ำ', name)
            continue
        seen.add(name)
        ti = len(teachers)
        ti_name = re.sub(r'\s+', ' ', name)
        first = re.sub(r'^(นางสาว|นาย|นาง)', '', name).split()[0]
        teachers.append(dict(name=re.sub(r'\s+', ' ', name), total=total,
                             short='ครู' + first + (' (ทุน)' if 'ทุนบุญ' in name else '')))
        for d, p, l in cells:
            s = ' '.join(l)
            c = CODE.search(s)
            if c:
                r = rooms_of(l[-1])
                if not r or len(CODE.findall(s)) != 1:
                    print('ช่องผิดรูปแบบ', name, d, p, l)
                d, p = FIX.get((ti_name, d, p, c[0]), (d, p))
                lessons.append(dict(t=ti, d=d, p=p, code=c[0], subj=' '.join(l[1:-1]), rooms=r))
            else:
                fixed.append(dict(t=ti, d=d, p=p, text=s))
        n = len([1 for x in lessons if x['t'] == ti])
        nf = len([1 for x in fixed if x['t'] == ti and x['p'] < 8])
        print(f'{name}: วิชา {n} + กิจกรรม {nf} (ระบุ {total})')
    occ = defaultdict(list)
    for x in lessons:
        for r in x['rooms']:
            occ[(r, x['d'], x['p'])].append(x)
    for k, v in occ.items():
        if len(v) > 1:
            print('ห้องชนกัน', k, [(teachers[x['t']]['short'], x['code']) for x in v])
    cnt = 0
    for (h, cells), (_, _, pc, pt) in zip(sd, sp):
        r = (re.search(r'\d/\d', pt) or re.search(r'\d/\d', h))[0]
        dk = {(d, p): CODE.findall(' '.join(l)) for d, p, l in cells if CODE.search(' '.join(l))}
        pk = {(d, p): CODE.findall(s) for d, p, s in pc if CODE.search(s)}
        for k in set(dk) | set(pk):
            if dk.get(k) != pk.get(k):
                print('นร DOCX≠PDF', r, k, dk.get(k), pk.get(k))
        mine = {k[1:]: v for k, v in occ.items() if k[0] == r}
        for d, p, l in cells:
            c = CODE.search(' '.join(l))
            if not c:
                continue
            cnt += 1
            v = mine.pop((d, p), None)
            if not v:
                print('มีในตารางเรียน ไม่มีในตารางสอน', r, DAYS[d], p, l)
                continue
            x, sq = v[0], lambda s: re.sub(r'\s', '', s)
            if x['code'] != c[0] or sq(teachers[x['t']]['short']) != sq(l[-1]):
                print('ไม่ตรง', r, DAYS[d], p, l, '| ตารางสอน:', teachers[x['t']]['short'], x['code'], x['subj'])
        for k, v in mine.items():
            print('มีในตารางสอน ไม่มีในตารางเรียน', r, DAYS[k[0]], k[1], teachers[v[0]['t']]['short'], v[0]['code'])
        print(r, 'วิชา', len(dk), 'รวม', len(cells))
    print('lessons', len(lessons), 'ช่องตารางเรียน', cnt, 'กิจกรรม', len(fixed))
    json.dump(dict(teachers=teachers, lessons=lessons, fixed=fixed),
              open(os.path.join(HERE, 'data.json'), 'w', encoding='utf-8'), ensure_ascii=False)


main()
