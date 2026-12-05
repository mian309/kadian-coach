"""Build labelled synthetic variants from the reviewed KaTeX screenshots."""
import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--renders',default='output/formula-ocr')
    parser.add_argument('--plain-font',default='C:/Windows/Fonts/arial.ttf',help='Arial TTF path used for the original plain-font regression')
    args=parser.parse_args()
    target=ROOT/'evaluation/formula-ocr'; (target/'images').mkdir(exist_ok=True)
    cases=json.loads((target/'cases.json').read_text(encoding='utf-8'))
    rows=[]
    for case in cases:
        if case.get('plain_text'):
            image=Image.new('RGB',(1100,220),'white')
            ImageDraw.Draw(image).text((30,65),case['plain_text'],font=ImageFont.truetype(args.plain_font,44),fill='black')
        else:
            with Image.open(ROOT/args.renders/(case['id']+'.png')) as source:
                image=source.convert('RGB')
        accepted=[]
        if case['id']=='fraction':
            accepted=[r'A^{-1}={\frac{1}{\det(A)}}\operatorname{adj}(A)']
        elif case['id']=='holdout-fraction':
            accepted=[r'\lambda={\frac{3-{\sqrt{5}}}{2}}']
        elif case['id']=='holdout-matrix':
            accepted=[r'B=\left[\begin{array}{cc}{{-1}}&{{0}}\\{{2}}&{{5}}\end{array}\right]']
        variants={'clean':image,'small':image.resize((image.width//2,image.height//2),Image.Resampling.LANCZOS)}
        for name,scale in case.get('scales',{}).items():
            variants[name]=image.resize((round(image.width*scale),round(image.height*scale)),Image.Resampling.BICUBIC)
        if case['id']=='quadratic':
            variants['tiny']=image.resize((round(image.width*.4),round(image.height*.4)),Image.Resampling.BICUBIC)
            variants['large']=image.resize((round(image.width*1.25),round(image.height*1.25)),Image.Resampling.BICUBIC)
        if case['id'] in ('matrix','inverse','row-operation','fraction','holdout-dot','holdout-row'):
            transparent=Image.new('RGBA',image.size,(0,0,0,0))
            transparent.putalpha(image.convert('L').point(lambda x:255-x))
            variants['transparent']=transparent
        for name,variant in variants.items():
            identity=case['id']+'-'+name
            path='images/'+identity+'.png'; variant.save(target/path)
            aliases=accepted
            if case['id']=='quadratic' and name=='large':
                aliases=[r'q(\mathbf{x})=x_1^2-2x_1x_2+\mathbf{3}x_2^2',
                         r'q(\mathbf{x})=x_1^2-2x_1x_2+{\bf3}x_2^2']
            rows.append({**case,'id':identity,'image':path,'variant':name,'source':'synthetic',
                         'accepted':aliases,'required':case['id'] not in ('matrix','det-bars','augmented','diagonal','holdout-quadratic','holdout-system','holdout-matrix','plain-det') or (case['id']=='holdout-matrix' and name=='clean')})
            if 'required_variants' in case:
                rows[-1]['required']=name in case['required_variants']
    (target/'manifest.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Prepared {len(rows)} synthetic images.')


if __name__=='__main__': main()
