from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
from pathlib import Path
base=Path('/usr/share/fonts/truetype/dejavu')
for name,file in [('D','DejaVuSans.ttf'),('DB','DejaVuSans-Bold.ttf')]:pdfmetrics.registerFont(TTFont(name,str(base/file)))
out=Path(__file__).resolve().parent.parent/'print/player_sheet_A4.pdf'
c=canvas.Canvas(str(out),pagesize=A4); W,H=A4
x=10*mm; w=W-2*x; y=H-11*mm
def text(x,y,s,size=8,b=False):c.setFillColorRGB(0,0,0);c.setFont('DB' if b else 'D',size);c.drawString(x,y,s)
def line(x1,y1,x2,y2):c.setStrokeColorRGB(.35,.35,.35);c.setLineWidth(.45);c.line(x1,y1,x2,y2)
def section(t):
 global y
 text(x,y,t,10,True);y-=4*mm
def grid(headers, widths, rows, height):
 global y
 xs=[x]
 for a in widths:xs.append(xs[-1]+a*w)
 h=6*mm;c.setFillColorRGB(.94,.94,.94);c.rect(x,y-h,w,h,stroke=0,fill=1)
 for i,t in enumerate(headers):text(xs[i]+2*mm,y-4*mm,t,7.3,True)
 top=y;y-=h;line(x,y,x+w,y)
 for row in rows:
  for i,t in enumerate(row):text(xs[i]+2*mm,y-4*mm,str(t),8)
  y-=height;line(x,y,x+w,y)
 for xx in xs:line(xx,top,xx,y)
 line(x,top,x+w,top);y-=5*mm
text(x,y,'ПИР ЧЕТЫРЁХ ПЕЧАТЕЙ',17,True);y-=6*mm
text(x,y,'Личный лист · держите тайные записи при себе',9);y-=8*mm
text(x,y,'Код: ____________________    Игрок: ______    Печать: __________________________',9);y-=8*mm
section('1. Торги и мои действия')
text(x,y,'+1 / −1 / 0 — тайный эффект; прочерк — не выиграл место. Гости: A–F.',8);y-=3*mm
grid(['№','Блюдо','Моя ставка','Мой эффект','Кто торговался / победители и ставки','Кто ел'],[.055,.22,.12,.12,.35,.135],[[f'{(i-1)//3+1}.{(i-1)%3+1}','','','','',''] for i in range(1,13)],9*mm)
section('2. Серебро по стадиям · остаток сгорает')
grid(['Стадия','Получено','Потрачено / сделки','Остаток'],[.14,.18,.45,.23],[[i,35,'',''] for i in range(1,5)],6*mm)
section('3. Подозрения и личные цели')
grid(['Наниматель','Главная цель','Цель 2','Цель 3','Союзник'],[.2]*5,[['','','','','']],12*mm)
section('4. Заметки: чужие печати, сделки, подозрения')
for _ in range(4):line(x,y-5*mm,x+w,y-5*mm);y-=6*mm
text(x,y-2*mm,'Финал: ≤0 здоров · 1 пострадал · ≥2 погиб. При гибели нанимателя — проигрыш.',7.6)
c.showPage();c.save(); print(out,y/mm)
