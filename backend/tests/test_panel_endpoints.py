"""The old annual target API must fail clearly, for any query shape."""
import pytest

@pytest.mark.parametrize('path',['/api/provinces?year=2023','/api/provinces?year=abc','/api/provinces/河南/history'])
def test_old_panel_is_retired(client,path):
    response=client.get(path)
    assert response.status_code==410 and response.json['data'] is None
