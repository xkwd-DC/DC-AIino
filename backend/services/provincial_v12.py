"""Versioned, hash-checked inference for corrected grain yield.

Each supported year uses a model trained strictly before that year. All baseline
features come from that exact province/year; only three named climate inputs can
be varied. Output contributions are TreeSHAP in the prediction's physical unit.
"""
from __future__ import annotations

import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import xgboost as xgb

DIRECTORY = Path(__file__).resolve().parents[1]/'models/provincial_v12'
CLIMATE = ('power_temp_c', 'power_prec_mm', 'radiation_ratio')
LABELS = {'lag1':('上一年单产','kg/ha'),'mean3':('过去三年平均单产','kg/ha'),
          'trend':('历史线性趋势估计','kg/ha'),'power_temp_c':('代表点年均温','°C'),
          'power_prec_mm':('代表点年降水','mm'),'radiation_ratio':('全天空/晴空辐射比','无量纲')}


def read_json(name):
    data = (DIRECTORY/name).read_bytes()
    expected = json.loads((DIRECTORY/'integrity.json').read_text(encoding='utf-8')).get(name)
    if expected is None or hashlib.sha256(data).hexdigest() != expected:
        raise RuntimeError(f'研究产物哈希不匹配: {name}')
    return json.loads(data)


@lru_cache(maxsize=3)
def load_model(year):
    metadata = next((a for a in read_json('artifacts.json') if a['year']==year),None)
    if metadata is None:
        raise ValueError('只支持有独立逐年验证的2021—2023年样本')
    path = DIRECTORY/metadata['file']
    if hashlib.sha256(path.read_bytes()).hexdigest() != metadata['sha256']:
        raise RuntimeError('模型文件哈希不匹配，停止推理')
    if metadata['train_max_year'] >= year:
        raise RuntimeError('模型训练时间违反向前验证契约')
    model = xgb.Booster()
    model.load_model(path)
    if model.feature_names != metadata['features']:
        raise RuntimeError('模型特征顺序不匹配')
    return model,metadata


def catalog():
    samples = read_json('samples.json')
    return dict(version='provincial-v12',years=sorted({s['year'] for s in samples}),
        provinces=[dict(code=c,name=next(s['province'] for s in samples if s['province_code']==c))
                   for c in sorted({s['province_code'] for s in samples})],
        features=[dict(key=k,label=v[0],unit=v[1],editable=k in CLIMATE) for k,v in LABELS.items()],
        artifacts=read_json('artifacts.json'),protocol=read_json('protocol.json'))


def predict(payload):
    if not isinstance(payload,dict) or set(payload)-{'province_code','year','overrides'}:
        raise ValueError('请求仅接受 province_code、year、overrides')
    code,year = payload.get('province_code'),payload.get('year')
    if type(code) is not int or type(year) is not int:
        raise ValueError('province_code 和 year 必须为整数')
    row = next((s for s in read_json('samples.json') if s['province_code']==code and s['year']==year),None)
    if row is None:
        raise ValueError('未找到已验证的省年记录')
    overrides = payload.get('overrides',{})
    if not isinstance(overrides,dict) or set(overrides)-set(CLIMATE):
        raise ValueError('仅可调整代表点温度、降水和辐射比；历史单产不可改写')
    model,meta = load_model(year)
    features = dict(row['features'])
    for key,value in overrides.items():
        if type(value) not in (int,float) or not math.isfinite(value):
            raise ValueError(f'{key} 必须为有限数值')
        low,high = meta['bounds'][key]
        if not low <= value <= high:
            raise ValueError(f'{key} 超出该模型训练样本范围 [{low:.4g}, {high:.4g}]')
        features[key] = float(value)
    matrix = xgb.DMatrix(np.array([[features[k] for k in meta['features']]],dtype=np.float32),feature_names=meta['features'])
    prediction = float(model.predict(matrix)[0])
    contrib = model.predict(matrix,pred_contribs=True)[0]
    error = abs(float(contrib.sum())-prediction)
    if error > .1:
        raise RuntimeError('TreeSHAP可加性校验失败')
    return dict(version='provincial-v12',target='粮食单产',unit='kg/ha',province_code=code,
        province=row['province'],year=year,feature_year=year,source_url=row['source_url'],
        prediction=prediction,observed=row['actual'],historical_mean3=row['mean3'],
        original_prediction=row['prediction'],scenario_delta=prediction-row['prediction'],
        prediction_model='XGBoost',explanation_model='XGBoost',explanation_method='TreeSHAP/tree_path_dependent',
        base_value=float(contrib[-1]),contributions={k:float(v) for k,v in zip(meta['features'],contrib[:-1])},
        additivity_error=error,features=features,overrides=overrides,filled_from_exact_observed_row=[k for k in features if k not in overrides],
        model_sha256=meta['sha256'],train_max_year=meta['train_max_year'],train_n=meta['train_n'],
        marginal_out_of_support=[k for k,v in features.items() if not meta['bounds'][k][0]<=v<=meta['bounds'][k][1]],
        interpretation='事后条件估计；SHAP为模型贡献。情景差值不是措施收益或因果效应。边际范围内仍可能存在联合分布外组合。',
        limitations=['代表点气候不是全省空间平均','年度统计首次发布口径','未使用QA未知的遥感或来源未核实的SPEI','对照历史基线，未保证XGBoost更优'])


def smoke_check():
    for year in (2021,2022,2023):
        result = predict(dict(province_code=410000,year=year))
        if not math.isfinite(result['prediction']) or abs(result['prediction']-result['original_prediction'])>.1:
            raise RuntimeError('模型重载预测与冻结实验不一致')
