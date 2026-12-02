from urllib.parse import urlsplit

from ..extensions import db
from ..models import PublicSource, CollectionSchedule
from .county_bulletins import COUNTY_SOURCES

SOURCE_SEEDS=[
 dict(id="moe_statistics",name="教育部 · 全国教育统计",kind="statistics",region_code="CN",hosts=["www.moe.gov.cn"],enabled=True,
      entry_urls=[
       "https://www.moe.gov.cn/jyb_sjzl/sjzl_fztjgb/202410/t20241024_1159002.html",
       "https://www.moe.gov.cn/jyb_sjzl/sjzl_fztjgb/202506/t20250611_1193760.html",
       "https://www.moe.gov.cn/jyb_sjzl/sjzl_fztjgb/202607/t20260706_1442870.html"],
      discovery_urls=["https://www.moe.gov.cn/jyb_sjzl/sjzl_fztjgb/"]),
 dict(id="hainan_statistics",name="海南省统计局 · 教育章节",kind="statistics",region_code="460000",hosts=["stats.hainan.gov.cn"],enabled=True,
      entry_urls=[
       "https://stats.hainan.gov.cn/tjj/tjgb/fzgb/2023/202402/t20240220_3598617.html",
       "https://stats.hainan.gov.cn/tjj/tjgb/fzgb/2023_87039/202503/t20250313_3832017.html",
       "https://stats.hainan.gov.cn/tjj/tjgb/fzgb/2023_88252/202602/t20260226_4032927.html"],
      discovery_urls=["https://stats.hainan.gov.cn/tjj/tjgb/"]),
 dict(id="moe_policies",name="教育部 · 教师数字素养政策",kind="policy",region_code="CN",hosts=["www.moe.gov.cn","hudong.moe.gov.cn"],enabled=True,
      entry_urls=[
       "https://www.moe.gov.cn/srcsite/A16/s3342/202302/t20230214_1044634.html",
       "https://www.moe.gov.cn/srcsite/A10/s7034/202507/t20250704_1196586.html"],discovery_urls=[]),
 dict(id="ncet_training",name="全国教师网络研修平台 · 公开公告",kind="training",region_code="CN",hosts=["teta.ncet.edu.cn"],enabled=True,
      entry_urls=[],discovery_urls=["https://teta.ncet.edu.cn/neweduc/portal/dj/listBulletin.do"]),
 dict(id="hainan_education",name="海南省教育厅 · 候选入口",kind="policy",region_code="460000",hosts=["edu.hainan.gov.cn"],enabled=False,
      entry_urls=[],discovery_urls=["https://edu.hainan.gov.cn/edu/"],availability="restricted",
      last_error="规划核验时入口返回403；默认关闭，后续可显式检查恢复情况。")
]

SOURCE_SEEDS.extend([
 dict(id='hainan_yearbooks',name='海南省统计局 · 年鉴教育表',kind='yearbook',region_code='460000',hosts=['stats.hainan.gov.cn'],enabled=True,
      entry_urls=['https://stats.hainan.gov.cn/tjj/tjsu/ndsj/2024/202412/P020250116308974141111.pdf',
                  'https://stats.hainan.gov.cn/tjj/tjsu/ndsj/2025/202606/P020260618358658287664.pdf'],discovery_urls=[]),
 dict(id='smartedu_learning',name='国家智慧教育平台 · 数字素养课程',kind='learning',region_code='CN',hosts=['core.teacher.vocational.smartedu.cn'],enabled=True,
      entry_urls=['https://core.teacher.vocational.smartedu.cn/p/course/o/o_1040782114833412096',
                  'https://core.teacher.vocational.smartedu.cn/p/course/skill/detail_906726619855237120'],discovery_urls=[]),
 dict(id='moe_digital_indicators',name='教育部 · 数字教育公开汇总',kind='indicator',region_code='CN',hosts=['www.moe.gov.cn'],enabled=True,
      entry_urls=['https://www.moe.gov.cn/jyb_xwfb/s5147/202401/t20240130_1113352.html',
                  'https://www.moe.gov.cn/jyb_xwfb/s5148/202504/t20250418_1187852.html'],discovery_urls=[]),
 dict(id='zenodo_research',name='Zenodo · 印度尼西亚教师开放问卷（非海南）',kind='research',region_code='external',hosts=['zenodo.org'],enabled=True,
      entry_urls=['https://zenodo.org/records/21076929'],discovery_urls=[]),
])

SOURCE_SEEDS.extend(
    dict(id=source_id, name=f"{county} · 2025年统计公报", kind="county_bulletin",
         region_code="460000", hosts=[urlsplit(url).hostname], enabled=True,
         entry_urls=[url], discovery_urls=[])
    for source_id, (county, url) in COUNTY_SOURCES.items()
)
SOURCE_SEEDS.extend([
    dict(id="moe_ai_2026", name="教育部 · 2026年人工智能+教育行动计划", kind="policy",
         region_code="CN", hosts=["www.moe.gov.cn"], enabled=True,
         entry_urls=["https://www.moe.gov.cn/srcsite/A16/s3342/202604/t20260410_1433240.html"], discovery_urls=[]),
    dict(id="smartedu_teacher_center", name="教育部 · 国家智慧教育平台教师发展中心入口", kind="teacher_portal",
         region_code="CN", hosts=["www.moe.gov.cn"], enabled=True,
         entry_urls=["https://www.moe.gov.cn/jyb_zzjg/huodong/202610/t20261011_1453584.html"], discovery_urls=[]),
    dict(id="cse_ai_seminar", name="中国教育学会 · 中小学信息技术教育研讨会", kind="training",
         region_code="CN", hosts=["www.cse.edu.cn"], enabled=True,
         entry_urls=["https://www.cse.edu.cn/index/detail.html?category=118&id=5176"], discovery_urls=[]),
    dict(id="hainnu_ai_training", name="海南师范大学 · 人工智能专题研修通知", kind="training",
         region_code="460000", hosts=["jxjyxy.hainnu.edu.cn"], enabled=True,
         entry_urls=["https://jxjyxy.hainnu.edu.cn/2026/0615/c1695a166134/page.htm"], discovery_urls=[]),
])


def initialize_sources():
    db.create_all()
    added=0
    for item in SOURCE_SEEDS:
        if not db.session.get(PublicSource,item["id"]):
            db.session.add(PublicSource(**item));added+=1
        db.session.flush()
        # 升级解析规则，不覆盖管理员维护的入口、启停和定时配置。
        db.session.get(PublicSource,item["id"]).parser_version=({"county_bulletin":"1.3",'statistics':'1.2','training':'2.1','yearbook':'2.0','learning':'2.1','indicator':'2.0','research':'2.1'}.get(item['kind'],'1.0' if item['kind']=='teacher_portal' else '1.3'))
        if item['id']=='moe_ai_2026':
            db.session.get(PublicSource,item['id']).parser_version='1.4'
        if item['id']=='hainnu_ai_training':
            db.session.get(PublicSource,item['id']).parser_version='2.2'
        if item['id']=='zenodo_research':
            source=db.session.get(PublicSource,item['id'])
            source.entry_urls=[u.replace('https://zenodo.org/api/records/21076929','https://zenodo.org/records/21076929') for u in source.entry_urls]
        if not db.session.get(CollectionSchedule,item["id"]):
            db.session.add(CollectionSchedule(source_id=item["id"],enabled=False))
    db.session.commit()
    return added
