import numpy as np
from types import SimpleNamespace
from backend.app.analytics.scoring import score_features
from backend.app.analytics.models import cluster_teachers, entropy_index, weighted_gini, correlations, regress_future
from backend.config import DEFAULT_SETTINGS

def test_scores_hand_calculation_and_missing():
    training=[SimpleNamespace(hours=24,completed=True,exam_score=100)]
    features,score,level=score_features(6,120,[5]*8,training,[True,True,True],6,DEFAULT_SETTINGS)
    assert features==[100]*4 and score==100 and level=="优秀"
    features,score,_=score_features(0,0,None,[],[True,True,True],6,DEFAULT_SETTINGS)
    assert features==[0,0,None,0] and score is None
    features,_,_=score_features(0,0,[1]*8,[],[False,False,False],6,DEFAULT_SETTINGS)
    assert features==[None,None,0,None]

def test_entropy_zero_and_constant():
    result=entropy_index([[0,50,0,10],[50,50,0,20],[100,50,0,30]])
    assert result["status"]=="ok"
    assert abs(sum(result["weights"])-1)<1e-10
    assert result["weights"][1]==0 and result["weights"][2]==0
    assert np.allclose(result["scores"],[0,50,100])
    assert entropy_index([[5]*4]*5)["status"]=="unavailable"
    assert entropy_index([[5]*4])["status"]=="unavailable"

def test_cluster_is_computed_and_reproducible():
    rng=np.random.default_rng(42)
    x=np.concatenate([rng.normal(20,2,(20,4)),rng.normal(80,2,(20,4))])
    first=cluster_teachers(x); second=cluster_teachers(x)
    assert first["k"]==2 and first["silhouette"]>.9
    assert first["labels"]==second["labels"]
    assert cluster_teachers([[10]*4]*10)["status"]=="unavailable"
    assert cluster_teachers(x[:5])["status"]=="unavailable"

def test_gini_and_correlation():
    assert weighted_gini([0,100])==.5
    assert weighted_gini([10,10],[1,9])==0
    assert weighted_gini([0,100],[1,3])==.25
    assert weighted_gini([0,0])==0
    result=correlations([[1,2,None,0],[2,4,3,0],[3,6,4,0],[4,8,5,0]])
    pair=next(p for p in result["pairs"] if p["i"]==0 and p["j"]==1)
    assert abs(pair["r"]-1)<1e-10 and pair["n"]==4
    assert next(p for p in result["pairs"] if p["j"]==3)["r"] is None

def test_regression_actual_model_and_degenerate_data():
    rng=np.random.default_rng(7); x=rng.normal(30,5,(120,5))
    y=3+x@np.array([.2,.4,.1,-.2,.3])+rng.normal(0,.5,120)
    result=regress_future(np.column_stack([x,y]).tolist())
    assert result["status"]=="ok" and result["r_squared"]>.9
    assert abs(result["coefficients"][2]["coefficient"]-.4)<.06
    assert regress_future(np.column_stack([x,y])[:20].tolist())["status"]=="unavailable"
    x[:,1]=x[:,0]
    assert regress_future(np.column_stack([x,y]).tolist())["status"]=="unavailable"
