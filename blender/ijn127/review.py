"""Compose the rendered review sheets and manual-trace overlay.
No original copyrighted image is republished; source URLs are in REFERENCES.md.
"""
from pathlib import Path
import json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from fit import mask,project
from spec import Form,TRACE
HERE=Path(__file__).resolve().parent
OUT=HERE.parents[1]/"models"/"ijn127"/"review"
DATA=json.loads((HERE/"fit.json").read_text())
FONT="/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
def font(s):
    try:return ImageFont.truetype(FONT,s)
    except OSError:return ImageFont.load_default(size=s)
def tile(im,path,size,x,y):
    src=Image.open(path).convert("RGB")
    src.thumbnail((size,size),Image.Resampling.LANCZOS)
    im.paste(src,(x+(size-src.width)//2,y+(size-src.height)//2))
def sheet():
    keys=["a","b2","c"]; names=["A型","B型改二","C型"]
    views=[("drawing","外観図近似"),("side","側面"),("front","正面"),("rear","後方"),("top","上面")]
    S=300
    pic=Image.new("RGB",(5*S+100,3*(S+38)+100),"#f1f2f3");d=ImageDraw.Draw(pic)
    d.text((25,16),"三年式 12.7cm 連装砲 — 外観復元 / 5方向",font=font(28),fill="#202831")
    for i,(v,n) in enumerate(views):d.text((100+i*S+10,61),n,font=font(18),fill="#313a42")
    for j,k in enumerate(keys):
        y=93+j*(S+38);d.text((15,y+10),names[j],font=font(19),fill="#202831")
        for i,(v,_) in enumerate(views):tile(pic,OUT/f"{k}_{v}.png",S,100+i*S,y)
    pic.save(OUT/"multiview.jpg",quality=90,optimize=True)

    S=250;W=4*S+112
    pic=Image.new("RGB",(W,3*(S+40)+120),"#f6f7f8");d=ImageDraw.Draw(pic)
    d.text((22,16),"輪郭検証 — 3回の修正 / 正規化IoU",font=font(27),fill="#202831")
    d.text((22,52),"青:外観図の手動トレース  橙:モデル投影  重なり:灰緑",font=font(17),fill="#38444d")
    for j,k in enumerate(keys):
        y=92+j*(S+40);d.text((12,y+11),names[j],font=font(18),fill="#202831")
        target=mask(TRACE[k])
        for i,step in enumerate(DATA["history"][k]):
            model=mask(project(Form(**step["params"])))
            arr=np.full((*model.shape,3),248,np.uint8)
            arr[target]=[77,145,217];arr[model]=[237,151,69];arr[target&model]=[99,145,137]
            m=Image.fromarray(arr).resize((S,S),Image.Resampling.NEAREST)
            pic.paste(m,(110+i*S,y))
            d.text((110+i*S+12,y+S+3),f"Pass {i} | IoU {step['iou']*100:.1f}%",font=font(17),fill="#24323b")
    pic.save(OUT/"silhouette_review.jpg",quality=92,optimize=True)
    # Stage render contact sheet: real Blender renders, independent of analytical projection.
    S=230;pic=Image.new("RGB",(4*S+110,3*S+94),"#eef0f1");d=ImageDraw.Draw(pic)
    d.text((15,10),"各反復のBlenderレンダー（砲室のみ）",font=font(24),fill="#202831")
    for i in range(4):d.text((125+i*S,48),f"Pass {i}",font=font(17),fill="#202831")
    for j,k in enumerate(keys):
        y=80+j*S;d.text((10,y+8),names[j],font=font(18),fill="#202831")
        for i in range(4):tile(pic,OUT/f"{k}_stage{i}.png",S,110+i*S,y)
    pic.save(OUT/"iteration_renders.jpg",quality=88,optimize=True)
if __name__=="__main__":sheet()
