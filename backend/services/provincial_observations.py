"""Read published provincial observations from the panel frozen for v12."""
import hashlib
import io
from pathlib import Path

import pandas as pd

from services import provincial_v12


PANEL = Path(__file__).resolve().parents[2] / 'data/interim/provincial_v12/panel.parquet'


def observations():
    protocol = provincial_v12.read_json('protocol.json')
    content = PANEL.read_bytes()
    if hashlib.sha256(content).hexdigest() != protocol['panel_sha256']:
        raise RuntimeError('省级面板哈希不匹配')

    columns = ['province_code', 'province', 'year', 'yield_kg_ha', 'grain_area_kha',
               'grain_production_10kt', 'arithmetic_consistent', 'source_url']
    panel = pd.read_parquet(io.BytesIO(content), columns=columns)
    samples = provincial_v12.read_json('samples.json')
    validated = {(row['province_code'], row['year']) for row in samples}
    rows = panel.sort_values(['province_code', 'year']).to_dict(orient='records')
    for row in rows:
        row['diagnosable'] = (row['province_code'], row['year']) in validated
    return {'version': protocol['version'], 'rows': rows}
