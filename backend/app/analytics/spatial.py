"""可选空间分析。没有来源说明、有效边界或邻接关系时明确降级。"""
import json
import os
from pathlib import Path
from threading import Lock
import numpy as np

_random_lock=Lock()

def read_resource(path,maximum=8*1024*1024):
    file=Path(path)
    if not file.is_file() or file.stat().st_size>maximum: raise ValueError("资源不存在或体积过大")
    return json.loads(file.read_text(encoding="utf-8"))

def map_resource(level):
    path=os.getenv("MAP_GEOJSON_PATH")
    if not path:
        return {"available":False,"fallback":"heatmap","reason":"未配置有来源及授权说明的本地GeoJSON，使用区域热力矩阵与排名图。"}
    try:
        meta=read_resource(path+".meta.json",50000)
        if not meta.get("source") or not meta.get("license"): raise ValueError("缺少来源或授权说明")
        if meta.get("level")!=level: raise ValueError("当前层级未配置对应地图")
        geo=read_resource(path)
        if geo.get("type")!="FeatureCollection" or not 0<len(geo.get("features",[]))<=5000: raise ValueError("GeoJSON结构无效")
        for feature in geo["features"]:
            properties=feature.get("properties",{})
            if not properties.get("name") or not properties.get("adcode"): raise ValueError("地图属性缺少name或adcode")
            if feature.get("geometry",{}).get("type") not in ("Polygon","MultiPolygon"): raise ValueError("只支持行政区多边形")
        return {"available":True,"geojson":geo,"source":meta["source"],"license":meta["license"],"reason":"已配置本地地图；来源和授权说明由资源元数据提供。"}
    except (OSError,ValueError,TypeError,KeyError) as exc:
        return {"available":False,"fallback":"heatmap","reason":"本地地图暂不可用："+str(exc)}

def validate_adjacency(payload,groups):
    if not payload.get("source") or not isinstance(payload.get("neighbors"),dict): raise ValueError("邻接文件缺少source或neighbors")
    valid=[g for g in groups if g.get("score") is not None and g.get("valid_count",0)>=5]
    if len(valid)<4: raise ValueError("至少需要4个各含5名完整教师的区域")
    ids=[str(g["id"]) for g in valid]
    if len(ids)!=len(set(ids)): raise ValueError("区域编号重复")
    neighbors={}
    for key in ids:
        raw=payload["neighbors"].get(key)
        if not isinstance(raw,list): raise ValueError("邻接矩阵未覆盖所有比较区域")
        neighbors[key]=list({str(n) for n in raw if str(n) in ids and str(n)!=key})
        if not neighbors[key]: raise ValueError("筛选后存在无邻接区域")
    for key,values in neighbors.items():
        if any(key not in neighbors[n] for n in values): raise ValueError("邻接关系必须对称")
    values=np.array([g["score"] for g in valid],dtype=float)
    if np.ptp(values)<1e-9: raise ValueError("区域均值为常量")
    return ids,neighbors,values

def moran_analysis(groups,level):
    path=os.getenv("SPATIAL_ADJACENCY_PATH")
    if not path: return {"status":"unavailable","reason":"未配置带来源说明的有效区域邻接矩阵，暂不可计算。"}
    try:
        payload=read_resource(path)
        if payload.get("level")!=level: raise ValueError("邻接矩阵层级与比较层级不符")
        ids,neighbors,values=validate_adjacency(payload,groups)
        try:
            from libpysal.weights import W
            from esda.moran import Moran
        except ImportError:
            return {"status":"unavailable","reason":"可选依赖libpysal/esda未安装；不影响其他统计与规则推荐。"}
        weights=W(neighbors,id_order=ids);weights.transform="r"
        if weights.n_components>1: raise ValueError("当前区域邻接图不连通")
        with _random_lock:
            state=np.random.get_state()
            try:
                np.random.seed(42)
                result=Moran(values,weights,permutations=999)
            finally: np.random.set_state(state)
        return {"status":"ok","I":float(result.I),"expected_I":float(result.EI),"p_sim":float(result.p_sim),
            "permutations":999,"seed":42,"n":len(values),"source":payload["source"],
            "note":"基于当前区域均值的探索性空间相关；模拟数据不能用于现实地理教育推断。"}
    except (ValueError,TypeError,KeyError,OSError) as exc:
        return {"status":"unavailable","reason":str(exc)}
