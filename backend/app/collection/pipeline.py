import hashlib
import json
import uuid
import shutil
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from sqlalchemy.exc import IntegrityError
from flask import current_app
from ..extensions import db
from ..models import (PublicSource,CollectionRun,PublicDocument,PublicDocumentVersion,PublicStatistic,
    PublicResource,CollectorRuntime,User,utcnow)
from ..models import PublicArea,PublicRegionalStatistic,PublicDigitalIndicator,OpenResearchDataset,OpenResearchRecord
from ..utils.responses import ApiError
from backend.config import ROOT
from .http import PublicHttpClient,canonical_url,FetchError
from .parsers import document_parts,statistics,resources,discover,discover_directories,listing_hints,ParseError

MAX_DETAILS=30
def global_admin(user):
    return bool(user and user.active and user.role=="admin" and not user.school_id and not user.region_id)

def require_global(user):
    if not global_admin(user):raise ApiError("只有全局管理员可管理公开采集和定时计划",403)

def new_report():
    return {"discovered":0,"processed":0,"new":0,"updated":0,"unchanged":0,"filtered":0,"failed":0,
        "pages":[],"discovery_errors":[],"warnings":[],"queue_urls":[],"quality_issues":0,
        "coverage":{"max_details":MAX_DETAILS,"statistics_since":2023,"note":"仅覆盖登记入口与本次发现页面，不宣称全网全量"}}

def enqueue(source_id,user,trigger="manual",request_key=None,parent=None):
    require_global(user)
    source=db.session.get(PublicSource,source_id)
    if not source:raise ApiError("来源不存在",404)
    if not source.enabled:raise ApiError("来源已关闭；启用后才能执行",409)
    request_key=request_key or uuid.uuid4().hex
    existing=db.session.scalar(db.select(CollectionRun).where(
        (CollectionRun.request_key==request_key)|((CollectionRun.source_id==source_id)&(CollectionRun.active_slot==1))))
    if existing:return existing,False
    report=new_report()
    if parent:
        done={p["url"] for p in parent.report.get("pages",[]) if p["status"] not in ("failed",)}
        pending=[u for u in parent.report.get("queue_urls",[]) if u not in done]
        failed=[p["url"] for p in parent.report.get("pages",[]) if p["status"]=="failed"]
        report["retry_urls"]=list(dict.fromkeys(failed+pending))
        report["listing_hints"]=parent.report.get("listing_hints",{})
        report["retry_discovery"]=[p["url"] for p in parent.report.get("discovery_errors",[])]
        report["exclude_urls"]=list(done)
        if not report["retry_urls"] and not report["retry_discovery"]:raise ApiError("此任务没有需要重试的页面")
    run=CollectionRun(id=uuid.uuid4().hex,source_id=source_id,owner_id=user.id,trigger=trigger,
        request_key=request_key,active_slot=1,parent_id=parent.id if parent else None,status="queued",report=report)
    try:db.session.add(run);db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing=db.session.scalar(db.select(CollectionRun).where(
            (CollectionRun.request_key==request_key)|((CollectionRun.source_id==source_id)&(CollectionRun.active_slot==1))))
        if existing:return existing,False
        raise
    return run,True

def progress(run,stage,report):
    run.stage=stage;run.report=json.loads(json.dumps(report,ensure_ascii=False))
    db.session.commit()

def runtime_heartbeat(state="idle"):
    runtime=db.session.get(CollectorRuntime,1)
    if runtime:
        runtime.state=state;runtime.heartbeat_at=utcnow();db.session.commit()

def store_document(run,source,url,response,parts,parsed):
    url_hash=hashlib.sha256(url.encode()).hexdigest()
    doc=db.session.scalar(db.select(PublicDocument).where(PublicDocument.source_id==source.id,PublicDocument.url_hash==url_hash))
    is_new=doc is None
    if not doc:
        doc=PublicDocument(source_id=source.id,url_hash=url_hash,url=url,title=parts["title"])
        db.session.add(doc);db.session.flush()
    from .pdf_support import sha256_file
    raw_hash = sha256_file(response.path) if response.path else hashlib.sha256(response.body).hexdigest()
    county_evidence = {}
    if source.kind == "county_bulletin":
        county_evidence = {"raw_hash": raw_hash, "statistic_status": parts["metadata"]["statistic_status"],
                           "statistic_status_evidence": parts["metadata"]["statistic_status_evidence"]}
    content_hash=hashlib.sha256(json.dumps({**county_evidence,"text":parts["text"],"title":parts["title"],
        "publication":parts["publication_date"],"document_date":parts["document_date"],
        "attachments":parts["metadata"].get("attachments",[]),
        "date_evidence":{key:parts["metadata"].get(key) for key in ("metadata_publication_date","visible_publication_date")},
        "artifact_checksums":parts['metadata'].get('attachment_checksums',[]),
        "tabular_digest":hashlib.sha256(json.dumps(parsed,ensure_ascii=False,sort_keys=True,default=str).encode()).hexdigest() if source.kind in ('yearbook','research','indicator','county_bulletin') else None,
        "parser":source.parser_version},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    existing=db.session.scalar(db.select(PublicDocumentVersion).where(
        PublicDocumentVersion.document_id==doc.id,PublicDocumentVersion.content_hash==content_hash))
    doc.checked_at=utcnow();doc.etag=response.headers.get("ETag");doc.last_modified=response.headers.get("Last-Modified")
    if existing:
        # 包括来源回退到先前版本的情况：当前指针与实际网页内容一致。
        changed=doc.current_version_id!=existing.id
        doc.current_version_id=existing.id;doc.title=parts["title"]
        if changed:source.public_version+=1
        db.session.commit()
        return {"url":url,"title":doc.title,"status":"updated" if changed else "unchanged","document_id":doc.id,"version_id":existing.id,"issues":len(existing.issues)}
    root=Path(current_app.config.get("PUBLIC_RAW_DIR",ROOT/"data"/"public_raw"))
    relative=Path(source.id)/(raw_hash+('.pdf' if getattr(response,'path',None) else '.html'));target=root/relative
    target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():
        temporary=target.with_suffix(".tmp")
        if getattr(response,'path',None):shutil.copyfile(response.path,temporary)
        else:temporary.write_bytes(response.body)
        temporary.replace(target)
    metadata={**parts["metadata"],"final_url":response.url,"response_content_type":response.headers.get("Content-Type"),
        "http_status":response.status,"acquisition_mode":response.headers.get('X-Acquisition-Mode','live_http'),
        "original_downloaded_at":response.headers.get('X-Original-Downloaded-At'),
        "attachment_extraction":"parsed" if parts['metadata'].get('pdf_artifacts') else "links_only"}
    metadata["attachments"]=[{**x,"url":urljoin(url,x["url"])} for x in metadata.get("attachments",[])]
    issues=parsed.get("issues",parts["issues"])
    version=PublicDocumentVersion(document_id=doc.id,run_id=run.id,content_hash=content_hash,raw_hash=raw_hash,
        raw_path=relative.as_posix(),parser_version=source.parser_version,publication_date=parts["publication_date"],
        document_date=parts["document_date"],metadata_json=metadata,issues=issues)
    db.session.add(version);db.session.flush()
    if 'statistics' in parsed:
        for item in parsed["statistics"]:db.session.add(PublicStatistic(version_id=version.id,region_code=source.region_code,**item))
    elif 'regional_statistics' in parsed:
        for code,name in parsed['areas'].items():
            area=db.session.get(PublicArea,code)
            if not area:db.session.add(PublicArea(id=code,name=name,version_id=version.id,note='HN前缀为平台内部编号。'))
            else:area.version_id=version.id
        for item in parsed['regional_statistics']:db.session.add(PublicRegionalStatistic(version_id=version.id,**item))
    elif 'indicators' in parsed:
        for item in parsed['indicators']:db.session.add(PublicDigitalIndicator(version_id=version.id,**item))
    elif 'research' in parsed:
        dataset=OpenResearchDataset(version_id=version.id,**parsed['research']);db.session.add(dataset);db.session.flush()
        db.session.execute(db.insert(OpenResearchRecord),[{'dataset_id':dataset.id,'row_number':parsed.get('record_rows',list(range(1,len(parsed['records'])+1)))[i],'values':record} for i,record in enumerate(parsed['records'])])
    else:db.session.add(PublicResource(version_id=version.id,**parsed))
    previous=db.session.get(PublicDocumentVersion,doc.current_version_id) if doc.current_version_id else None
    reason="首次采集" if is_new else "解析规则升级，保留原版本" if previous and previous.parser_version!=source.parser_version else "原文或提取元数据变化"
    doc.current_version_id=version.id;doc.title=parts["title"];source.public_version+=1
    db.session.commit()
    return {"url":url,"title":doc.title,"status":"new" if is_new else "updated","document_id":doc.id,"change_reason":reason,
        "version_id":version.id,"issues":len(issues),"statistic_rows":len(parsed.get("statistics",parsed.get('regional_statistics',[]))),'research_rows':len(parsed.get('records',[]))}

def execute_run(run_id,client=None):
    run=db.session.get(CollectionRun,run_id)
    if not run or run.status!="queued":return
    source=db.session.get(PublicSource,run.source_id)
    owner=db.session.get(User,run.owner_id)
    if not global_admin(owner) or not source.enabled:
        run.status="failed";run.active_slot=None;run.finished_at=utcnow();run.stage="账号权限或来源状态已变化"
        run.report={**run.report,"error":run.stage};db.session.commit();return
    # 条件更新认领；命令行与服务不能同时消费同一条任务。
    changed=db.session.execute(db.update(CollectionRun).where(CollectionRun.id==run_id,CollectionRun.status=="queued")
        .values(status="running",started_at=utcnow()))
    db.session.commit()
    if changed.rowcount!=1:return
    db.session.refresh(run)
    report=dict(run.report);report["source_config"]={"entry_urls":source.entry_urls,"discovery_urls":source.discovery_urls,"parser_version":source.parser_version}
    own_client=client is None
    client=client or PublicHttpClient(source.hosts,heartbeat=lambda:runtime_heartbeat("running"),max_bytes=512*1024*1024 if source.kind=='yearbook' else 8*1024*1024)
    try:
        progress(run,"发现页面",report)
        retry="retry_urls" in report
        urls=list(report.get("retry_urls",source.entry_urls))
        directories=list(report.get("retry_discovery",source.discovery_urls));visited=set()
        for directory in directories:
            if directory in visited:continue
            if len(visited)>=12:
                report["coverage"]["directory_limit_reached"]=True;break
            visited.add(directory)
            try:
                response=client.fetch(directory)
                actual_directory=canonical_url(response.url.replace("http://","https://",1),source.hosts)
                for child in discover_directories(response.body,actual_directory,source):
                    if child not in directories:directories.append(child)
                discovered=discover(response.body,actual_directory,source)
                urls.extend(discovered)
                folder=Path(current_app.config.get("PUBLIC_RAW_DIR",ROOT/"data"/"public_raw"))/source.id
                folder.mkdir(parents=True,exist_ok=True)
                digest=hashlib.sha256(response.body).hexdigest();path=folder/(digest+".listing.html")
                if not path.exists():path.write_bytes(response.body)
                report.setdefault("discovery_snapshots",[]).append({"url":directory,"final_url":response.url,"raw_hash":digest,
                    "raw_path":source.id+"/"+path.name,"discovered_urls":discovered})
                if source.kind=="training":
                    hints=listing_hints(response.body,actual_directory,source)
                    urls.extend(hints)
                    for value in hints.values():value["listing_raw_path"]=source.id+"/"+path.name
                    report.setdefault("listing_hints",{}).update(hints)
            except Exception as exc:
                report["discovery_errors"].append({"url":directory,"error":str(exc)[:500],"http_status":getattr(exc,"status",None)})
            progress(run,"发现页面",report)
        report["coverage"]["directory_pages"]=len(visited)
        excludes=set(report.get("exclude_urls",[]))
        normalized=[]
        for url in urls:
            try:url=canonical_url(url,source.hosts)
            except (FetchError,ValueError):continue
            if url not in normalized and url not in excludes:normalized.append(url)
        report["discovered"]=len(normalized);report["discovered_urls"]=normalized;report["queue_urls"]=normalized[:MAX_DETAILS]
        report["coverage"]["limit_reached"]=len(normalized)>MAX_DETAILS
        progress(run,"采集原文",report)
        for url in report["queue_urls"]:
            db.session.refresh(source)
            if not source.enabled:raise RuntimeError("来源已被关闭，当前任务中断")
            try:
                doc=db.session.scalar(db.select(PublicDocument).where(PublicDocument.source_id==source.id,
                    PublicDocument.url_hash==hashlib.sha256(url.encode()).hexdigest()))
                headers={}
                current=db.session.get(PublicDocumentVersion,doc.current_version_id) if doc and doc.current_version_id else None
                if current and current.parser_version==source.parser_version and source.id!="sanya_bulletin":
                    if doc.etag:headers["If-None-Match"]=doc.etag
                    if doc.last_modified:headers["If-Modified-Since"]=doc.last_modified
                progress(run,"采集原文",report)
                if source.kind=='yearbook' or (source.kind=='county_bulletin' and urlsplit(url).path.lower().endswith('.pdf')):
                    path=Path(current_app.config.get('PUBLIC_RAW_DIR',ROOT/'data'/'public_raw'))/source.id/(hashlib.sha256(url.encode()).hexdigest()+'.download')
                    response=client.download(url,path,headers)
                else:response=client.fetch(url,headers)
                if response.status==304 and doc:
                    doc.checked_at=utcnow();db.session.commit()
                    item={"url":url,"title":doc.title,"status":"unchanged","document_id":doc.id,"version_id":doc.current_version_id}
                else:
                    progress(run,"提取与清洗",report)
                    if source.kind=='yearbook':
                        from .yearbooks import yearbook_parts
                        parts,parsed=yearbook_parts(response.path,url,lambda *_:runtime_heartbeat('running'))
                    elif source.kind=='county_bulletin':
                        from .county_bulletins import county_parts
                        archive = Path(current_app.config.get("PUBLIC_RAW_DIR", ROOT / "data/public_raw")) / source.id
                        parts, parsed = county_parts(response, source, archive, client, lambda *_: runtime_heartbeat("running"))
                    elif source.kind=='research':
                        from .research import research_parts
                        parts,parsed=research_parts(response,client,lambda:runtime_heartbeat('running'))
                    elif source.kind=='learning':
                        from .resource_enrichment import learning_parts
                        parts=learning_parts(response.body)
                    else:parts=document_parts(response.body)
                    hint=report.get("listing_hints",{}).get(url)
                    if hint and source.kind=="training" and parts["metadata"].get("attachments"):
                        parts["title"]=hint["title"];parts["text"]=hint["summary"]
                        parts["metadata"].update({"extraction_scope":"listing_metadata; PDF待提取","listing_evidence":hint})
                        parts["issues"].append({"field":"attachment","reason":"公告正文为PDF，仅提取公开目录标题和摘要；附件待提取"})

                    progress(run,"口径校验",report)
                    if source.kind=='statistics':parsed=statistics(parts)
                    elif source.kind=='indicator':
                        from .digital import parse_digital
                        parsed=parse_digital(parts,source.region_code)
                    elif source.kind == "teacher_portal" or source.id in ("hainnu_ai_training", "cse_ai_seminar"):
                        from .teacher_resources import reviewed_resource
                        parsed = reviewed_resource(parts, source.id, response)
                    elif source.kind not in ('yearbook','research','county_bulletin'):
                        from .resource_enrichment import enrich_attachments,training_fields,enrich_learning
                        pages=enrich_attachments(parts,lambda:runtime_heartbeat('running'),getattr(client,'attachment_client',None)) if source.kind=='training' else []
                        if source.id == "moe_ai_2026":
                            from .teacher_resources import record_policy_date_conflict
                            record_policy_date_conflict(parts)
                        parsed=resources(parts,source.kind,source.region_code)
                        if source.kind=='training':parsed=training_fields(parts,parsed,pages)
                        elif source.kind=='learning':parsed=enrich_learning(parts,parsed)
                    progress(run,"分层入库",report)
                    item=store_document(run,source,url,response,parts,parsed)
                report[item["status"]]+=1;report["quality_issues"]+=item.get("issues",0)
            except Exception as exc:
                db.session.rollback()
                item={"url":url,"status":"failed","error":str(exc)[:700],"http_status":getattr(exc,"status",None)}
                report["failed"]+=1
            report["processed"]+=1;report["pages"].append(item)
            progress(run,"分层入库",report)
        report["warnings"]=list(dict.fromkeys(getattr(client,"warnings",[])))[:30]
        successes=report["new"]+report["updated"]+report["unchanged"]
        failures=report["failed"]+len(report["discovery_errors"])
        run.status="partial" if successes and failures else "failed" if failures else "succeeded" if report["new"]+report["updated"] else "no_updates"
        run.stage="完成" if run.status!="failed" else "采集失败"
        problems=[p for p in report["pages"]+report["discovery_errors"] if p.get("error")]
        if successes or (not failures and directories):
            archived=report.get('acquisition_mode')=='verified-original-replay'
            source.availability="partial" if failures else "archived" if archived else "available";source.last_success=utcnow()
            if not archived:source.last_error=problems[-1]["error"][:1000] if problems else None
        elif failures:
            source.availability="restricted" if any(p.get("http_status")==403 for p in problems) else "error"
            source.last_error=problems[-1]["error"][:1000] if problems else "没有取得有效页面"
    except Exception as exc:
        db.session.rollback();run=db.session.get(CollectionRun,run_id)
        run.status="interrupted";run.stage="处理中断";report["error"]=str(exc)[:700]
    finally:
        if own_client:client.close()
        run.report=json.loads(json.dumps(report,ensure_ascii=False));run.active_slot=None;run.finished_at=utcnow()
        db.session.commit()

def recover_interrupted():
    runs=list(db.session.scalars(db.select(CollectionRun).where(CollectionRun.status=="running")))
    for run in runs:
        run.status="interrupted";run.stage="上次服务异常退出，可重试";run.active_slot=None;run.finished_at=utcnow()
    db.session.commit()
    return len(runs)
