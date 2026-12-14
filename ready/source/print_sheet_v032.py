"""Printable, black-and-white, landscape A4. One sheet per player."""
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4,landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
from pathlib import Path
root=Path(__file__).resolve().parent.parent/'print';root.mkdir(exist_ok=True)
base=Path('/usr/share/fonts/truetype/dejavu')
for k,f in [('D','DejaVuSans.ttf'),('DB','DejaVuSans-Bold.ttf')]:pdfmetrics.registerFont(TTFont(k,str(base/f)))

def sheet(n):
 c=canvas.Canvas(str(root/f'player_sheet_{n}_A4.pdf'),pagesize=landscape(A4));W,H=landscape(A4);L=9*mm;R=W-L;w=R-L
 c.setTitle('Пир четырёх печатей — личный лист игрока')
 def t(x,y,s,size=8,b=False):c.setFont('DB' if b else 'D',size);c.setFillColorRGB(0,0,0);c.drawString(x,y,s)
 def ln(x1,y1,x2,y2):c.setStrokeColorRGB(.38,.38,.38);c.setLineWidth(.45);c.line(x1,y1,x2,y2)
 def grid(x,y,width,headers,fractions,rows,h,fs=7.6):
  xx=[x]
  for f in fractions:xx.append(xx[-1]+width*f)
  hh=6.5*mm;c.setFillColorRGB(.92,.92,.92);c.rect(x,y-hh,width,hh,stroke=0,fill=1)
  for i,s in enumerate(headers):t(xx[i]+1.6*mm,y-4.4*mm,s,fs,True);assert pdfmetrics.stringWidth(s,'DB',fs)<xx[i+1]-xx[i]-2.3*mm,(s,n)
  bottom=y-hh-len(rows)*h;ln(x,y,x+width,y);ln(x,y-hh,x+width,y-hh)
  for i,row in enumerate(rows):
   y0=y-hh-i*h
   for j,v in enumerate(row):t(xx[j]+1.7*mm,y0-4.1*mm,str(v),8)
   ln(x,y0-h,x+width,y0-h)
  for p in xx:ln(p,y,p,bottom)
  return bottom
 y=H-11*mm;t(L,y,'ПИР ЧЕТЫРЁХ ПЕЧАТЕЙ',17,True);t(L+112*mm,y,'Код: __________________    Игрок: ____    Печать: __________________________',10);y-=5.5*mm
 t(L,y,'Личный лист · держите тайные записи при себе · +1 / −1 / 0 — мой эффект; «—» = не выиграл. В = выкуп двухместной подачи.',8.5);y-=4*mm
 widths=[.033,.043,.20,.083,.075,.19,.245,.131]
 rowh={9:9.0,12:7.0,15:5.8}[n]*mm
 y=grid(L,y,w,['№','Стад.','Блюдо','Моя ставка','Эффект / В','Победители / цена','Кто торговался / сделки / подозрения','Кто ел (A–F)'],widths,[[i,'','','','','','',''] for i in range(1,n+1)],rowh);y-=5*mm
 half=(w-5*mm)*.5;right=L+half+5*mm;t(L,y,'Серебро по стадиям',10,True);t(right,y,'Кого подозреваю: цели и наниматель',10,True);y-=3*mm
 b=grid(L,y,half,['Стад.','На входе','Получено','Расход / сделки','Остаток','Перенос'],[.10,.16,.17,.25,.16,.16],[[i,'','','','',''] for i in range(1,5)],6*mm,7.3)
 a=grid(right,y,half,['Наниматель','Главная','Цель 2','Цель 3','Союзник'],[.2]*5,[['','','','','']],10*mm)
 t(right,a-5*mm,'Итог гостей (заполнять только в финале)',8,True)
 b2=grid(right,a-7*mm,half,['A','B','C','D','E','F'],[1/6]*6,[['']*6],5.5*mm)
 y=min(b,b2)-5*mm;t(L,y,'Свободные заметки: чужие печати, обещания, выводы, предполагаемые действия',9,True);y-=2*mm
 while y-6*mm>12*mm:ln(L,y-5*mm,R,y-5*mm);y-=6*mm
 t(L,8*mm,'Финал: ≤0 здоров · 1 пострадал · ≥2 погиб. Наниматель погиб — заказ не оплачивается. Остаток денег учитывается по правилам выбранного сценария.',7.7)
 c.showPage();c.save()
for n in (9,12,15):sheet(n)
