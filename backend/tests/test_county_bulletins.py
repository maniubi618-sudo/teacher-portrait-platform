import csv
import io

from openpyxl import load_workbook

from backend.app.collection.http import FetchError, FetchResult
from backend.app.collection.pipeline import enqueue, execute_run, store_document
from backend.app.collection.sources import initialize_sources
from backend.app.collection.yearbooks import CITIES, area_id
from backend.app.extensions import db
from backend.app.models import PublicDocument, PublicDocumentVersion, PublicSource, User


class BulletinClient:
    def __init__(self, text, title="2025年琼海市国民经济和社会发展统计公报"):
        self.title = title
        self.text = text

    def fetch(self, url, conditional=None):
        if self.text is None:
            raise FetchError("测试连接中断", 503)
        body = f"""<html><meta name="ArticleTitle" content="{self.title}">
        <body><p>十、科学技术和教育</p><p>{self.text}</p>
        <p>十一、卫生</p><p>本公报数据为初步统计数，最终核实数以统计年鉴公布的数据为准。</p></body></html>"""
        return FetchResult(url, 200, body.encode(), {})


def run_for(source, user, http):
    run, _ = enqueue(source.id, user)
    execute_run(run.id, http)
    return run


def test_county_revisions_keep_current_values_and_scope(app, client, headers, tmp_path):
    app.config["PUBLIC_RAW_DIR"] = str(tmp_path)
    region = area_id("琼海市")
    with app.app_context():
        initialize_sources()
        source = db.session.get(PublicSource, "qionghai_bulletin")
        user = User.query.filter_by(username="admin").one()
        body = "普通初中（含完全中学）19所，专任教师1750人，初中在校学生23382人。" \
               "普通小学43所（含教学点），专任教师2200人。" \
               "普通中学教师900人，初中在校学生23382人；高中阶段学生2000人。"
        assert run_for(source, user, BulletinClient(body)).status == "succeeded"
        first = PublicDocument.query.one().current_version_id
        assert run_for(source, user, BulletinClient(body)).status == "no_updates"
        updated = run_for(source, user, BulletinClient(body.replace("1750人", "1751人")))
        assert updated.report["updated"] == 1
        latest = PublicDocument.query.one().current_version_id
        assert latest != first and PublicDocumentVersion.query.count() == 2
        rejected = BulletinClient(body, "2025年琼海市嘉积镇国民经济和社会发展统计公报")
        assert run_for(source, user, rejected).status == "failed"
        assert run_for(source, user, BulletinClient(None)).status == "failed"
        assert PublicDocument.query.one().current_version_id == latest

    base = "/api/public/statistics"
    result = client.get(f"{base}?year=2025&region={region}", headers=headers).json["data"]
    junior = {row["metric"]: row for row in result["items"]}
    assert junior["teachers"]["value"] == 1751
    assert junior["students"]["value"] == 23382
    assert junior["student_teacher_ratio"]["value"] is None
    assert junior["teachers"]["statistic_status"] == "preliminary"
    assert result["coverage"]["metric_counts"]["teachers"] == 1
    assert result["county_ranking"]["items"] == []
    primary = client.get(f"{base}?year=2025&region={region}&education_stage=primary", headers=headers).json["data"]
    assert primary["items"][0]["raw_value"] == "43"
    assert primary["items"][0]["statistic_status"] == "withheld"
    assert primary["items"][0]["value"] is None
    senior = client.get(f"{base}?year=2025&region={region}&education_stage=senior", headers=headers).json["data"]
    assert all(row["value"] is None for row in senior["items"])

    export = "/api/public/exports/statistics?year=2025&scope=counties&county_metric=teachers"
    csv_response = client.get(export + "&format=csv", headers=headers)
    csv_rows = list(csv.DictReader(io.StringIO(csv_response.data.decode("utf-8-sig"))))
    csv_qionghai = next(row for row in csv_rows if row["地区"] == "琼海市")
    assert len(csv_rows) == 18 and float(csv_qionghai["规范值"]) == junior["teachers"]["value"]
    assert csv_qionghai["统计状态"] == "初步统计数"
    book = load_workbook(io.BytesIO(client.get(export, headers=headers).data), read_only=True)
    try:
        columns, *xlsx_rows = list(book.active.values)
        assert any(row[0] == "琼海市" and row[columns.index("规范值")] == 1751 for row in xlsx_rows)
    finally:
        book.close()


def test_county_ranking_requires_one_complete_yearbook_version(app, client, headers, tmp_path):
    app.config["PUBLIC_RAW_DIR"] = str(tmp_path)
    region = area_id("琼海市")
    with app.app_context():
        initialize_sources()
        user = User.query.filter_by(username="admin").one()
        source = db.session.get(PublicSource, "qionghai_bulletin")
        run_for(source, user, BulletinClient("普通初中19所，专任教师17人，在校学生200人。"))
        source = db.session.get(PublicSource, "hainan_yearbooks")
        run, _ = enqueue(source.id, user)
        codes = [area_id(name) for name in CITIES if name != "三沙市"]
        def ingest(url, selected):
            rows = [{"region_code": code, "stat_year": 2025, "education_stage": "junior",
                     "metric": "teachers", "value": 20, "unit": "人", "raw_value": "20",
                     "raw_unit": "人", "evidence": "表21-7", "note": "测试"} for code in selected]
            parts = {"title": "测试年鉴", "text": "测试年鉴", "publication_date": None, "document_date": None,
                     "metadata": {"attachments": []}, "issues": []}
            return store_document(run, source, url, FetchResult(url, 200, b"fixture", {}),
                                  parts, {"regional_statistics": rows, "areas": {}})
        ingest("https://stats.hainan.gov.cn/a.pdf", codes[:9])
        ingest("https://stats.hainan.gov.cn/b.pdf", codes[9:])
        run_id = run.id

    url = f"/api/public/statistics?year=2025&region={region}"
    data = client.get(url, headers=headers).json["data"]
    assert data["coverage"]["metric_counts"]["teachers"] == 18
    assert not data["county_ranking"]["items"]
    assert data["items"][1]["value"] == 20
    assert data["items"][1]["alternative_sources"][0]["value"] == 17
    with app.app_context():
        source = db.session.get(PublicSource, "hainan_yearbooks")
        run = db.session.get(type(run), run_id)
        complete = ingest("https://stats.hainan.gov.cn/c.pdf", codes)
    ranking = client.get(url, headers=headers).json["data"]["county_ranking"]
    assert ranking["version_id"] == complete["version_id"] and len(ranking["items"]) == 18
