"""Extract explicitly reported education figures from registered county bulletins."""
import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from backend.config import ROOT

from .http import canonical_url

from .parsers import METRICS, STAGES, ParseError, date_text, document_parts
from .pdf_support import read_pdf
from .yearbooks import area_id

# Each source is bound to the full jurisdiction named in its bulletin.
COUNTY_SOURCES = {
    "haikou_bulletin": ("海口市", "https://szb.hkwb.net/epaper/xml/hkrb/20260409/A05B20260409C.pdf"),
    "qionghai_bulletin": ("琼海市", "https://qionghai.hainan.gov.cn/zfxxgkzl/bm/tjj/gkml/202604/t20260422_4063195.html"),
    "danzhou_bulletin": ("儋州市", "https://www.danzhou.gov.cn/danzhou/zfxxgkzl/bm/tjj/gkml/202604/t20260424_4065555.html"),
    "sanya_bulletin": ("三亚市", "https://tjj.sanya.gov.cn/tjjsite/gmjjxx/202603/e5cddcdc259b454887ac3d3713e8db42.shtml"),
    "tunchang_bulletin": ("屯昌县", "https://tunchang.hainan.gov.cn/xxgkzl/xgbmxxgk/xtjj/zfxxgkml26/202607/t20260713_4109295.html"),
    "wenchang_bulletin": ("文昌市", "https://wenchang.hainan.gov.cn/wenchang/tjgb/202604/a28ed57434c04f01967efac8fe0e1f69.shtml"),
    "ledong_bulletin": ("乐东县", "https://ledong.hainan.gov.cn/ledong/tjgb/202605/8baf46b30f0d4d01b26463dc6b0b61be.shtml"),
    "chengmai_bulletin": ("澄迈县", "https://chengmai.hainan.gov.cn/chengmai/tjgb/202610/08181ad1825b468c8deb4058ecb6a309.shtml"),
    "changjiang_bulletin": ("昌江县", "https://changjiang.hainan.gov.cn/changjiang/tjgb/202605/e6c8c4d7370f41e8a7c304d1dbb73fe7.shtml"),
    "wanning_bulletin": ("万宁市", "https://wanning.hainan.gov.cn/zfxxgk/sgbmgk/tjj/gkml/202605/t20260511_4072729.html"),
    "dongfang_bulletin": ("东方市", "https://dongfang.hainan.gov.cn/xxgkzl/stjj/xxgkml/202605/t20260529_4083885.html"),
    "lingao_bulletin": ("临高县", "https://lingao.hainan.gov.cn/xxgkzl/tongjiju/xxgkml/202605/t20260529_4083957.html"),
    "dingan_bulletin": ("定安县", "https://dingan.hainan.gov.cn/dingan/zfxxgkzl/bm/tjj/gkml/202605/t20260529_4084042.html"),
    "baoting_bulletin": ("保亭县", "https://baoting.hainan.gov.cn/zfxxgk/xgbmgk/tjj/gkml/202606/t20260625_4099234.html"),
    "qiongzhong_bulletin": ("琼中县", "https://qiongzhong.hainan.gov.cn/xxgkzl/tongjiju/xxgkml/202605/t20260527_4082750.html"),
}

CHAPTER = re.compile(r"(?m)^[ \t　]*(?:[一二三四五六七八九十]+、|[（(][一二三四五六七八九十]+[）)])[^\n]*(?:\n和教育(?=\n|$))?")
PARENTHESES = re.compile(r"（[^）]*）|\([^)]*\)")
EDUCATION_HEADING = re.compile(r"(?m)^[ \t　]*教[ \t　\n]*育[ \t　]*$")
STAGE_START = re.compile(
    r"(?P<primary>普通小学|小学(?=\d|数量|阶段(?:招生|在校)|在校|专任教师|[（(:：]))"
    r"|(?P<junior>普通初中|初中(?=\d+所|阶段(?:招生|在校)|在校|专任教师|[（(:：]))"
    r"|(?P<senior>普通高中(?:阶段)?|普通高级中学)"
    r"|(?P<other>普通高等学校|普通高等教育|中等职业教育|中等职业学校|市职校|普通中学|完全中学|"
    r"完全小学|初级中学|高中阶段|综合高级中学|九年一贯制学校(?=\d)|幼儿园|特殊教育)"
)
NUM = r"(?P<number>\d+(?:[,，]\d{3})*(?:\.\d+)?)"
PERSON_UNIT = r"(?P<unit>[万亿]?人)"
PATTERNS = {
    "schools": re.compile(r"^(?:学校数|学校|校数|数量)?(?:共?有|为)?" + NUM + r"(?P<unit>[万亿]?所)"),
    "teachers": re.compile(r"专任教师(?:数)?(?:共?有|为)?" + NUM + PERSON_UNIT),
    "students": re.compile(r"在校(?:学)?生(?:人?数)?(?:共?有|为)?" + NUM + PERSON_UNIT),
    "student_teacher_ratio": re.compile(r"生师比(?:为)?" + NUM + r"(?P<unit>[:：]1)(?!\d)"),
}
UNITS = {"schools": "所", "teachers": "人", "students": "人", "student_teacher_ratio": "学生/教师"}


def compact(text):
    return re.sub(r"\s+", "", text)


def education_pages(pages):
    """Limit extraction to education chapters or explicit education subheadings."""
    selected = []
    active = False
    in_subsection = False
    for number, text in pages:
        start = 0
        headings = sorted([*CHAPTER.finditer(text), *EDUCATION_HEADING.finditer(text)], key=lambda h: h.start())
        for heading in headings:
            label = compact(heading.group())
            education = "教育" in label
            subsection = label.startswith(("（", "(")) or label == "教育"
            if active and not education and (in_subsection or not subsection):
                selected.append((number, text[start:heading.start()]))
                return selected
            if education:
                if not active or subsection:
                    start = heading.end()
                active = True
                in_subsection = subsection
        if active:
            selected.append((number, text[start:]))
    return selected


def stage_anchors(text):
    # Parenthetical qualifications belong to the surrounding stage, not to a new stage.
    masked = PARENTHESES.sub(lambda match: " " * len(match.group()), text)
    anchors = []
    for match in STAGE_START.finditer(masked):
        repeated_stage = (anchors and anchors[-1].lastgroup == match.lastgroup
                          and match.group() in ("小学", "初中")
                          and masked[match.end():].startswith("在校"))
        if not repeated_stage:
            anchors.append(match)
    return anchors


def is_combined_school_subtotal(text, anchor):
    """A complete secondary school's initial-stage subtotal is narrower than the county."""
    return bool(re.search(r"其中高中在校学生\d+(?:\.\d+)?[万亿]?人[，,]$",
                          text[max(0, anchor.start() - 45):anchor.start()]))


def parse_county_fields(pages, region, year):
    segments = education_pages(pages)
    text = "".join(compact(segment) for _, segment in segments)
    page_ends = []
    offset = 0
    for page, segment in segments:
        offset += len(compact(segment))
        page_ends.append((offset, page))

    candidates = {}
    rejected = {}
    anchors = stage_anchors(text)
    for i, anchor in enumerate(anchors):
        stage = anchor.lastgroup
        if stage == "other":
            continue
        end = anchors[i + 1].start() if i + 1 < len(anchors) else len(text)
        segment = text[anchor.end():end]
        # A parenthesis after the school count or label can change the school universe.
        head = re.match(r"(?P<label>（[^）]*）|\([^)]*\))?", segment)
        label = head.group("label") or ""
        content = segment[len(label):]
        school = PATTERNS["schools"].match(content)
        if stage == "junior" and is_combined_school_subtotal(text, anchor):
            continue
        # Some bulletins introduce the stage school count before the label.
        prefix = re.search(r"(?:有|共有)(\d+)所$", text[max(0, anchor.start() - 12):anchor.start()])
        if prefix and stage == "senior" and not school:
            from_prefix = PATTERNS["schools"].match(prefix[1] + "所")
        else:
            from_prefix = None
        school_label = label
        if school:
            following = re.match(r"（[^）]*）|\([^)]*\)", content[school.end():])
            if following:
                school_label += following.group()
        for metric, pattern in PATTERNS.items():
            match = (school or from_prefix) if metric == "schools" else pattern.search(content)
            if not match:
                continue
            key = (stage, metric)
            raw = match.group("number")
            raw_unit = "X:1" if metric == "student_teacher_ratio" else match.group("unit")
            factor = 100000000 if raw_unit.startswith("亿") else 10000 if raw_unit.startswith("万") else 1
            value = Decimal(raw.replace(",", "").replace("，", "")) * factor
            if not 0 <= value <= 10_000_000 or (metric == "student_teacher_ratio" and value == 0):
                raise ParseError("市县公报统计值超出合理范围")
            position = anchor.end() + len(label) + match.start()
            page = next((number for length, number in page_ends if position < length), None)
            snippet_start = anchor.start() - len(prefix.group()) if metric == "schools" and from_prefix else anchor.start()
            snippet_end = min(end, position + len(match.group()) + 22)
            snippet = text[snippet_start:snippet_end]
            if len(snippet) > 230:
                snippet = anchor.group() + "… " + text[max(anchor.end(), position - 14):snippet_end]
            note = "公报原文提取"
            if factor != 1:
                note += "，单位换算沿用原文精度"
            if school_label and metric == "schools":
                note += "。" + school_label
            row = {"region_code": region, "stat_year": year, "education_stage": stage, "metric": metric,
                   "raw_value": raw, "raw_unit": raw_unit, "value": value, "unit": UNITS[metric],
                   "evidence": (f"PDF第{page}页：" if page else "") + snippet[:240], "note": note}
            if metric == "schools" and "教学点" in school_label and "不含教学点" not in school_label:
                row.update(value=None, note="公报小学校数含教学点，待取得普通小学校数")
                rejected[key] = row
            else:
                candidates.setdefault(key, []).append(row)

    accepted = {}
    for key, matches in candidates.items():
        if len({(row["value"], row["raw_unit"]) for row in matches}) == 1 and key not in rejected:
            accepted[key] = matches[0]
        else:
            rejected[key] = "同一学段和指标出现口径差异或不一致数值，待核实"
    return accepted, rejected


def complete_fields(accepted, rejected, region, year):
    if not accepted:
        raise ParseError("教育章节未取得可核实的分学段数据")
    rows, issues = [], []
    for stage in STAGES:
        for metric in METRICS:
            key = (stage, metric)
            if key in accepted:
                rows.append(accepted[key])
                continue
            hold = rejected.get(key, "公报未明示该学段的同口径字段")
            if isinstance(hold, dict):
                rows.append(hold)
                issues.append({"field": f"{stage}.{metric}", "reason": hold["note"]})
                continue
            note = hold
            issues.append({"field": f"{stage}.{metric}", "reason": note})
            rows.append({"region_code": region, "stat_year": year, "education_stage": stage,
                         "metric": metric, "unit": UNITS[metric], "value": None, "note": note})
    return rows, issues


def reviewed_sanya(response, client, cache_dir, region):
    # The issuing bureau publishes an image-only bulletin. Apply reviewed cells
    # only when both the education image and its footnote match their originals.
    review = json.loads((ROOT / "data/reviews/sanya-bulletin-2025.json").read_text(encoding="utf-8"))
    soup = BeautifulSoup(response.body, "html.parser")
    images = soup.select("#news_content ucapcontent img[src]")
    attachments = []
    for label, title in (("education", "教育章节原图"), ("notes", "统计口径注释原图")):
        page = review[f"{label}_page"]
        if len(images) < page:
            raise ParseError("三亚公报图片页次变化，需重新核验")
        url = canonical_url(urljoin(response.url, images[page - 1]["src"]), client.hosts)
        downloaded = client.fetch(url)
        digest = hashlib.sha256(downloaded.body).hexdigest()
        if digest != review[f"{label}_sha256"]:
            raise ParseError(f"三亚公报第{page}页原图已变更，需重新核验")
        archive = Path(cache_dir) / (digest + ".png")
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(downloaded.body)
        attachments.append({"title": title, "url": url, "sha256": digest, "page": page,
                            "raw_path": archive.relative_to(Path(cache_dir).parent).as_posix()})
    accepted = {}
    for row in review["fields"]:
        stage, metric = row["stage"], row["metric"]
        unit = UNITS[metric]
        accepted[stage, metric] = {
            "region_code": region, "stat_year": 2025, "education_stage": stage, "metric": metric,
            "raw_value": row["raw_value"], "raw_unit": unit, "value": Decimal(row["raw_value"]), "unit": unit,
            "evidence": f"原图第{review['education_page']}页：" + row["evidence"], "note": "公报原图逐项核对",
        }
    return accepted, {tuple(k.split(".")): v for k, v in review["rejected"].items()}, attachments, review["status_evidence"]


def county_parts(response, source, cache_dir, client=None, heartbeat=None):
    name, _ = COUNTY_SOURCES[source.id]
    official_name = {"乐东县": "乐东黎族自治县", "昌江县": "昌江黎族自治县", "保亭县": "保亭"}.get(name, name)
    title_pattern = re.compile(r"(20\d{2})年" + re.escape(official_name) + r"(?:国民)?经济[和与]社会发展统计公报")
    if response.path:
        pdf = read_pdf(response.path, cache_dir=cache_dir, heartbeat=heartbeat, ocr=False)
        pages = [(page["page"], page["text"]) for page in pdf["pages"]]
        text = "\n".join(text for _, text in pages)
        title = title_pattern.search(compact(text))
        # The newspaper page also contains unrelated notices. Keep only the
        # bulletin's education excerpt and the statistical-status footnote.
        print_date = re.search(r"20\d{2}年\d{1,2}月\d{1,2}日星期", compact(text))
        parts = {"publication_date": date_text(print_date.group()) if print_date else None,
                 "document_date": None, "issues": [],
                 "metadata": {"attachments": [], "extraction_scope": "公报 PDF 教育章节", "pdf_page_count": len(pages)}}
    else:
        parts = document_parts(response.body)
        text = parts["text"]
        pages = [(None, text)]
        title = title_pattern.match(compact(parts["title"]))
    if not title or int(title.group(1)) != 2025:
        raise ParseError(f"原文标题与登记的{name}2025年市县公报不一致")
    if response.path and "海口市统计局" not in compact(text):
        raise ParseError("PDF未识别到登记发布机构")
    region = area_id(name)
    if source.id == "sanya_bulletin":
        fields, rejected, attachments, status_evidence = reviewed_sanya(response, client, cache_dir, region)
        parts["metadata"].update(attachments=attachments, extraction_scope="公报原图逐项核验",
                                 attachment_checksums=[entry["sha256"] for entry in attachments])
    else:
        fields, rejected = parse_county_fields(pages, region, 2025)
        match = re.search(r"(?:本?公报)(?:中各项|大部分|部分)?(?:统计)?数据为初步(?:统计|核算)数"
                          r"(?:[，,]部分数据为预[计估]数)?", compact(text))
        if source.id == "lingao_bulletin" and (field := fields.get(("primary", "teachers"))) and field["value"] == 58:
            fields.pop(("primary", "teachers"))
            rejected["primary", "teachers"] = {
                **field, "value": None,
                "note": "公报明示58人，数量异常，待发布方核实",
            }

        status_evidence = match.group() if match else None
    rows, issues = complete_fields(fields, rejected, region, 2025)
    status = "unspecified"
    if status_evidence:
        status = "partly_preliminary" if "部分" in status_evidence else "preliminary"
    parts.update(title=title.group(), text="\n".join(row["evidence"] for row in rows if row.get("evidence")),
                 issues=parts["issues"] + issues)
    parts["metadata"].update(statistic_status=status, statistic_status_evidence=status_evidence)
    return parts, {"regional_statistics": rows, "areas": {region: name}, "issues": parts["issues"]}
