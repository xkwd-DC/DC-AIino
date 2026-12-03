"""Migration regression: old models must not return plausible but wrong yields."""
import pytest

@pytest.mark.parametrize('model',['xgboost','lstm','ensemble'])
def test_old_model_modes_cannot_be_served(client,model):
    response=client.post('/api/predict',json={'province':'河南','year':2022,'model':model,'params':{}})
    assert response.status_code==410 and response.json['data'] is None

def test_official_beijing_anchor(client):
    response=client.post('/api/v12/predict',json={'province_code':110000,'year':2023})
    data=response.json['data']
    assert data['observed']==5340.6
    assert data['unit']=='kg/ha'
    assert data['prediction_model']==data['explanation_model']=='XGBoost'
