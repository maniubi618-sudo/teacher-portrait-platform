"""本地真实HTTP与已采集原件验收；清楚区分实时请求与原始层重放。"""
import hashlib
import io
import json
from pathlib import Path
from datetime import datetime,timezone
import requests
from openpyxl import load_workbook
from backend.config import ROOT
from backend.scripts.verify_public import verify
from backend.app import create_app
from backend.app.extensions import db
from backend.app.collection.yearbooks import area_id
from backend.app.models import PublicDocument,PublicDocumentVersion,PublicRegionalStatistic,PublicArea,CollectionRun,PublicSource,OpenResearchDataset,OpenResearchRecord

def main():
    baseline=verify('http://127.0.0.1:5000/api');checks=[]
    def check(name,value):
        checks.append({'check':name,'passed':bool(value)})
        if not value:raise AssertionError(name)
    response=requests.post('http://127.0.0.1:5000/api/auth/login',json={'username':'admin','password':'Demo@2026'},timeout=15)
    headers={'Authorization':'Bearer '+response.json()['data']['token']}
    def get(path):
        response=requests.get('http://127.0.0.1:5000/api'+path,headers=headers,timeout=30)
        check(path,response.status_code==200)
        return response.json()['data']
    stats=get('/public/statistics?year=2024');areas=[a for a in stats['regions'] if a.get('level')=='yearbook_area']
    check('18个年鉴原列市县，未补造三沙',len(areas)==18 and not any('三沙' in a['name'] for a in areas))
    for year in [2023,2024]:
        for stage in ['primary','junior','senior']:
            comparison=get(f'/public/statistics?year={year}&education_stage={stage}')['regional_comparison']
            check(f'{year}/{stage}18市县三类规模数据',len(comparison)==18 and all(all(row[k] is not None for k in ['schools','teachers','students']) for row in comparison))
    city=get('/public/statistics?region='+areas[0]['id']+'&year=2024')
    check('市县生师比未知，不推算',next(r for r in city['items'] if r['metric']=='student_teacher_ratio')['value'] is None)
    city_2025=get('/public/statistics?region='+area_id('海口市')+'&year=2025')
    check('已发布海口公报逐字段值', [item['value'] for item in city_2025['items']]==[75,9624,126400,None])
    check('公报覆盖可查，统一年鉴尚未取得', city_2025['coverage']['metric_counts']['teachers']>0 and not city_2025['county_ranking']['items'])
    resources=get('/public/resources?page_size=100');courses=[r for r in resources['items'] if r['source_id']=='smartedu_learning']
    check('2门课程79个实际目录条目',len(courses)==2 and sum(len(r['learning_units']) for r in courses)==79)
    check('视频时长不冒充认定学时',all(r['hours'] is None and r['video_seconds']>0 for r in courses))
    notices=[r for r in resources['items'] if r['source_id']=='ncet_training']
    check('公告费用6条以上已明示',sum(r['fee'] is not None for r in notices)>=6)
    check('保留8周4周原文冲突',any(any('冲突' in issue['reason'] for issue in r['issues']) for r in notices))
    digital=get('/public/digital-indicators')['items'];check('7条数字化背景指标含海南相对倍数',len(digital)==7 and any(r['region']=='460000' and r['value']==5 and r['unit']=='倍' for r in digital))
    datasets=get('/public/research-datasets')['items'];dataset=datasets[0]
    check('外部科研样本149响应19条目，非海南',len(datasets)==1 and dataset['sample_count']==149 and dataset['summary']['item_count']==19 and '印度尼西亚' in dataset['population'])
    check('量表端点缺失明确标记假设',any(i['field']=='scale' for i in dataset['issues']))
    for kind in ['digital','research','resources']:
        response=requests.get('http://127.0.0.1:5000/api/public/exports/'+kind,headers=headers,timeout=30)
        check(kind+'导出实际可读取',response.status_code==200 and load_workbook(io.BytesIO(response.content)).active.max_row>2)
    with create_app().app_context():
        check('351条年鉴原表记录',PublicRegionalStatistic.query.join(PublicDocumentVersion).join(PublicDocument).join(PublicSource).filter(PublicSource.kind=='yearbook').count()==351)
        check('独立科研记录149行',OpenResearchRecord.query.filter_by(dataset_id=dataset['id']).count()==149)
        current=[]
        for doc in PublicDocument.query.all():
            version=db.session.get(PublicDocumentVersion,doc.current_version_id)
            path=ROOT/'data/public_raw'/version.raw_path
            check('原件摘要匹配#'+str(version.id),path.exists() and hashlib.file_digest(path.open('rb'),'sha256').hexdigest()==version.raw_hash)
            current.append({'title':doc.title,'url':doc.url,'version':version.id,'raw_hash':version.raw_hash,'acquisition_mode':version.metadata_json.get('acquisition_mode','live_http'),'original_downloaded_at':version.metadata_json.get('original_downloaded_at')})
        source_status=[{'id':s.id,'status':s.availability,'last_error':s.last_error} for s in PublicSource.query.all()]
        count_tables=len(db.metadata.tables)
    report={'checked_at':datetime.now(timezone.utc).isoformat(),'base_checks':baseline['passed'],'checks':checks,'passed':sum(c['passed'] for c in checks),'total':len(checks),'counts':{'tables':count_tables,'current_documents':len(current),'province_cells':72,'province_values':69,'province_missing':3,'yearbook_rows':351,'listed_hainan_areas':18,'public_resources':resources['total'],'training_pdfs':8,'course_units':79,'digital_indicators':7,'external_samples':149,'external_items':19},'private_integrity':baseline['private_integrity'],'sources':current,'source_status':source_status,'limitations':['2025海南三学段明示生师比及统一年鉴表未取得，市县已发布公报数据','全国公报不含全部省份及学校逐校数据，本期只有全国/海南/年鉴18市县','2门课程实时HTTP500；使用本轮已实际下载的HTTP200原件重放，保留最新访问错误','一条培训HTML重试连接失败，使用已采集HTML/PDF原件；不是再次实时HTTP成功','开放问卷为印度尼西亚样本；量表端点未明确，1—5为演示质检假设，7分记录隔离待确认','Mendeley下载节点TLS失败，未取得其文件，未导入宣称的7415样本','原文未明示的学时、费用、日期、认定资格仍保留未知','未获取或替代本校教师日志、培训完成、复测数据']}
    (ROOT/'data/samples/enrichment-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    requests.post('http://127.0.0.1:5000/api/auth/logout',headers=headers,timeout=15)
    print('公开数据补充验收',report['passed'],'/',report['total'],'，原有HTTP检查',baseline['passed'],'；当前资料',report['counts'])
if __name__=='__main__':main()
