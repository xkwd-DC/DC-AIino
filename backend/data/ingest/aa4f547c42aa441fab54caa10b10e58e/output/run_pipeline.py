"""复现M08的字段映射、单位转换、地理匹配和气候拼接。

需要项目后端Python依赖及相同的本地气候数据；不包含模型预测。
用法：python run_pipeline.py <原始表> [原始GeoJSON] [--output 输出CSV]
移动项目后可用 --backend-dir 指定后端目录。
"""
import argparse
import json
import sys
import pandas as pd
from pathlib import Path

MAPPING = json.loads('{"year": {"column": "年份", "confidence": 1, "matched_alias": "年份"}, "region_code": {"column": "县代码", "confidence": 1, "matched_alias": "县代码"}, "region_name": {"column": "县名", "confidence": 1, "matched_alias": "县名"}, "province": {"column": "省份", "confidence": 1, "matched_alias": "省份"}, "city": {"column": null, "confidence": 0, "matched_alias": ""}, "grain_output_t": {"column": "粮食产量(吨)", "confidence": 1, "matched_alias": "粮食产量"}, "sown_kha": {"column": null, "confidence": 0, "matched_alias": ""}, "yield_ton_per_ha": {"column": null, "confidence": 0, "matched_alias": ""}}')
UNITS = json.loads('{"grain_output_t": "吨", "sown_kha": "", "yield_ton_per_ha": ""}')
SOURCE_SHA256 = 'd39a79cde636f827b07694d787b324c1e1f932db015ad32a43fbd94532167dba'
MODE = 'china'
GEO_SHA256 = None

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('source', type=Path)
parser.add_argument('geo', nargs='?', type=Path)
parser.add_argument('--output', type=Path, default=Path(__file__).with_name('reproduced_panel.csv'))
parser.add_argument('--backend-dir', type=Path, default=Path('D:\\DC\\DC-AIino\\backend'))
args = parser.parse_args()
sys.path.insert(0, str(args.backend_dir))
from services import panel_cleaner, geo_climate

if panel_cleaner.sha256_of(args.source) != SOURCE_SHA256:
    parser.error('Source SHA256 differs from the uploaded statistics')
if MODE == 'custom':
    if args.geo is None:
        parser.error('Foreign mode requires the original GeoJSON path')
    if GEO_SHA256 and panel_cleaner.sha256_of(args.geo) != GEO_SHA256:
        parser.error('GeoJSON SHA256 differs from the uploaded geography')
df = panel_cleaner.read_table(args.source)
clean = panel_cleaner.apply_mapping(df, MAPPING, UNITS)
if MODE == 'china':
    matched, _ = panel_cleaner.match_china(clean)
    result, _ = panel_cleaner.attach_climate_china(matched)
else:
    result, _ = geo_climate.attach_climate_custom(clean, args.geo)
extra = [c for c in df.columns if c not in result.columns]
if extra:
    result = pd.concat([result, df[extra].reset_index(drop=True)], axis=1)
output = result[panel_cleaner.export_columns(result)]
output.to_csv(args.output, index=False, encoding='utf-8-sig')
print('rows =', len(output))
