"""核心模型：只计算实际输入，不对不足样本制造标签、p值或指数。"""
import numpy as np
from scipy.stats import pearsonr
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score
from threadpoolctl import threadpool_limits
from backend.config import DIMENSIONS

def unavailable(reason, **extra):
    return {"status":"unavailable","reason":reason,**extra}

def cluster_teachers(values, seed=42):
    x=np.asarray(values,dtype=float)
    if x.ndim!=2 or x.shape[1]!=4 or len(x)<10:
        return unavailable("完整四维样本不足10名，暂不聚类",labels=[])
    if not np.isfinite(x).all(): return unavailable("聚类输入存在缺失或非有限值",labels=[])
    useful=np.ptp(x,axis=0)>1e-9
    unique=len(np.unique(x[:,useful],axis=0)) if useful.any() else 1
    if unique<2: return unavailable("所有完整样本特征相同，无法区分群体",labels=[])
    standardized=StandardScaler().fit_transform(x[:,useful])
    candidates=[]
    with threadpool_limits(limits=1):
        for k in range(2,min(6,len(x)-1,unique)+1):
            model=KMeans(n_clusters=k,n_init=20,random_state=seed).fit(standardized)
            if not 2<=len(set(model.labels_))<len(x): continue
            quality=float(silhouette_score(standardized,model.labels_))
            candidates.append((quality,k,model.labels_))
    if not candidates: return unavailable("没有满足轮廓系数条件的聚类",labels=[])
    best=max(candidates,key=lambda item:(item[0],-item[1]))
    original=best[2]
    ordering=sorted(set(original),key=lambda label:float(np.mean(x[original==label])))
    remap={old:new for new,old in enumerate(ordering)}
    labels=[remap[int(label)] for label in original]
    groups=[]
    for old in ordering:
        center=x[original==old].mean(axis=0)
        spread=float(center.max()-center.min())
        descriptor="四维相对均衡" if spread<12 else DIMENSIONS[int(np.argmax(center))]+"相对优势"
        groups.append({"id":remap[old],"name":f"群体{remap[old]+1} · {descriptor}","count":int(sum(original==old)),
            "center":np.round(center,3).tolist(),"description":f"群体四维均值{center.mean():.1f}，相对短板为{DIMENSIONS[int(np.argmin(center))]}；为模拟样本聚类，非教师能力定性。"})
    return {"status":"ok","k":best[1],"silhouette":round(best[0],5),"seed":seed,"n_init":20,
        "dropped_features":[DIMENSIONS[i] for i,v in enumerate(useful) if not v],
        "candidates":[{"k":k,"silhouette":round(q,5)} for q,k,_ in candidates],"labels":labels,"groups":groups}

def entropy_index(values, positive=None):
    x=np.asarray(values,dtype=float)
    if x.ndim!=2 or len(x)<2 or not np.isfinite(x).all():
        return unavailable("至少需要两名四维完整教师")
    low=x.min(axis=0); span=np.ptp(x,axis=0); variable=span>1e-12
    if not variable.any(): return unavailable("全部指标为常量，没有可用于排名的区分信息",weights=None)
    z=np.zeros_like(x)
    z[:,variable]=(x[:,variable]-low[variable])/span[variable]
    if positive is not None:
        for i,is_positive in enumerate(positive):
            if not is_positive and variable[i]: z[:,i]=1-z[:,i]
    sums=z.sum(axis=0)
    p=np.divide(z,sums,out=np.zeros_like(z),where=sums>0)
    # 约定 0 ln 0 = 0；常量指标熵值为1、差异系数为0。
    terms=np.zeros_like(p); mask=p>0; terms[mask]=p[mask]*np.log(p[mask])
    entropy=-terms.sum(axis=0)/np.log(len(x))
    entropy[~variable]=1
    divergence=np.clip(1-entropy,0,1)
    if divergence.sum()<1e-12: return unavailable("指标差异不足，无法生成稳定熵权")
    weights=divergence/divergence.sum()
    scores=z@weights*100
    return {"status":"ok","positive":[True]*x.shape[1] if positive is None else positive,"min":low.tolist(),
        "max":x.max(axis=0).tolist(),"entropy":entropy.tolist(),"divergence":divergence.tolist(),
        "weights":weights.tolist(),"scores":scores.tolist(),"normalized_preview":z[:10].tolist(),
        "reference_count":len(x),"note":"指数随参照样本变化；不能直接与其他参照样本的指数比较，不能替代设定权重的能力得分。"}

def weighted_gini(values, weights=None):
    x=np.asarray(values,dtype=float)
    w=np.ones(len(x)) if weights is None else np.asarray(weights,dtype=float)
    mask=np.isfinite(x)&np.isfinite(w)&(w>0)&(x>=0)
    x,w=x[mask],w[mask]
    if not len(x): return None
    if np.sum(w*x)<=0: return 0.0
    # 排序后的加权成对绝对差，避免构造 n*n 矩阵。
    order=np.argsort(x); x,w=x[order],w[order]
    cumulative=np.cumsum(w)-w
    numerator=np.sum(w*x*(2*cumulative+w-w.sum()))
    return float(np.clip(numerator/(w.sum()*np.sum(w*x)),0,1))

def correlations(values):
    x=np.asarray([[np.nan if v is None else v for v in row] for row in values],dtype=float)
    pairs=[]
    if x.ndim!=2: return {"status":"unavailable","reason":"没有可分析数据","pairs":[]}
    for i in range(4):
        for j in range(i,4):
            mask=np.isfinite(x[:,i])&np.isfinite(x[:,j]); a,b=x[mask,i],x[mask,j]
            if len(a)<3 or np.ptp(a)<1e-9 or np.ptp(b)<1e-9:
                pairs.append({"i":i,"j":j,"r":None,"p":None,"n":len(a),"reason":"样本不足或变量为常量"})
            else:
                r,p=pearsonr(a,b)
                pairs.append({"i":i,"j":j,"r":float(r),"p":float(p),"n":len(a)})
    return {"status":"ok" if any(p["r"] is not None for p in pairs) else "unavailable","pairs":pairs,
        "note":"探索性双侧检验；未作因果识别，模拟相关性不能解释为现实教育规律。"}

def regress_future(records):
    """每位教师一条相邻月份记录，避免将多个月份当作独立教师扩大样本。"""
    if len(records)<60: return unavailable("相邻月份四维完整教师不足60名",sample_size=len(records))
    import statsmodels.api as sm
    from statsmodels.stats.outliers_influence import variance_inflation_factor
    from statsmodels.stats.diagnostic import het_breuschpagan
    from statsmodels.stats.stattools import jarque_bera
    data=np.asarray(records,dtype=float)
    if data.ndim!=2 or data.shape[1]!=6 or not np.isfinite(data).all(): return unavailable("回归输入不完整")
    x,y=data[:,:5],data[:,5]
    if np.any(np.ptp(x,axis=0)<1e-9) or np.ptp(y)<1e-9: return unavailable("解释变量或因变量为常量",sample_size=len(data))
    design=sm.add_constant(x)
    if np.linalg.matrix_rank(design)<design.shape[1]: return unavailable("解释变量存在完全共线性，无法可靠估计",sample_size=len(data))
    result=sm.OLS(y,design).fit(cov_type="HC3")
    ci=result.conf_int()
    if not np.isfinite(np.r_[result.params,result.bse,result.pvalues,ci.ravel()]).all():
        return unavailable("模型产生非有限估计，无法可靠输出显著性",sample_size=len(records))
    names=["截距"]+DIMENSIONS+["教龄"]
    coefficients=[{"name":name,"coefficient":float(result.params[i]),"p":float(result.pvalues[i]),
        "se":float(result.bse[i]),"ci_low":float(ci[i,0]),"ci_high":float(ci[i,1])} for i,name in enumerate(names)]
    vif=[{"name":names[i],"value":float(variance_inflation_factor(design,i))} for i in range(1,6)]
    bp=het_breuschpagan(result.resid,design)
    jb=jarque_bera(result.resid)
    payload={"status":"ok","sample_size":len(records),"target":"次月工具使用得分","predictors":names[1:],
        "coefficients":coefficients,"r_squared":float(result.rsquared),"adjusted_r_squared":float(result.rsquared_adj),
        "covariance":"HC3","diagnostics":{"vif":vif,"condition_number":float(result.condition_number),
            "breusch_pagan_p":float(bp[1]),"jarque_bera_p":float(jb[1])},
        "note":"每名教师仅使用最近一对相邻月份；模拟数据上的探索性关联，不表示因果或真实教育成效。"}
    return payload
