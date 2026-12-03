"""Corrected provincial research contract; no legacy risk or intervention gains."""
import io
import hashlib
import json
import zipfile

from flask import Blueprint, request, send_file

from api import envelope
from limiter import limiter
from services import provincial_v12 as service
from services.provincial_observations import observations

v12_bp = Blueprint('provincial_v12',__name__,url_prefix='/api/v12')


@v12_bp.errorhandler(RuntimeError)
@v12_bp.errorhandler(FileNotFoundError)
def unavailable(_error):
    return envelope(error=dict(code=503,message='研究产物完整性检查失败，已停止服务'),status=503)


@v12_bp.get('/catalog')
@limiter.limit('500/hour')
def catalog():
    return envelope(service.catalog())


@v12_bp.get('/evaluation')
@limiter.limit('500/hour')
def evaluation():
    return envelope(service.read_json('metrics.json'))


@v12_bp.post('/predict')
@limiter.limit('100/hour')
def predict():
    try:
        return envelope(service.predict(request.get_json(silent=True)))
    except ValueError as exc:
        return envelope(error=dict(code=400,message=str(exc)),status=400)
    except (RuntimeError,FileNotFoundError):
        return envelope(error=dict(code=503,message='研究产物完整性检查失败，已停止推理'),status=503)


@v12_bp.get('/repro-bundle')
@limiter.limit('30/hour')
def bundle():
    output = io.BytesIO()
    root = service.DIRECTORY.parents[2]
    files = {}
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
        def include(path, name):
            payload = path.read_bytes()
            archive.writestr(name, payload)
            files[name] = hashlib.sha256(payload).hexdigest()

        for path in sorted(service.DIRECTORY.iterdir()):
            if path.is_file() and path.suffix in {'.csv','.json','.md'}:
                include(path,'models/'+path.name)
        for name in ('scripts/train_provincial_v12.py','scripts/data/rebuild_provincial_v12.py',
                     'data/interim/provincial_v12/official_targets.csv','data/interim/provincial_v12/manifest.json',
                     'data/interim/provincial_v12/panel.parquet',
                     'data/interim/province_centroids.csv','data/interim/nasa_power_annual.csv',
                     'data/interim/paper_panel_v3.parquet','docs/provincial-v12.md',
                     'requirements-provincial-v12.txt'):
            include(root/name,name)
        for year in range(2011,2024):
            name = f'data/raw/nbs_grain_bulletins_v12/{year}.html'
            include(root/name,name)
        archive.writestr('bundle_manifest.json',json.dumps(files,indent=2))
    output.seek(0)
    return send_file(output,mimetype='application/zip',as_attachment=True,download_name='provincial-v12-repro.zip')


@v12_bp.get('/observations')
@limiter.limit('500/hour')
def provincial_observations():
    return envelope(observations())
