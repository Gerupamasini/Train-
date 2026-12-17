"""Generate contact sheets and coarse comparison of *external visual* proportions."""
from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont
from spec import V
HERE=Path(__file__).resolve().parent
P=HERE.parents[1]/'models/ijn127/review'
def sheet(names, filename,title):
    w,h=300,264
    result=Image.new('RGB',(105+w*len(names),76+h*3),'#eef0f2')
    d=ImageDraw.Draw(result)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18)
    large=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',23)
    d.text((15,15),title,font=large,fill='#263238')
    for col,(key,label) in enumerate(names): d.text((105+col*w+8,48),label,font=font,fill='#263238')
    for row,k in enumerate(V):
        d.text((14,76+row*h+12),k.upper(),font=large,fill='#263238')
        for col,(key,label) in enumerate(names):
            im=Image.open(P/f'{k}_{key}.png').convert('RGB')
            im.thumbnail((w,h),Image.Resampling.LANCZOS)
            result.paste(im,(105+col*w+(w-im.width)//2,76+row*h+(h-im.height)//2))
    result.save(P/filename,quality=90,optimize=True)
def main():
    sheet([('drawing','Low oblique'),('side','Side'),('front','Front'),('rear','Rear'),('top','Top'),('high','High oblique')],'multiview.jpg','IJN twin mount / NEW independent exterior reconstruction')
    sheet([(f'stage{i}',v) for i,v in enumerate(['Blockout','Rounded shield + relief','Cloth / roof','Final visual pass'])],'iteration_renders.jpg','Four generated comparison stages (not historical source images)')
    # Source: manually read visible shell bounds from the small Pit-Road package
    # side illustration, excluding tube, pedestal and roof reinforcement. Pixel
    # bounds are approximate (about +/-2 px); C and A only. These are artwork
    # proportions, not physical specifications.
    source={'a':(79,40),'c':(86,37)}
    result={}
    for k,v in V.items():
        lo=v.lower; up=v.upper
        l=max(r[2] for r in lo+up)-min(r[1] for r in lo+up)
        h=max(r[0] for r in lo+up)-min(r[0] for r in lo+up)
        a=h/l
        result[k]={'model_visual_height_to_length':round(a,3)}
        if k in source:
            x,y=source[k];b=y/x
            result[k].update({'package_art_height_to_length_approx':round(b,3),'absolute_ratio_gap':round(abs(b-a),3),'precision':'illustrative manual estimate; source resolution low'})
        else:result[k]['precision']='no independent side illustration with unambiguous B2 identification'
    (P/'proportion_review.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
