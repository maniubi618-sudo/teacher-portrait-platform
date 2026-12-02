"""显式演示环境的真实HTTP验收；不使用离线样例替代外站采集结果。"""
import argparse
import hashlib
import io
import json
import os
import sqlite3
from datetime import datetime,timezone
from pathlib import Path
import requests
from openpyxl import load_workbook
from backend.config import ROOT
from backend.app.collection.sources import SOURCE_SEEDS

def verify(base):
    checks=[]
    def check(name,condition):
        checks.append({"check":name,"passed":bool(condition)})
        if not condition:raise AssertionError(name)
    password=os.getenv("DEMO_PASSWORD","Demo@2026")
    sessions={}
    for username in ["admin","school_admin","researcher","teacher","authority"]:
        result=requests.post(base+"/auth/login",json={"username":username,"password":password},timeout=20)
        check(username+"登录",result.status_code==200)
        sessions[username]={"Authorization":"Bearer "+result.json()["data"]["token"]}
    def get(path,user="admin"):
        response=requests.get(base+path,headers=sessions[user],timeout=60)
        check(path+" · "+user,response.status_code==200)
        return response.json()["data"]
    sources=get("/collection/sources")["items"]
    check("登记来源齐全",{seed["id"] for seed in SOURCE_SEEDS} <= {source["id"] for source in sources})
    check("候选教育厅未混入成功采集",any(s["id"]=="hainan_education" and not s["enabled"] and not s["last_success"] for s in sources))
    check("服务真实心跳在线",get("/collection/status")["online"])
    rows=[]
    for region in ["CN","460000"]:
        for year in [2023,2024,2025]:
            for stage in ["primary","junior","senior"]:
                payload=get(f"/public/statistics?region={region}&year={year}&education_stage={stage}")
                items=payload["items"];rows+=items
                check(f"{region}/{year}/{stage}四指标及来源",len(items)==4 and all(r.get("version_id") and r.get("url") for r in items))
                check(f"{region}/{year}/{stage}三类规模统计有效",all(r["value"] is not None and r.get("evidence") for r in items if r["metric"]!="student_teacher_ratio"))
    check("72个统计单元/69个值/3个缺项",len(rows)==72 and sum(r["value"] is not None for r in rows)==69)
    catalog=get("/public/resources?page_size=100")
    check("至少一条真实培训公告",any(r["source_id"]=="ncet_training" and r["type"]=="training_notice" and "id=" in r["url"] for r in catalog["items"]))
    check("8条培训公告PDF均有提取状态",sum(bool(r.get("pdf_artifacts")) and all(p["state"]=="parsed" for p in r["pdf_artifacts"]) for r in catalog["items"] if r["source_id"]=="ncet_training")>=8)
    eligible=get("/public/resources?eligible=true&page_size=100")
    check("外地定向/过期/报道未列入个人参考",all(r["applicable"] and r["validity"] not in ("expired","event_ended") and r["type"]!="training_report" for r in eligible["items"]))
    runs=get("/collection/runs?page_size=100")["items"]
    check("教育部/海南/培训均有实时成功记录",all(any(r["source_id"]==sid and r["status"] in ("succeeded","no_updates") and r["report"]["processed"]>0 for r in runs) for sid in ("moe_statistics","hainan_statistics","ncet_training")))
    check("全国及海南重复采集无新增",all(any(r["source_id"]==sid and r["status"]=="no_updates" for r in runs) for sid in ("moe_statistics","hainan_statistics")))
    for username in sessions:
        get("/public/statistics?region=CN",username)
        if username!="admin":
            response=requests.get(base+"/collection/sources",headers=sessions[username],timeout=20)
            check(username+"不可管理采集",response.status_code==403)
    response=requests.get(base+"/public/resources?teacher_id=2",headers=sessions["teacher"],timeout=20)
    check("教师不能借参考接口读取他人上下文",response.status_code==404)
    for kind in ("statistics","resources"):
        response=requests.get(base+"/public/exports/"+kind,headers=sessions["admin"],timeout=30)
        book=load_workbook(io.BytesIO(response.content))
        check(kind+"实际XLSX可打开",response.status_code==200 and book.active.max_row>=5)
    before=ROOT/"data"/"samples"/"before-public-enrichment.json"
    private={}
    if before.exists():
        snapshot=json.loads(before.read_text(encoding="utf-8"))
        with sqlite3.connect(ROOT/"data"/"teacher_portrait.db") as connection:
            for table,expected in snapshot.items():
                # 表名来自本地、固定的验收快照，不接受外部请求输入。
                records=connection.execute('SELECT * FROM "'+table+'" ORDER BY 1').fetchall()
                digest=hashlib.sha256(json.dumps(records,ensure_ascii=False,default=str).encode()).hexdigest()
                private[table]={"count":len(records),"sha256":digest,"unchanged":digest==expected["sha256"]}
                check("个人仓库未改变："+table,private[table]["unchanged"] and len(records)==expected["count"])
    report={"tested_at":datetime.now(timezone.utc).isoformat(),"checks":checks,"total":len(checks),
        "passed":sum(c["passed"] for c in checks),"current_statistic_cells":len(rows),"valid_values":sum(r["value"] is not None for r in rows),
        "resources":catalog["total"],"private_integrity":private,
        "limitations":["OCR仍需原图核验；未知费用、学时与发布日期保持缺失；2025海南生师比未取得","海南教育厅403候选源未启用","仅登记入口与本次目录页，不宣称全量"],
        "live_runs":[{"id":r["id"],"source_id":r["source_id"],"status":r["status"],"report":r["report"]} for r in runs[:12]]}
    target=ROOT/"data"/"samples"/"public-smoke-report.json";target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    for headers in sessions.values():requests.post(base+"/auth/logout",headers=headers,timeout=10)
    print("公开流水线HTTP验收通过",report["passed"],"/",report["total"],"报告：",target)
    return report

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--demo",action="store_true",required=True,help="仅验证已初始化演示账号的本地环境")
    parser.add_argument("--base",default="http://127.0.0.1:5000/api")
    args=parser.parse_args();verify(args.base)
