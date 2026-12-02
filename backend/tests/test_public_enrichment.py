"""离线边界测试；测试构造值不作为真实采集结果。"""
import hashlib
import html
import json
from decimal import Decimal
from types import SimpleNamespace
import pytest
from backend.app.collection.parsers import ParseError,document_parts,resources
from backend.app.collection.yearbooks import parse_yearbook_pages,CITIES,area_id
from backend.app.collection.resource_enrichment import training_fields,enrich_learning
from backend.app.collection.digital import parse_digital
from backend.app.collection.research import research_parts
from backend.app.collection.http import FetchResult,PublicHttpClient,FetchError
from backend.app.collection.queries import public_statistics,public_research
from backend.app.collection.pipeline import enqueue,store_document
from backend.app.collection.sources import initialize_sources
from backend.app.extensions import db
from backend.app.models import User,PublicSource,PublicDocumentVersion,PublicRegionalStatistic

def parts(text,title='离线测试公告'):
    return {'title':title,'text':text,'publication_date':None,'document_date':None,'metadata':{'attachments':[],'html_meta':{}},'issues':[]}

def page(text,number=1):return {'text':text,'page':number,'method':'rapidocr','confidence':.99,'url':'https://res.teta.ncet.edu.cn/test.pdf'}

def test_yearbook_stage_columns_ratio_and_missing_are_not_fabricated():
    text='21-7 各市县普通初中学校情况（2024年）\n'+'\n'.join(n+' 5 20 30 80 10' for n in CITIES[:18])
    parsed=parse_yearbook_pages([page(text)],'离线年鉴')
    assert len(parsed['regional_statistics'])==54 and len(parsed['areas'])==18
    assert {r['education_stage'] for r in parsed['regional_statistics']}=={'junior'}
    assert not any(r['metric']=='student_teacher_ratio' for r in parsed['regional_statistics'])
    assert next(r for r in parsed['regional_statistics'] if r['region_code']==area_id('海口市') and r['metric']=='teachers')['value']==10
    with pytest.raises(ParseError):parse_yearbook_pages([page('21-7 各市县普通初中学校情况（2024年）\n海口市 5 20 30 80 10')],'样例')
    with pytest.raises(ParseError):parse_yearbook_pages([page(text+'\n'+CITIES[0]+' 5 20 30 80 10')],'样例')
    ratios=parse_yearbook_pages([page('21-11 历年各级普通学校生师比\n2024 14.95 13.27 13.04 10.11 ' )],'样例')
    assert [r['value'] for r in ratios['regional_statistics']]==[Decimal('14.95'),Decimal('13.27'),Decimal('13.04')]

def test_training_distinguishes_dates_options_and_original_conflicts():
    p=parts('通知正文', '关于教师人工智能培训的通知')
    raw=resources(p,'training','CN')
    pages=[page('一、培训对象\n全国中小学教师\n二、培训安排\n课程周期：8周\n每次2学时\n选修30课时或50课时\n培训费用标准为6元/人/课时。\n案例提交截至2026年10月30日\n2026年3月30日'),page('课程周期：4周\n总计32学时',2)]
    row=training_fields(p,raw,pages)
    assert row['hours']==32 and row['fee']=='6元/人/课时'
    assert row['valid_until'] is None and p['publication_date'] is None and p['document_date']=='2026-03-30'
    assert [o['value'] for o in p['metadata']['duration_options']]==[30,50]
    assert any(i['field']=='schedule' for i in p['issues'])
    assert p['metadata']['field_evidence']['hours'][0]['page']==2
    row=training_fields(parts('正文'),raw.copy(),[page('每次2学时\n未提供总学时')])
    assert row['hours'] is None

def test_course_duration_not_certified_training_hours():
    p=parts('第一章\nAI备课\n00:10:10\n教学实践\n00:20:20\n随到随学，长期有效')
    row=enrich_learning(p,resources(p,'learning','CN'))
    assert row['hours'] is None and row['validity']=='ongoing'
    assert p['metadata']['video_seconds']==1830 and len(p['metadata']['learning_units'])==2

def test_digital_preserves_hainan_relative_and_does_not_infer_denominator():
    p=parts('截至2024年11月，在海南，全省2024年国家中小学智慧教育平台的访问人次为2022年的5倍多；国家智慧教育公共服务平台累计注册用户超1.63亿，浏览量突破608亿。')
    p['publication_date']='2025-04-18';rows=parse_digital(p,'CN')['indicators']
    hainan=next(r for r in rows if r['region_code']=='460000')
    assert hainan['value']==5 and hainan['unit']=='倍' and hainan['year']==2024 and hainan['qualifier']=='超过'
    assert not any('coverage' in r['key'] for r in rows)
    with pytest.raises(ParseError):parse_digital(parts('建设100个培训基地是未来政策目标，不是现有统计'),'CN')

def test_research_checks_license_checksum_and_does_not_duplicate_files(app,tmp_path):
    with app.app_context():
        app.config['PUBLIC_RAW_DIR']=str(tmp_path)
        # 30个有效响应和1条超界值；两个文件内容相同，不合并为60人。
        csv=(';'.join(['respondent','P1','P3','P4','P5','P6','TOTAL'])+'\n'+'\n'.join(f'{i};1;2;3;4;5;15' for i in range(30))+'\n31;1;2;7;4;5;19\n').encode()
        entries={name:{'key':name,'checksum':'md5:'+hashlib.md5(csv).hexdigest()} for name in ['one.csv','two.csv']}
        record={'id':'21076929','metadata':{'title':'离线测试样本','rights':[{'id':'cc-by-4.0'}],'creators':[],'publication_date':'2026-06-30'},'files':{'entries':entries}}
        def response():
            body='<div data-record="'+html.escape(json.dumps(record),quote=True)+'"></div>'+''.join(f'<a href="/records/21076929/files/{n}?download=1">下载</a>' for n in entries)
            return FetchResult('https://zenodo.org/records/21076929',200,body.encode(),{})
        class Client:
            def fetch(self,url):
                assert '/api/' not in url
                return FetchResult(url,200,csv,{})
        p,parsed=research_parts(response(),Client())
        assert parsed['research']['sample_count']==30 and len(parsed['records'])==30
        assert parsed['research']['summary']['source_files_same_items']
        assert parsed['research']['files'][0]['excluded_rows']==1
        assert 'TOTAL' not in parsed['records'][0] and 'respondent' not in parsed['records'][0]
        record['metadata']['rights']=[]
        with pytest.raises(ParseError,match='许可'):research_parts(response(),Client())
        record['metadata']['rights']=[{'id':'cc-by-4.0'}];entries['one.csv']['checksum']='md5:wrong'
        with pytest.raises(ParseError,match='校验'):research_parts(response(),Client())

def test_field_level_merge_preserves_bulletin_precision_and_scope(app,tmp_path):
    with app.app_context():
        app.config['PUBLIC_RAW_DIR']=str(tmp_path);initialize_sources();user=User.query.filter_by(username='admin').first()
        source=db.session.get(PublicSource,'hainan_statistics');run,_=enqueue(source.id,user)
        p=parts('离线公报原文');p['title']='离线测试公报'
        stats=[{'stat_year':2024,'education_stage':'junior','metric':'teachers','raw_value':'3.26','raw_unit':'万人','value':32600,'unit':'人','evidence':'离线样例','note':'公报原精度'}]
        store_document(run,source,'https://stats.hainan.gov.cn/test',FetchResult('https://stats.hainan.gov.cn/test',200,b'fixture',{}),p,{'statistics':stats})
        source=db.session.get(PublicSource,'hainan_yearbooks');run,_=enqueue(source.id,user)
        raw=[]
        for metric,value,unit in [('teachers',32653,'人'),('student_teacher_ratio',13.27,'学生/教师')]:
            raw.append({'region_code':'460000','stat_year':2024,'education_stage':'junior','metric':metric,'raw_value':str(value),'raw_unit':unit,'value':value,'unit':unit,'evidence':'离线年鉴样例','note':'精确原值'})
        store_document(run,source,'https://stats.hainan.gov.cn/test.pdf',FetchResult('https://stats.hainan.gov.cn/test.pdf',200,b'fixturePDF',{}),parts('离线年鉴'),{'regional_statistics':raw,'areas':{}})
        payload=public_statistics(user,{'region':'460000','year':'2024'})
        row=next(r for r in payload['items'] if r['metric']=='teachers')
        assert row['value']==32600 and row['alternative_sources'][0]['value']==32653
        assert next(r for r in payload['items'] if r['metric']=='student_teacher_ratio')['value']==13.27
        user.role='authority';user.region_id=None;db.session.commit()
        with pytest.raises(Exception) as exc:public_statistics(user,{'region':'460000'})
        assert exc.value.status==403

def test_course_dom_keeps_numbered_titles_separate_from_duration():
    from backend.app.collection.resource_enrichment import learning_parts
    html=b'<html><title>AI course</title><body><div class="content"><div class="chapter"><div class="chapter-title"><span class="title">Chapter 1</span></div><div class="video-title"><div class="title">Lesson 01</div><div class="time">00:10:00</div></div></div><p>This public course introduction supplies enough text for extraction, no actual personal records.</p></div></body></html>'
    p=learning_parts(html);row=enrich_learning(p,resources(p,'learning','CN'))
    assert p['title']=='AI course' and p['metadata']['learning_units'][0]['title']=='Lesson 01'
    assert p['metadata']['video_seconds']==600 and row['hours'] is None


def test_stream_download_keeps_body_out_of_memory_and_304_keeps_file(tmp_path):
    from backend.tests.test_collection_http import Session,Response
    target=tmp_path/'yearbook.pdf';client=PublicHttpClient(['stats.hainan.gov.cn'],interval=0,session=Session([Response(body=b'%PDF-test')]),max_bytes=100)
    result=client._request('https://stats.hainan.gov.cn/test.pdf',destination=target)
    assert result.body==b'' and target.read_bytes()==b'%PDF-test' and result.path==str(target)
    client=PublicHttpClient(['stats.hainan.gov.cn'],interval=0,session=Session([Response(304)]))
    assert client._request('https://stats.hainan.gov.cn/test.pdf',destination=target).status==304
    assert target.read_bytes()==b'%PDF-test'


def test_new_public_endpoints_require_login_and_twenty_sources_can_queue(app,client,headers):
    for path in ['/api/public/digital-indicators','/api/public/research-datasets','/api/public/exports/research','/api/public/exports/digital']:
        assert client.get(path).status_code==401
    with app.app_context():
        initialize_sources()
        ids=[s.id for s in PublicSource.query.filter_by(enabled=True)]
    assert len(ids) >= 20
    assert client.post('/api/collection/runs',headers=headers,json={'source_ids':ids[:20]}).status_code==202
    assert client.get('/api/public/research-datasets',headers=headers).json['data']['items']==[]


def test_original_replay_rejects_wrong_checksum(tmp_path):
    from backend.scripts.process_downloaded_yearbooks import DownloadedOriginals
    path=tmp_path/'test.pdf';path.write_bytes(b'%PDF-unit-test-not-real-source')
    client=DownloadedOriginals([{'url':'https://stats.hainan.gov.cn/test.pdf','path':str(path),'sha256':'wrong','downloaded_at':'2026-11-06T00:00:00Z'}])
    with pytest.raises(ValueError,match='SHA256'):client.download('https://stats.hainan.gov.cn/test.pdf',tmp_path/'out.pdf')
    with pytest.raises(ValueError,match='没有'):client.fetch('https://stats.hainan.gov.cn/unknown')
