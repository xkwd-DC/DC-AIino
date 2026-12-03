"""Tests of the corrected scientific contract, including failure and leakage cases."""
import hashlib
import io
import json
import zipfile

import numpy as np
import pytest

from services import provincial_v12 as service


def test_all_frozen_predictions_and_additivity():
    for sample in service.read_json('samples.json'):
        actual = service.predict(dict(province_code=sample['province_code'],year=sample['year']))
        assert actual['train_max_year'] < actual['year']
        assert actual['prediction'] == pytest.approx(sample['prediction'],abs=.01)
        assert actual['base_value'] + sum(actual['contributions'].values()) == pytest.approx(actual['prediction'],abs=.1)
        assert actual['scenario_delta'] == pytest.approx(0,abs=.01)
        assert 'risk' not in actual and 'expected_delta' not in actual and 'confidence' not in actual


def test_every_fold_has_correct_exclusion():
    for fold in service.read_json('folds.json'):
        train,test = np.array(fold['train_keys']),np.array(fold['test_keys'])
        assert not (set(map(tuple,train)) & set(map(tuple,test)))
        if fold['scope']=='leave_province_out':
            assert not set(train[:,0]) & set(test[:,0])
        else:
            assert max(train[:,1]) < min(test[:,1])
            if fold['scope']=='post2018':
                assert min(train[:,1]) >= 2018


@pytest.mark.parametrize('payload',[
    None, [], {}, {'province_code':True,'year':2023}, {'province_code':410000,'year':2024},
    {'province_code':410000,'year':2023,'overrides':{'power_temp_c':float('nan')}},
    {'province_code':410000,'year':2023,'overrides':{'power_prec_mm':float('inf')}},
    {'province_code':410000,'year':2023,'overrides':{'power_prec_mm':-1}},
    {'province_code':410000,'year':2023,'overrides':{'lag1':9000}},
    {'province_code':410000,'year':2023,'overrides':{'power_temp_c':True}},
    {'province_code':410000,'year':2023,'overrides':{'power_temp_c':'15'}},
    {'province_code':410000,'year':2023,'unknown':1},
])
def test_bad_inputs_fail_closed(client,payload):
    response = client.post('/api/v12/predict',json=payload)
    assert response.status_code == 400
    assert not response.json['success']


def test_real_years_are_distinct_and_history_fixed(client):
    a = client.post('/api/v12/predict',json=dict(province_code=410000,year=2022)).json['data']
    b = client.post('/api/v12/predict',json=dict(province_code=410000,year=2023)).json['data']
    assert a['features'] != b['features'] and a['model_sha256'] != b['model_sha256']
    c = client.post('/api/v12/predict',json=dict(province_code=410000,year=2023,overrides={'power_temp_c':15.0})).json['data']
    for key in ('lag1','mean3','trend'):
        assert c['features'][key] == b['features'][key]
    assert c['features']['power_temp_c'] == 15


def test_integrity_failure_is_not_prediction(monkeypatch,tmp_path):
    metadata = service.read_json('artifacts.json')
    (tmp_path/'artifacts.json').write_text(json.dumps(metadata),encoding='utf-8')
    (tmp_path/'integrity.json').write_text(json.dumps({'artifacts.json':hashlib.sha256((tmp_path/'artifacts.json').read_bytes()).hexdigest()}),encoding='utf-8')
    (tmp_path/metadata[0]['file']).write_bytes(b'corrupted')
    service.load_model.cache_clear()
    monkeypatch.setattr(service,'DIRECTORY',tmp_path)
    with pytest.raises(RuntimeError,match='哈希'):
        service.load_model(metadata[0]['year'])
    service.load_model.cache_clear()


@pytest.mark.parametrize('path',['/api/provinces','/api/shap/subset','/api/research/audit','/api/predict'])
def test_legacy_wrong_target_is_retired(client,path):
    response = client.post(path,json={}) if path.endswith('predict') else client.get(path)
    assert response.status_code == 410
    assert '/api/v12' in response.json['error']['message']


def test_bundle_contains_replay_inputs(client):
    response = client.get('/api/v12/repro-bundle')
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
        assert archive.testzip() is None
        protocol = json.loads(archive.read('models/protocol.json'))
        panel = archive.read('data/interim/provincial_v12/panel.parquet')
        assert hashlib.sha256(panel).hexdigest() == protocol['panel_sha256']
        assert 'scripts/train_provincial_v12.py' in archive.namelist()
        hashes = json.loads(archive.read('bundle_manifest.json'))
        assert all(hashlib.sha256(archive.read(name)).hexdigest() == digest
                   for name,digest in hashes.items())
        assert 'data/interim/nasa_power_annual.csv' in hashes
        assert all(f'data/raw/nbs_grain_bulletins_v12/{year}.html' in hashes for year in range(2011,2024))


@pytest.mark.parametrize('path',['/api/v12/catalog','/api/v12/evaluation'])
def test_missing_metadata_fails_with_structured_503(client,monkeypatch,tmp_path,path):
    monkeypatch.setattr(service,'DIRECTORY',tmp_path)
    response=client.get(path)
    assert response.status_code==503
    assert response.json['data'] is None and not response.json['success']
