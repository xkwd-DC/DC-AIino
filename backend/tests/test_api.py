"""Active API health and catalog contract; former v3 tests archived."""
def test_health_returns_ok(client):
    response=client.get('/api/health')
    assert response.status_code==200 and response.json['data']['status']=='ok'

def test_catalog_contains_exact_years_and_31_provinces(client):
    response=client.get('/api/v12/catalog')
    assert response.status_code==200
    data=response.json['data']
    assert data['years']==[2021,2022,2023]
    assert len({p['code'] for p in data['provinces']})==31

def test_404_uses_unified_envelope(client):
    response=client.get('/api/this-does-not-exist')
    assert response.status_code==404 and not response.json['success']
