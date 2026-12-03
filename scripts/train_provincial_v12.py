"""Frozen retrospective evaluation, out-of-fold explanations, versioned artifacts.

No search or test-score model selection. Fixed XGB is an experimental comparator;
the historical baselines remain visible even when they win. Run after rebuilding v12.
"""
from __future__ import annotations

import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd
import shap
import sklearn
import xgboost
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/interim/provincial_v12'
OUT = ROOT/'backend/models/provincial_v12'
HISTORY = ['lag1', 'mean3', 'trend']
CLIMATE = ['power_temp_c', 'power_prec_mm', 'radiation_ratio']
REMOTE = ['ndvi', 'lst_day', 'lst_night']
XGB_PARAMS = dict(n_estimators=150, max_depth=3, learning_rate=.05,
                  reg_lambda=10, min_child_weight=5, objective='reg:squarederror',
                  random_state=20261104, n_jobs=2)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def metrics(y, p):
    return dict(n=len(y), mae=float(mean_absolute_error(y,p)),
                rmse=float(np.sqrt(mean_squared_error(y,p))),
                r2=float(r2_score(y,p)) if len(y)>1 and np.var(y)>0 else None,
                target_sd=float(np.std(y)))


def add_history(frame):
    """Every row's predictors use strictly earlier eligible observations only."""
    frame = frame.sort_values(['province_code','year']).copy()
    for col in HISTORY:
        frame[col] = np.nan
    frame['history_end_year'] = np.nan
    for _, group in frame.groupby('province_code'):
        for idx, row in group.iterrows():
            past = group[group.year < row.year]
            if past.empty:
                continue
            last = past.iloc[-1]
            frame.loc[idx, 'lag1'] = last.yield_kg_ha
            frame.loc[idx, 'mean3'] = past.tail(3).yield_kg_ha.mean()
            frame.loc[idx, 'history_end_year'] = last.year
            if len(past) >= 3:
                xx = past.year.to_numpy() - past.year.mean()
                yy = past.yield_kg_ha.to_numpy()
                slope = np.dot(xx, yy-yy.mean())/np.dot(xx,xx)
                frame.loc[idx,'trend'] = yy.mean()+slope*(row.year-past.year.mean())
            else:
                frame.loc[idx,'trend'] = past.yield_kg_ha.mean()
    valid = frame.dropna(subset=HISTORY)
    assert (valid.history_end_year < valid.year).all()
    return valid


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    source = pd.read_parquet(DATA/'panel.parquet')
    # Never infer units from values: named LST columns are explicitly from the old panel.
    print('columns', list(source.columns), flush=True)
    source = source.rename(columns={'lst_day_growing_mean_k':'lst_day','lst_night_growing_mean_k':'lst_night'})
    protocol = dict(version='provincial-v12', frozen_seed=20261104,
        task='Retrospective conditional annual grain-yield estimation; not in-season forecast',
        primary='post2018: rolling 2021,2022,2023; training and histories restricted to 2018+',
        sensitivity='full_period: rolling 2019..2023; annual-release vintages cross census revision',
        spatial='31 leave-province-out folds on post2018; no held-out province labels/history',
        selection='Fixed parameters; no tuning or representative-seed selection by test scores',
        features={'history':HISTORY,'climate':CLIMATE,'remote_exploratory':REMOTE},
        xgb_params=XGB_PARAMS, excluded_rows=source.loc[~source.arithmetic_consistent,['province_code','year']].to_dict('records'),
        panel_sha256=digest(DATA/'panel.parquet'),
        uncertainty='Only three primary test-year blocks; report paired raw errors, no IID significance claim',
        environment={'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,
                     'sklearn':sklearn.__version__,'xgboost':xgboost.__version__,'shap':shap.__version__})
    # Write protocol before any model is fitted.
    (OUT/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
    predictions, folds, explanations, artifacts, samples = [], [], [], [], []
    clean = source[source.arithmetic_consistent].copy()

    def record(scope, fold, model_name, test, pred):
        for (_, row), value in zip(test.iterrows(), pred):
            predictions.append(dict(scope=scope,fold=str(fold),model=model_name,
                province_code=int(row.province_code),province=row.province,year=int(row.year),
                actual=float(row.yield_kg_ha),predicted=float(value)))

    for scope, start, test_years in [('post2018',2018,range(2021,2024)),('full_period',2011,range(2019,2024))]:
        data = add_history(clean[clean.year >= start])
        for year in test_years:
            train, test = data[data.year < year], data[data.year == year]
            assert train.year.max() < test.year.min()
            fold = dict(scope=scope,fold=str(year),train_keys=train[['province_code','year']].values.tolist(),
                        test_keys=test[['province_code','year']].values.tolist())
            folds.append(fold)
            for name,col in [('last_year','lag1'),('mean3','mean3'),('province_trend','trend')]:
                record(scope,year,name,test,test[col].values)
            province_mean = train.groupby('province_code').yield_kg_ha.mean()
            record(scope,year,'province_mean',test,test.province_code.map(province_mean))
            specs = [('ridge_history_climate',HISTORY+CLIMATE,'ridge'),
                     ('rf_history_climate',HISTORY+CLIMATE,'rf'),
                     ('xgb_history',HISTORY,'xgb'),
                     ('xgb_history_climate',HISTORY+CLIMATE,'xgb'),
                     ('xgb_plus_ndvi_exploratory',HISTORY+CLIMATE+['ndvi'],'xgb'),
                     ('xgb_plus_lst_exploratory',HISTORY+CLIMATE+REMOTE,'xgb')]
            for name,features,kind in specs:
                if kind == 'ridge':
                    model = make_pipeline(StandardScaler(),Ridge(alpha=10))
                elif kind == 'rf':
                    model = RandomForestRegressor(n_estimators=200,max_depth=5,min_samples_leaf=5,random_state=20261104,n_jobs=2)
                else:
                    model = XGBRegressor(**XGB_PARAMS)
                model.fit(train[features],train.yield_kg_ha)
                pred = model.predict(test[features])
                record(scope,year,name,test,pred)
                if scope == 'post2018' and name == 'xgb_history_climate':
                    filename = f'xgb_before_{year}.json'
                    model.save_model(OUT/filename)
                    values = shap.TreeExplainer(model)(test[features])
                    error = float(np.max(np.abs(values.base_values+values.values.sum(axis=1)-pred)))
                    if error > .1:
                        raise AssertionError(f'SHAP additivity error {error}')
                    artifacts.append(dict(year=year,file=filename,sha256=digest(OUT/filename),
                        train_max_year=int(train.year.max()),train_n=len(train),features=features,
                        bounds={c:[float(train[c].min()),float(train[c].max())] for c in features},
                        shap_max_additivity_error=error))
                    for i,(_,row) in enumerate(test.iterrows()):
                        samples.append(dict(province_code=int(row.province_code),province=row.province,year=year,
                            actual=float(row.yield_kg_ha),source_url=row.source_url,
                            features={c:float(row[c]) for c in features},prediction=float(pred[i]),
                            mean3=float(row.mean3),base_value=float(values.base_values[i]),
                            shap={c:float(v) for c,v in zip(features,values.values[i])}))
                        for c,v in zip(features,values.values[i]):
                            explanations.append(dict(year=year,province_code=int(row.province_code),feature=c,
                                                     value=float(row[c]),shap=float(v)))
            print(scope,year,len(train),len(test),flush=True)
    # Unseen province: absolutely no local-history columns or local target centering.
    data = clean[clean.year >= 2018]
    for code in sorted(data.province_code.unique()):
        train,test = data[data.province_code != code],data[data.province_code == code]
        folds.append(dict(scope='leave_province_out',fold=str(code),
            train_keys=train[['province_code','year']].values.tolist(),test_keys=test[['province_code','year']].values.tolist()))
        record('leave_province_out',code,'global_mean',test,np.repeat(train.yield_kg_ha.mean(),len(test)))
        for name,features,kind in [('ridge_climate',CLIMATE,'ridge'),('xgb_climate',CLIMATE,'xgb'),
            ('xgb_ndvi_exploratory',CLIMATE+['ndvi'],'xgb'),('xgb_lst_exploratory',CLIMATE+REMOTE,'xgb')]:
            model = make_pipeline(StandardScaler(),Ridge(alpha=10)) if kind=='ridge' else XGBRegressor(**XGB_PARAMS)
            model.fit(train[features],train.yield_kg_ha)
            record('leave_province_out',code,name,test,model.predict(test[features]))
    predictions = pd.DataFrame(predictions)
    predictions.to_csv(OUT/'predictions.csv',index=False,encoding='utf-8-sig')
    pooled, per_fold = [], []
    for (scope,name),g in predictions.groupby(['scope','model']):
        pooled.append(dict(scope=scope,model=name,**metrics(g.actual,g.predicted)))
    for (scope,fold,name),g in predictions.groupby(['scope','fold','model']):
        per_fold.append(dict(scope=scope,fold=fold,model=name,**metrics(g.actual,g.predicted)))
    pd.DataFrame(pooled).to_csv(OUT/'pooled_metrics.csv',index=False)
    pd.DataFrame(per_fold).to_csv(OUT/'fold_metrics.csv',index=False)
    shap_frame = pd.DataFrame(explanations)
    shap_frame.to_csv(OUT/'oof_shap.csv',index=False)
    stability = shap_frame.assign(abs_shap=shap_frame.shap.abs()).groupby(['year','feature']).agg(
        mean_abs_shap=('abs_shap','mean'),positive_fraction=('shap',lambda x:float((x>0).mean()))).reset_index()
    stability['rank'] = stability.groupby('year').mean_abs_shap.rank(ascending=False)
    stability.to_csv(OUT/'shap_stability.csv',index=False)
    for name,value in [('folds.json',folds),('artifacts.json',artifacts),('samples.json',samples),('metrics.json',dict(pooled=pooled,folds=per_fold))]:
        (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    integrity = {p.name:digest(p) for p in sorted(OUT.iterdir())
                 if p.suffix in {'.csv','.json'} and p.name != 'integrity.json'}
    (OUT/'integrity.json').write_text(json.dumps(integrity,indent=2),encoding='utf-8')
    print(pd.DataFrame(pooled).to_string(index=False))


if __name__ == '__main__':
    main()
