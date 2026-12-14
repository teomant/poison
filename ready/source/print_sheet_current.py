"""One black-and-white landscape A4 sheet per player; six catalog profiles."""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import landscape,A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
import argparse
P=Path(__file__).resolve().parents[1]/'print'
F=Path('/usr/share/fonts/truetype/dejavu')
for name,fn in [('D','DejaVuSans.ttf'),('B','DejaVuSans-Bold.ttf')]: pdfmetrics.registerFont(TTFont(name,str(F/fn)))
PROFILES=[('8','DUEL',(3,2,2,1),5),('10','TRIO',(3,3,2,2),6),('12','MAIN',(4,4,2,2),6),('12_BALANCED','BALANCED',(4,3,3,2),6),('9','SHORT',(3,2,2,2),6),('15','LONG',(5,4,3,3),6)]

def page(c,tag,label,stages,ng):
    W,H=landscape(A4); L=9; R=288; TOP=201; N=sum(stages); A=[chr(65+i) for i in range(ng)]
    def txt(x,y,s,fs=8,b=False,center=False):
        c.setFillGray(0); c.setFont('B' if b else 'D',fs)
        (c.drawCentredString if center else c.drawString)(x*mm,y*mm,str(s))
    def line(x,y,x2,y2,width=.4,gray=.47):
        c.setStrokeGray(gray);c.setLineWidth(width);c.line(x*mm,y*mm,x2*mm,y2*mm)
    def shade(x,y,w,h,g=.94):
        c.setFillGray(g);c.rect(x*mm,y*mm,w*mm,h*mm,fill=1,stroke=0)
    def grid(x,y,widths,heads,rows,heights,breaks=(),fs=7):
        xx=[x]
        for w in widths:xx.append(xx[-1]+w)
        hh=7; bot=y-hh-sum(heights);shade(x,y-hh,sum(widths),hh)
        for j,h in enumerate(heads):
            for i,s in enumerate(h.split('\n')):
                yy=y-4.6 if '\n' not in h else y-2.7-i*2.9
                assert pdfmetrics.stringWidth(s,'B',fs)<widths[j]*mm-2, (s,widths[j]);txt((xx[j]+xx[j+1])/2,yy,s,fs,True,True)
        line(x,y,xx[-1],y,.65);line(x,y-hh,xx[-1],y-hh,.65);cur=y-hh
        for i,(row,h) in enumerate(zip(rows,heights)):
            if i in breaks:line(x,cur,xx[-1],cur,1.15,.22)
            for j,v in enumerate(row):
                if v:txt((xx[j]+xx[j+1])/2,cur-h/2-1,str(v),7.6,False,True)
            cur-=h;line(x,cur,xx[-1],cur,.4)
        for pos in xx:line(pos,y,pos,bot,.4)
        return bot
    txt(L,TOP,'ПИР ЧЕТЫРЁХ ПЕЧАТЕЙ',16,True)
    txt(110,TOP+0.4,f'{label} · {N} блюд · {ng} гостей',8,True)
    txt(188,TOP+0.4,'Код: __________  Игрок: ____  Печать: _____________',8)
    line(L,195,R,195,.7,.18)
    X=9; X2=177; LW=162; RW=111
    txt(X,190,'Блюда и аукционы',12,True);txt(X,185,'Впиши блюдо; отметь + если гость ел, − если нет.',8)
    txt(X2,190,'Личный заказ',12,True);txt(X2,185,'Кандидаты, исключения, выводы.',8)
    line(174,17,174,191,.55,.45)
    stage_rows=[];breaks=[]
    for i,k in enumerate(stages):
        if i:breaks.append(len(stage_rows))
        stage_rows.extend([['', ['I','II','III','IV'][i]]+['']*(ng+4) for _ in range(k)])
    for j,row in enumerate(stage_rows):row[0]=str(j+1)
    widths=[7,10,40]+[7.5]*ng+[35,25+(6-ng)*7.5]
    # 7+10+40+45+35+25 =162
    heights=[min(11.2,103/N)]*N
    end=grid(X,181,widths,['№','Стад.','Блюдо']+A+['Победители /\nставки','Мой эффект /\nрасход'],stage_rows,heights,breaks)
    y=end-6;txt(X,y,'Серебро по стадиям',10,True)
    end2=grid(X,y-3,[20,35,35,36,36],['Стадия','На входе','Получено','Расход','Остаток'],[[s,'','','',''] for s in ['I','II','III','IV']],[6]*4,fs=7.8)
    if end2>29:
        txt(X,end2-5,'Сделки и наблюдения за торгами',9,True)
        for yy in range(int(end2-10),19,-6):line(X,yy,X+LW,yy,.3,.65)
    roles=['Наниматель','Главная цель','Второстеп. I','Второстеп. II','Союзник']
    endr=grid(X2,181,[39,72],['Роль','Кандидаты / заметки'],[[s,''] for s in roles],[9]*5,fs=8)
    y=endr-6;txt(X2,y,'Гости и наблюдения',11,True);txt(X2,y-4.5,'Впиши имена; используй те же буквы слева.',7.7)
    endg=grid(X2,y-8,[9,29,73],['Код','Имя','Роли, интересы, заметки'],[[s,'',''] for s in A],[9]*ng,fs=7.6)
    txt(X2,endg-6,'Прочие заметки',10,True)
    for yy in range(int(endg-12),20,-6):line(X2,yy,R,yy,.3,.65)
    line(L,16,R,16,.6,.2)
    txt(L,11,'Мой эффект: +1 / −1 / 0; пусто — не выиграл. Итог гостя: ≤0 невредим, 1 пострадал, ≥2 погиб.',7.3)
    txt(X2,11,'Очки (0 / 1 / 2+): главная 0/2/5; второстеп. 0/1/2; союзник 2/1/0.',7.1)
    txt(X2,7.5,'Наниматель погиб — заказ не оплачивается.',7.1,True)
    c.showPage()

def main():
    P.mkdir(exist_ok=True)
    combined=canvas.Canvas(str(P/'player_sheets_all_A4.pdf'),pagesize=landscape(A4));combined.setTitle('Пир четырёх печатей — все листы игрока')
    for tag,label,stages,ng in PROFILES:
        filename=f'player_sheet_{tag}_A4.pdf' if tag!='12_BALANCED' else 'player_sheet_12_A4_BALANCED.pdf'
        c=canvas.Canvas(str(P/filename),pagesize=landscape(A4));c.setTitle(f'Пир четырёх печатей — {label}');page(c,tag,label,stages,ng);c.save();page(combined,tag,label,stages,ng)
    combined.save()
if __name__=='__main__':main()
