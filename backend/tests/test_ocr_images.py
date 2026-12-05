import io
from PIL import Image, ImageDraw
from test_api import client, identity
import pytest
from coach.providers import recognize
from coach.image_utils import opaque_image


def test_upload_composites_transparent_formula_on_white(client):
    image=Image.new('RGBA',(100,60),(0,0,0,0))
    ImageDraw.Draw(image).rectangle((20,20,80,24),fill=(0,0,0,255))
    raw=io.BytesIO(); image.save(raw,'PNG')
    headers=identity(client)
    uploaded=client.post('/api/uploads',headers=headers,files={'file':('formula.png',raw.getvalue(),'image/png')})
    assert uploaded.status_code==200
    response=client.get('/api/uploads/'+uploaded.json()['id']+'/image',headers=headers)
    with Image.open(io.BytesIO(response.content)) as stored:
        assert stored.getpixel((0,0))==(255,255,255)
        assert stored.getpixel((25,22))==(0,0,0)


@pytest.mark.parametrize('color',['white','black'])
def test_blank_formula_is_rejected_before_model_loading(tmp_path,color):
    path=tmp_path/'blank.png'
    Image.new('RGB',(120,80),color).save(path)
    with pytest.raises(ValueError,match='没有可辨认的笔画'):
        recognize(str(path),'formula')


def test_subpixel_formula_crop_has_actionable_error(tmp_path):
    path=tmp_path/'formula.png'
    image=Image.new('RGB',(120,80),'white')
    ImageDraw.Draw(image).rectangle((10,10,40,40),fill='black'); image.save(path)
    with pytest.raises(ValueError,match='没有可辨认的笔画'):
        recognize(str(path),'formula',[0,0,.001,.001])


def test_formula_scaling_preserves_negative_sign_and_decimal_point():
    pytest.importorskip('cv2')
    from coach.formula_images import normalize_formula_image
    image=Image.new('RGB',(220,100),'white'); draw=ImageDraw.Draw(image)
    # Three glyphs, a minus and a decimal dot. Never erase small components.
    for x in (30,70,110): draw.rectangle((x,30,x+15,59),fill='black')
    draw.rectangle((145,43,165,46),fill='black')
    draw.rectangle((180,56,183,59),fill='black')
    result,meta=normalize_formula_image(image)
    import cv2,numpy as np
    count,_,stats,_=cv2.connectedComponentsWithStats((np.array(result.convert('L'))<160).astype('uint8'),8)
    assert count-1==5
    assert not meta['matrix_like']
    assert max(stats[1:,3])<30
    import json
    json.dumps(meta)  # The result is persisted to SQL JSON and returned by the API.


def test_matrix_delimiters_do_not_split_rows():
    pytest.importorskip('cv2')
    from coach.formula_images import normalize_formula_image
    image=Image.new('RGB',(180,160),'white'); draw=ImageDraw.Draw(image)
    for x in (10,160): draw.rectangle((x,10,x+2,145),fill='black')
    for x in (35,85):
        for y in (30,90): draw.rectangle((x,y,x+15,y+29),fill='black')
    result,meta=normalize_formula_image(image)
    assert meta['matrix_like']
    assert result.width>0 and result.height>0


def test_single_tall_system_delimiter_preserves_multiline_structure():
    pytest.importorskip('cv2')
    from coach.formula_images import normalize_formula_image
    image=Image.new('RGB',(180,160),'white'); draw=ImageDraw.Draw(image)
    draw.line((10,10,10,145),fill='black',width=3)
    for x in (35,85):
        for y in (30,90): draw.rectangle((x,y,x+15,y+29),fill='black')
    _,meta=normalize_formula_image(image)
    assert meta['matrix_like'] and not meta['applied']


def test_tiny_glyphs_do_not_promote_an_upsampled_candidate():
    pytest.importorskip('cv2')
    from coach.formula_images import normalize_formula_image
    image=Image.new('RGB',(90,30),'white'); draw=ImageDraw.Draw(image)
    for x in (10,25,40): draw.rectangle((x,10,x+4,16),fill='black')
    _,meta=normalize_formula_image(image)
    assert not meta['applied']


def test_palette_transparency_keeps_white_background_and_negative_stroke():
    image=Image.new('P',(60,40),0)
    image.putpalette([0,0,0,0,0,0]+[0,0,0]*254)
    image.info['transparency']=0
    ImageDraw.Draw(image).rectangle((15,18,45,21),fill=1)
    result=opaque_image(image)
    assert result.getpixel((0,0))==(255,255,255)
    assert result.getpixel((20,20))==(0,0,0)


def test_ocr_job_reports_blank_crop_instead_of_missing_model(client):
    from coach.providers import run_ocr_job
    from coach.storage import Job
    from pathlib import Path
    headers=identity(client)
    raw=io.BytesIO(); Image.new('RGB',(100,100),'white').save(raw,'PNG')
    upload=client.post('/api/uploads',headers=headers,files={'file':('blank.png',raw.getvalue(),'image/png')}).json()
    job=client.post('/api/uploads/'+upload['id']+'/recognize',headers=headers,json={'mode':'formula'}).json()
    with client.app.state.db() as db:
        data_dir=Path(db.get_bind().url.database).parent
    run_ocr_job(job['id'],str(data_dir))
    result=client.get('/api/jobs/'+job['id'],headers=headers).json()
    assert result['status']=='failed'
    assert '没有可辨认的笔画' in result['error']


def test_evaluation_never_normalizes_away_wrong_symbols_or_matrix_cells():
    import importlib.util
    from pathlib import Path
    path=Path(__file__).resolve().parents[2]/'scripts/evaluate_formula_ocr.py'
    spec=importlib.util.spec_from_file_location('formula_metrics',path)
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    normalize=module.canonical_latex
    assert normalize(r'\operatorname*{det}(A)\neq0')==normalize(r'\det(A)\ne0')
    assert normalize(r'\begin{array}{cc}1&2\\ 0&3\end{array}')==normalize(r'\begin{array}{cc}1&2\\0&3\end{array}')
    for left,right in [(r'A^{-1}',r'A^{1}'),(r'x_1^2',r'x_2^2'),('A=1','A=I'),('x=0.5','x=05'),
                       (r'A\mathbf{x}=\lambda\mathbf{x}',r'4\mathbf{x}=\lambda\mathbf{x}'),
                       (r'\begin{pmatrix}1&2\\0&3\end{pmatrix}',r'\begin{pmatrix}1&0\\2&3\end{pmatrix}')]:
        assert normalize(left)!=normalize(right)
