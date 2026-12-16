from pathlib import Path
import pandas as pd
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
import json
out=Path('reports/research')
for font,suffix in [('regular',''),('bold','-Bold')]:
    pdfmetrics.registerFont(TTFont(font,'/usr/share/fonts/truetype/dejavu/DejaVuSans'+suffix+'.ttf'))
doc=Canvas(str(out/'UzPaC-40.pdf'),pagesize=(595,842),invariant=True)
doc.setTitle('UzPaC • 40 vazifa')
items=[[v.strip() for v in x.split('|')[1:-1]] for x in (out/'README.md').read_text().splitlines() if x.startswith('| ')][1:]
assert len(items)==40
d=pd.read_csv(out/'daily.csv')
a=pd.read_csv(out/'blocked.csv')
results=json.loads((out/'results.json').read_text())
def line(x,y,s,size=10,font='regular',color='#173650'):
    doc.setFillColor(color)
    doc.setFont(font,size)
    doc.drawString(x,y,s)
    assert x+pdfmetrics.stringWidth(s,font,size)<570,s
for page in range(4):
    line(32,800,'UzPaC    /    17.12.2026',11,'bold','#08665e')
    line(512,800,f'{page+1} / 4')
    line(32,753,['Tabiiy arxivlar','Kuzatuvlar va manbalar','Yodgorliklar va iqlim','Modellar va platforma'][page],22,'bold')
    text=['G‘or izotoplari va elementlaridan aniq harorat yoki yog‘in chiqarilmadi.',
          f'ERA5 bilan kamida bir ko‘rsatkichni solishtirish mumkin bo‘lgan joylar soni {d[d.n>0].site_id.nunique()} ta.',
          'Zamonaviy chang namunalari bilan sinovda harorat xatosi %.2f °C bo‘ldi. Bu qadimgi davr uchun kafolat bermaydi.'%results['TUSDB']['MAAT [°C]']['rmse'],
          'Qurg‘oqchilik indeksi uchun %d sinovda model xatosi %.3f, tarixiy o‘rtacha xatosi %.3f bo‘ldi.'%(len(a),*((((a[k]-a.observed_index)**2).mean())**.5 for k in ['estimate','mean']))][page]
    for j,t in enumerate(simpleSplit(text,'regular',10,522)):line(32,722-14*j,t)
    for i,(number,title,status,detail) in enumerate(items[10*page:10*page+10]):
        y=665-61*i
        line(32,y,number,11,'bold','#08665e')
        line(63,y,title,11,'bold')
        line(493,y,status,9,'bold','#92540b')
        lines=simpleSplit(detail,'regular',9.5,492)
        assert len(lines)<=2
        for j,t in enumerate(lines):line(63,y-17-13*j,t,9.5)
        doc.setStrokeColorRGB(.86,.9,.91)
        doc.line(32,y-41,560,y-41)
    line(32,35,'UzPaC   /   Tekshiruv hisoboti     •     Dastlabki natijalar     •     Manbalar va usullar README.md faylida',8)
    doc.showPage()
doc.save()
