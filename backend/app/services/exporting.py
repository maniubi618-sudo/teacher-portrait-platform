import csv
import io
import json
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from flask import send_file

def safe_cell(value):
    if isinstance(value,(dict,list)): value=json.dumps(value,ensure_ascii=False)
    if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@")): return "'"+value
    return value

def file_response(rows,name,format="xlsx",notes=None):
    columns=list(rows[0]) if rows else ["说明"]
    if not rows: rows=[{"说明":"当前条件下没有可导出的有效数据"}]
    if format=="csv":
        text=io.StringIO();writer=csv.DictWriter(text,fieldnames=columns);writer.writeheader()
        writer.writerows({k:safe_cell(row.get(k)) for k in columns} for row in rows)
        stream=io.BytesIO(text.getvalue().encode("utf-8-sig"));mimetype="text/csv; charset=utf-8"
    else:
        book=Workbook();sheet=book.active;sheet.title="数据结果"
        sheet.append(columns)
        for row in rows: sheet.append([safe_cell(row.get(k)) for k in columns])
        sheet.freeze_panes="A2";sheet.auto_filter.ref=sheet.dimensions
        for cell in sheet[1]:
            cell.fill=PatternFill("solid",fgColor="18365A");cell.font=Font(color="FFFFFF",bold=True);cell.alignment=Alignment(vertical="center")
        for i,col in enumerate(columns,1):
            sheet.column_dimensions[get_column_letter(i)].width=min(55,max(16,len(str(col))*2.2))
        note=book.create_sheet("口径与来源")
        for line in notes or ["本文件来自教师画像平台；含模拟演示数据时，不可作为真实调研结果。"]: note.append([line])
        note.column_dimensions["A"].width=110
        stream=io.BytesIO();book.save(stream);stream.seek(0);mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    stream.seek(0)
    return send_file(stream,mimetype=mimetype,as_attachment=True,download_name=name+"."+format)
