"""Build labelled synthetic variants from the reviewed KaTeX screenshots."""
import argparse
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--renders',default='output/formula-ocr')
    args=parser.parse_args()
    target=ROOT/'evaluation/formula-ocr'; (target/'images').mkdir(exist_ok=True)
    cases=json.loads((target/'cases.json').read_text(encoding='utf-8'))
    rows=[]
    for case in cases:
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
        if case['id'] in ('matrix','inverse','row-operation','fraction','holdout-dot','holdout-row'):
            transparent=Image.new('RGBA',image.size,(0,0,0,0))
            transparent.putalpha(image.convert('L').point(lambda x:255-x))
            variants['transparent']=transparent
        for name,variant in variants.items():
            identity=case['id']+'-'+name
            path='images/'+identity+'.png'; variant.save(target/path)
            rows.append({**case,'id':identity,'image':path,'variant':name,'source':'synthetic',
                         'accepted':accepted,'required':case['id'] not in ('matrix','det-bars','augmented','diagonal','holdout-quadratic','holdout-system','holdout-matrix') or (case['id']=='holdout-matrix' and name=='clean')})
    (target/'manifest.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Prepared {len(rows)} synthetic images.')


if __name__=='__main__': main()
