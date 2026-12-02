"""将本轮已实际下载的官方原件重放入流水线，避免重复传输大年鉴。
只接收匹配登记URL、PDF签名、实际SHA256的清单；报告标记为原件重放。
"""
import argparse
import json
from pathlib import Path
from datetime import datetime,timezone
from backend.app import create_app
from backend.app.extensions import db
from backend.app.models import User,CollectionRun,PublicSource
from backend.app.collection.pipeline import enqueue,execute_run
from backend.app.collection.http import FetchResult
from backend.app.collection.pdf_support import sha256_file
from backend.app.collection.sources import initialize_sources

class DownloadedOriginals:
    warnings=['本任务处理已实时下载并校验的官方原件；属于原始层重放，不代表再次HTTP采集。']
    def __init__(self,manifest,attachments=None):
        self.items={row['url']:row for row in manifest}
        self.attachment_client=DownloadedOriginals(attachments) if attachments else None
    def download(self,url,destination,conditional=None):
        row=self.items.get(url)
        if not row:raise ValueError('登记原件清单中没有该URL')
        path=Path(row['path']).resolve()
        if not path.exists() or sha256_file(path)!=row['sha256']:raise ValueError('原件文件缺失或SHA256不符')
        with path.open('rb') as file:
            if file.read(5)!=b'%PDF-':raise ValueError('原件不是PDF')
        return FetchResult(url,200,b'',{'Content-Type':'application/pdf','X-Acquisition-Mode':'verified-original-replay','X-Original-Downloaded-At':row['downloaded_at']},str(path))
    def close(self):pass

    def fetch(self,url,conditional=None):
        row=self.items.get(url)
        if not row:raise ValueError('登记原件清单中没有该URL')
        path=Path(row['path']).resolve()
        if not path.exists() or sha256_file(path)!=row['sha256']:raise ValueError('原件文件缺失或SHA256不符')
        return FetchResult(url,200,path.read_bytes(),{'Content-Type':'application/pdf' if path.suffix=='.pdf' else 'text/html','X-Acquisition-Mode':'verified-original-replay','X-Original-Downloaded-At':row['downloaded_at']})

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--manifest',required=True);parser.add_argument('--attachments-manifest');parser.add_argument('--username',default='admin');parser.add_argument('--source',default='hainan_yearbooks');args=parser.parse_args()
    manifest=json.loads(Path(args.manifest).read_text(encoding='utf-8'))
    # 复用单机进程锁，重放与网页/定时服务不能重叠。
    from filelock import FileLock
    from backend.config import ROOT
    with FileLock(str(ROOT/'data'/'collector.lock'),timeout=0):
        with create_app().app_context():
            initialize_sources();user=db.session.scalar(db.select(User).where(User.username==args.username))
            run,_=enqueue(args.source,user,'raw_replay')
            if db.session.get(PublicSource,args.source).kind=='training':
                previous=CollectionRun.query.filter(CollectionRun.source_id==args.source,CollectionRun.id!=run.id).order_by(CollectionRun.created_at.desc()).all()
                hints={}
                for old in reversed(previous):hints.update(old.report.get('listing_hints',{}))
                run.report={**run.report,'retry_urls':[r['url'] for r in manifest],'retry_discovery':[],'listing_hints':hints}
            run.report={**run.report,'acquisition_mode':'verified-original-replay'};db.session.commit()
            attachments=json.loads(Path(args.attachments_manifest).read_text(encoding='utf-8')) if args.attachments_manifest else None
            execute_run(run.id,DownloadedOriginals(manifest,attachments))
            print(run.id,run.status,run.report)
