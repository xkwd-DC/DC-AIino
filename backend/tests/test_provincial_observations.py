from services import provincial_observations


def test_observations_and_model_coverage(client):
    response = client.get('/api/v12/observations')
    assert response.status_code == 200
    rows = response.json['data']['rows']
    keys = {(row['province_code'], row['year']) for row in rows}
    assert len(keys) == len(rows) == 403
    assert {row['year'] for row in rows} == set(range(2011, 2024))
    assert len({row['province_code'] for row in rows}) == 31
    assert {row['year'] for row in rows if row['diagnosable']} == {2021, 2022, 2023}
    assert sum(row['diagnosable'] for row in rows) == 93
    flagged = {(row['province_code'], row['year']) for row in rows if not row['arithmetic_consistent']}
    assert flagged == {(code, 2011) for code in (150000, 360000, 520000, 530000, 650000)}
    beijing = next(row for row in rows if (row['province_code'], row['year']) == (110000, 2023))
    assert beijing['yield_kg_ha'] == 5340.6 and 'stats.gov.cn/' in beijing['source_url']


def test_observations_reject_corrupt_panel(client, monkeypatch, tmp_path):
    path = tmp_path / 'panel.parquet'
    path.write_bytes(b'altered panel')
    monkeypatch.setattr(provincial_observations, 'PANEL', path)
    response = client.get('/api/v12/observations')
    assert response.status_code == 503 and response.json['data'] is None
