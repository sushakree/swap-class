# รวม template + engine + data เป็นไฟล์เดียว เปิดได้โดยไม่ต้องใช้อินเทอร์เน็ต
import os
H = os.path.dirname(os.path.abspath(__file__))
rd = lambda f: open(os.path.join(H, f), encoding='utf-8').read()
s = rd('template.html').replace('/*ENGINE*/', rd('engine.js')).replace('/*DATA*/', rd('data.json'))
for f in ('index.html', 'ระบบแลกคาบสอน.html'):
    open(os.path.join(os.path.dirname(H), f), 'w', encoding='utf-8', newline='\n').write(s)
