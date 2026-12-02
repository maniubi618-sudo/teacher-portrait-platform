"""原始月度演示数据治理。零值保留，非法值隔离，不用均值伪装观测。"""
import math
from copy import deepcopy

def valid_number(value, minimum, maximum, integer=False):
    if value is None or isinstance(value, bool): return False
    try:
        x = float(value)
        return math.isfinite(x) and minimum <= x <= maximum and (not integer or x.is_integer())
    except (TypeError, ValueError):
        return False

def clean_monthly(payload):
    row, issues = deepcopy(payload), []
    for key, limit, integer in (("tool_count", 1000, True), ("hours", 200, False), ("exam_score", 100, False)):
        value = row.get(key)
        if key == "exam_score" and not row.get("completed"): continue
        if not valid_number(value, 0, limit, integer):
            row[key] = None
            issues.append({"field":key,"reason":"缺失或超出合理范围，保留为空"})
        else:
            converted = int(float(value)) if integer else float(value)
            if isinstance(value, str): issues.append({"field":key,"reason":"已转换数值类型"})
            row[key] = converted
    scenes = row.get("scenes")
    if not isinstance(scenes, list) or len(scenes) != 6 or not all(valid_number(x,0,1000,True) for x in scenes):
        row["scenes"] = None
        issues.append({"field":"scenes","reason":"场景数据缺失或非法"})
    answers = row.get("answers")
    if not isinstance(answers,list) or len(answers) != 8 or not all(valid_number(x,1,5,True) for x in answers):
        row["answers"] = None
        issues.append({"field":"answers","reason":"问卷须包含8个1至5的整数答案"})
    return row, issues
