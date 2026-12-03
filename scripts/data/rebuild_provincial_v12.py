"""Build an auditable grain-yield panel; never overwrite legacy v3/v4.

Use published yield directly, with area/output from the SAME bulletin vintage.
Fetch is opt-in. Original HTML and per-row arithmetic checks are retained.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'data/raw/nbs_grain_bulletins_v12'
OUT = ROOT / 'data/interim/provincial_v12'
URLS = {
    2011: 'https://www.stats.gov.cn/english/NewsEvents/201112/t20111205_26536.html',
    2012: 'http://cn.chinagate.cn/economics/2012-12/03/content_27291108.htm',
    2013: 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1898413.html',
    2014: 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1898640.html',
    2015: 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1898979.html',
    2016: 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1899351.html',
    2017: 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1899753.html',
    2018: 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1900173.html',
    2019: 'https://www.stats.gov.cn/xxgk/sjfb/zxfb2020/201912/t20191206_1767560.html',
    2020: 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1900927.html',
    2021: 'https://www.stats.gov.cn/xxgk/sjfb/zxfb2020/202112/t20211206_1825071.html',
    2022: 'https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1901673.html',
    2023: 'https://www.stats.gov.cn/sj/zxfb/202312/t20231211_1945417.html',
}
ENGLISH = ['Beijing', 'Tianjin', 'Hebei', 'Shanxi', 'Inner Mongolia', 'Liaoning',
           'Jilin', 'Heilongjiang', 'Shanghai', 'Jiangsu', 'Zhejiang', 'Anhui',
           'Fujian', 'Jiangxi', 'Shandong', 'Henan', 'Hubei', 'Hunan', 'Guangdong',
           'Guangxi', 'Hainan', 'Chongqing', 'Sichuan', 'Guizhou', 'Yunnan',
           'Tibet', 'Shaanxi', 'Gansu', 'Qinghai', 'Ningxia', 'Xinjiang']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compact(value):
    return re.sub(r'\s+', '', value).replace(',', '').replace('，', '')


def parse_bulletin(path, year, provinces):
    soup = BeautifulSoup(path.read_bytes(), 'html.parser')
    aliases = {}
    for (_, p), en in zip(provinces.iterrows(), ENGLISH):
        name = re.sub(r'(壮族自治区|回族自治区|维吾尔自治区|自治区|省|市)$', '', p.province)
        aliases[compact(name)] = int(p.province_code)
        aliases[compact(en)] = int(p.province_code)
    rows = {}
    for tr in soup.find_all('tr'):
        cells = [compact(c.get_text(' ', strip=True)) for c in tr.find_all(['td', 'th'], recursive=False)]
        if len(cells) < 4 or cells[0] not in aliases:
            continue
        # 2018 onward bulletin order changed from area/yield/output to area/output/yield.
        try:
            a, b, c = [float(v) for v in cells[1:4]]
        except ValueError:
            continue
        if year >= 2018:
            area, production, target = a, b, c
        else:
            area, target, production = a, b, c
        code = aliases[cells[0]]
        if code in rows:
            previous = rows[code]
            if (area, target, production) != (previous['grain_area_kha'], previous['yield_kg_ha'], previous['grain_production_10kt']):
                raise ValueError(f'conflicting desktop/mobile source row: {year}/{code}')
            continue  # NBS publishes identical desktop/mobile article tables.
        # Propagate each cell's published precision, including integer-only 2018-20 tables.
        half = [.5 * 10 ** (-len(v.split('.')[1]) if '.' in v else 0) for v in cells[1:4]]
        da, dp, dy = half if year >= 2018 else [half[0], half[2], half[1]]
        low = (production - dp) * 10000 / (area + da)
        high = (production + dp) * 10000 / (area - da)
        rows[code] = dict(province_code=code, year=year, grain_area_kha=area,
                          grain_production_10kt=production, yield_kg_ha=target,
                          arithmetic_consistent=low-dy <= target <= high+dy,
                          yield_from_rounded_ratio=production*10000/area,
                          source_url=URLS[year], source_sha256=sha(path),
                          source_vintage='annual_first_release', source_row=cells[0])
    if len(rows) != 31:
        raise ValueError(f'{year}: expected 31 provinces, parsed {len(rows)}')
    return list(rows.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fetch', action='store_true')
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    provinces = pd.read_csv(ROOT/'data/interim/province_centroids.csv').sort_values('province_code')
    session = requests.Session()
    session.trust_env = False  # public source; system proxy fails TLS for stats.gov.cn
    records, sources = [], []
    for year, url in URLS.items():
        path = RAW / f'{year}.html'
        if not path.exists():
            if not args.fetch:
                raise FileNotFoundError(f'{path}; run --fetch once')
            r = session.get(url, timeout=45)
            r.raise_for_status()
            path.write_bytes(r.content)
        rows = parse_bulletin(path, year, provinces)
        records.extend(rows)
        sources.append(dict(year=year, url=url, path=str(path.relative_to(ROOT)), sha256=sha(path)))
        print(year, len(rows), 'arithmetic_flags', sum(not r['arithmetic_consistent'] for r in rows), flush=True)
    targets = pd.DataFrame(records)
    targets.to_csv(OUT/'official_targets.csv', index=False, encoding='utf-8-sig')
    legacy = pd.read_parquet(ROOT/'data/interim/paper_panel_v3.parquet')
    legacy['province_code'] = legacy.province_code.astype(int)
    legacy = legacy.rename(columns={'yield_kg_per_ha': 'legacy_grain_per_all_crop_area'})
    legacy = legacy[['province_code','province','year','legacy_grain_per_all_crop_area',
                     'ndvi','lst_day_growing_mean_k','lst_night_growing_mean_k']]
    # Source chain for these annual variables is known, but daily caches are absent.
    climate = pd.read_csv(ROOT/'data/interim/nasa_power_annual.csv')
    climate = climate.rename(columns={'temp':'power_temp_c', 'prec':'power_prec_mm'})
    climate['radiation_ratio'] = climate.sw_actual / climate.sw_clear
    cols = ['province_code', 'year', 'power_temp_c', 'power_prec_mm', 'radiation_ratio', 'days']
    panel = targets.merge(legacy, on=['province_code','year'], validate='one_to_one')
    panel = panel.merge(climate[cols], on=['province_code','year'], validate='one_to_one')
    assert len(panel) == 403 and not panel.duplicated(['province_code','year']).any()
    assert np.isfinite(panel[['yield_kg_ha','power_temp_c','power_prec_mm','radiation_ratio']]).all().all()
    assert (panel.grain_area_kha > 0).all() and panel.yield_kg_ha.between(1000, 12000).all()
    panel['primary_eligible'] = panel.arithmetic_consistent & (panel.year >= 2018)
    panel.sort_values(['province_code','year']).to_parquet(OUT/'panel.parquet', index=False)
    manifest = dict(version='provincial-v12', sources=sources, rows=len(panel),
        target='NBS published grain yield (kg/ha); denominator is grain sown area',
        vintage_warning='Annual first-release series; 2018 census revision boundary. Primary analyses use 2018+; full period is sensitivity only.',
        exclusions='Untraced SPEI/temp, agricultural input units, disaster statistics and QA-unverified MODIS excluded from primary features.',
        climate_source='NASA POWER representative point annual summaries; original daily cache absent, not province spatial averages.',
        source_files={p:sha(ROOT/p) for p in ['data/interim/paper_panel_v3.parquet','data/interim/nasa_power_annual.csv','data/interim/province_centroids.csv']},
        arithmetic_flags=targets.loc[~targets.arithmetic_consistent].to_dict('records'),
        panel_sha256=sha(OUT/'panel.parquet'))
    (OUT/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
