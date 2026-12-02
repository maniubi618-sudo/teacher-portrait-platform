"""针对实际运行服务的HTTP检查；不输出或保存会话令牌。"""
import io
import json
import urllib.request
import urllib.error
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from openpyxl import load_workbook
from backend.config import ROOT

BASE="http://127.0.0.1:5000/api"
def call(path,token=None,body=None):
    request=urllib.request.Request(BASE+path,data=json.dumps(body).encode() if body is not None else None,
        headers={**({"Content-Type":"application/json"} if body is not None else {}),**({"Authorization":"Bearer "+token} if token else {})})
    try:
        with urllib.request.urlopen(request,timeout=60) as response:
            data=response.read()
            return response.status,json.loads(data) if "json" in response.headers.get("Content-Type","") else data
    except urllib.error.HTTPError as exc: return exc.code,json.loads(exc.read())

def main():
    checks=[]
    def verify(label,condition):
        checks.append({"check":label,"passed":bool(condition)})
        if not condition: raise AssertionError(label)
    status,_=call("/health");verify("运行中数据库健康",status==200)
    status,login=call("/auth/login",body={"username":"admin","password":"Demo@2026"});verify("管理员登录",status==200)
    admin=login["data"]["token"]
    data={}
    for path in ["/dashboard","/clusters","/regions","/scenarios","/analysis/correlation","/analysis/regression","/development-index","/quality"]:
        status,value=call(path,admin);verify(path+" HTTP与结构",status==200 and value["success"])
        data[path]=value["data"]
    verify("500人动态统计",data["/dashboard"]["kpis"]["teachers"]==500)
    verify("K-Means实际结果",data["/clusters"]["status"]=="ok")
    verify("OLS可计算",data["/analysis/regression"]["status"]=="ok")
    verify("熵权和为1",abs(sum(data["/development-index"]["method"]["weights"])-1)<1e-8)
    status,empty=call("/dashboard?subject_id=9999",admin);verify("空筛选不回退全库",status==200 and empty["data"]["kpis"]["teachers"]==0)
    status,export=call("/exports/evaluations",admin)
    verify("实际HTTP导出可读取",status==200 and load_workbook(io.BytesIO(export),read_only=True).active.max_row==501)
    scopes={}
    for username in ["school_admin","researcher","teacher","authority"]:
        status,value=call("/auth/login",body={"username":username,"password":"Demo@2026"});verify(username+"登录",status==200)
        token=value["data"]["token"]
        status,overview=call("/dashboard",token);verify(username+"驾驶舱",status==200)
        scopes[username]=overview["data"]["kpis"]["teachers"]
        if username in ("school_admin","teacher"):
            status,_=call("/teachers/2",token);verify(username+"跨校/他人明细拒绝",status==404)
        if username=="authority":
            status,_=call("/exports/teachers",token);verify("主管部门个人导出拒绝",status==403)
        call("/auth/logout",token,body={})
    call("/auth/logout",admin,body={})
    report={"checked_at":datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),"demo":True,"checks":checks,"visible_teacher_counts":scopes,
        "metrics":{"complete_count":data["/dashboard"]["kpis"]["valid_count"],"clusters":data["/clusters"]["k"],
            "silhouette":data["/clusters"]["silhouette"],"regression_n":data["/analysis/regression"]["sample_size"],
            "regression_r_squared":data["/analysis/regression"]["r_squared"],"entropy_weights":data["/development-index"]["method"]["weights"]}}
    target=ROOT/"data"/"samples"/"smoke-report.json"
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"passed":len(checks),"scopes":scopes,"metrics":report["metrics"]},ensure_ascii=False))
if __name__=="__main__":main()
