from pathlib import Path
import json
from test_visual import FEATURES
ROOT=Path(__file__).resolve().parent.parent/'assets'
ROOT.mkdir(exist_ok=True)
manifest={}
def save(kind,key,art,view_box="0 0 160 200"):
 d=ROOT/kind;d.mkdir(exist_ok=True); name=f'{len(manifest.setdefault(kind,{}))+1:02}.svg'; (d/name).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_box}">{art}</svg>\n');manifest[kind][key]=f'{kind}/{name}'
for i,key in enumerate('abcdef'):
 skin=['#e1bc95','#efcda6','#c99a75','#e4b592','#d4a781','#efc5a2'][i]; face=[54,58,62,55,60,57][i]; eyes=[-2,0,3,-1,2,-3][i]; brow=['M60 68l12 -3 M88 65l12 3','M60 67h12 M88 67h12'][i%2]
 save('face',key,f'<path d="M{80-face//2} 58Q80 20 {80+face//2} 58L110 87Q104 110 80 114Q56 110 50 87Z" fill="{skin}" stroke="#393330" stroke-width="2"/><path d="M49 61Q51 28 80 30Q110 30 111 62L102 53Q80 45 58 53Z" fill="#302928"/><path d="{brow}" stroke="#302928" stroke-width="2" fill="none"/><circle cx="66" cy="{77+eyes}" r="2.8"/><circle cx="94" cy="{77+eyes}" r="2.8"/><path d="M80 79l-3 11h6 M70 99Q80 {96+i} 90 99" fill="none" stroke="#6e443b" stroke-width="1.8"/>'+(['','<path d="M61 96Q80 89 99 96Q91 103 80 97Q69 103 61 96Z" fill="#302928"/>','<path d="M68 103Q80 126 92 103L80 114Z" fill="#302928"/>'][i%3]))
for key, name in [('g', '07.svg'), ('h', '08.svg')]:
    if (ROOT/'face'/name).exists():
        manifest['face'][key] = f'face/{name}'
colors=['#a64036','#395b87','#e9e3d4','#42715b','#35353b']
for k,c in zip(FEATURES['robe'][1],colors):save('robe',k,f'<path d="M20 194L29 137Q43 116 66 111L80 127 94 111Q119 116 131 137L140 194Z" fill="{c}" stroke="#463a32" stroke-width="2"/><path d="M67 112L91 144 80 194M94 112L72 145" stroke="#bda375" stroke-width="4" fill="none"/>')
for k,a in zip(FEATURES['hat'][1],['<path d="M52 43L57 10H103L108 43Z" fill="#343039" stroke="#bda375" stroke-width="2"/>','<path d="M48 45Q48 13 80 13Q112 13 112 45Z" fill="#343039" stroke="#bda375" stroke-width="2"/>','<path d="M49 45L46 19 65 31 80 11 95 31 114 19 111 45Z" fill="#bc9646" stroke="#694c2b" stroke-width="2"/>','']):save('hat',k,a)
EMBLEMS = {
    'дракон': '<path d="M11 35c5 6 15 2 15-4 0-4-4-7-8-6-5 1-7 4-11 1 3 0 5-2 5-5 0-6 6-10 12-8l5 2 8-1-3-4 5 1m-10 4-2-6-4-3m5 17c6-3 9-2 12 1-5 2-9 1-12-1m-8 16 5 4" fill="none" stroke="#ffe6af" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><circle cx="24" cy="17" r="1.6" fill="#ffe6af"/>',
    'журавль': '<path d="M10 26c4-1 8-4 12-2l4 2c5-2 8-6 7-12-.5-3 2-6 5-6l4 2-5 1c-1 5 1 10-2 15-3 6-9 8-15 7l-8-2-6 1 4-6Z" fill="#ffe6af"/><path d="M20 31l-4 8m8-7 3 8m-16-3 5 2m11 1 5-1m-19-11c5 0 8 0 11-3" fill="none" stroke="#ffe6af" stroke-width="2" stroke-linecap="round"/><path d="M15 27c5 1 8 0 11-3" fill="none" stroke="#5b3e33" stroke-width="1.5"/><circle cx="38" cy="9.6" r="1" fill="#5b3e33"/>',
    'тигр': '<path d="M9 20 8 11l9 3c4-2 10-2 14 0l9-3-1 9c2 5 1 11-3 15-4 4-8 6-12 7-4-1-8-3-12-7-4-4-5-10-3-15Z" fill="#ffe6af"/><path d="M24 15v8m-6-6 2 5m10-5-2 5m-14 1 5 2m15-2-5 2m-16 4 6 2m16-2-6 2m-7-3 2 2 2-2m-2 2v4m-5 0 5 2 5-2" fill="none" stroke="#5b3e33" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
    'лотос': '<path d="M24 34c-7-4-9-12 0-24 9 12 7 20 0 24Zm0 0C12 33 8 26 8 19c7 1 11 4 13 8m3 7c12-1 16-8 16-15-7 1-11 4-13 8M7 34c5 5 11 7 17 7s12-2 17-7" fill="none" stroke="#ffe6af" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>',
}
for k, a in EMBLEMS.items():
    save("emblem", k, a, "0 0 48 48")
for k,a in zip(FEATURES['jewel'][1],['<circle cx="52" cy="136" r="6" fill="#d7b56d" stroke="#674e2f"/>','<path d="M36 171l17 4" stroke="#e1c17f" stroke-width="6"/>','<path d="M63 110Q80 144 97 110" fill="none" stroke="#d7b56d" stroke-width="4"/>','']):save('jewel',k,a)
for k,a in zip(FEATURES['item'][1],['<path d="M80 184L43 146Q80 124 117 146Z" fill="#d8c39b" stroke="#524439" stroke-width="2"/><path d="M80 184L65 140M80 184L95 140" stroke="#8d7353"/>','<rect x="43" y="163" width="74" height="15" rx="5" fill="#dbc59a" stroke="#524439" stroke-width="2"/>','<path d="M58 164H102Q98 184 80 184Q62 184 58 164Z" fill="#d5b171" stroke="#524439" stroke-width="2"/>','']):save('item',k,a)
banner_colors=['#bb9443','#a9adae','#795078','#34333a']
for k,c in zip(FEATURES['banner'][1],banner_colors):save('banner',k,f'<path d="M7 10H36V110L22 122 7 110Z" fill="{c}" stroke="#5e4b39" stroke-width="2"/><path d="M2 10H41" stroke="#5e4b39" stroke-width="3"/>')
(ROOT/'manifest.json').write_text(json.dumps({'viewBox':'0 0 160 200','layer_order':['emblem','banner','robe','face','hat','jewel','item'],'swatches':{'robe':dict(zip(FEATURES['robe'][1],colors)),'banner':dict(zip(FEATURES['banner'][1],banner_colors))},'layers':manifest,'notes':'SVG prototype; absent values are transparent. Hidden features should not be rendered. Labels mandatory.'},ensure_ascii=False,indent=2))
print(sum(map(len,manifest.values())),'SVG layers')
