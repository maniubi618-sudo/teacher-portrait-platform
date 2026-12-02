import pytest
from backend.app.analytics.spatial import map_resource, validate_adjacency, moran_analysis
def test_spatial_missing_and_invalid_data(monkeypatch):
    monkeypatch.delenv("MAP_GEOJSON_PATH",raising=False)
    monkeypatch.delenv("SPATIAL_ADJACENCY_PATH",raising=False)
    assert map_resource("province")["available"] is False
    assert moran_analysis([],"province")["status"]=="unavailable"
    groups=[{"id":str(i),"score":10+i,"valid_count":5} for i in range(4)]
    with pytest.raises(ValueError,match="对称"):
        validate_adjacency({"source":"test-only","neighbors":{"0":["1"],"1":["2"],"2":["3"],"3":["0"]}},groups)
    ids,neighbors,values=validate_adjacency({"source":"test-only","neighbors":{"0":["1"],"1":["0","2"],"2":["1","3"],"3":["2"]}},groups)
    assert len(ids)==4 and len(values)==4
