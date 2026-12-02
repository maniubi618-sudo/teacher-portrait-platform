from pathlib import Path
import pandas as pd
from backend.config import ROOT
from backend.app.services.importing import KINDS, template_data

def create_templates():
    folder=ROOT/"data"/"templates";folder.mkdir(parents=True,exist_ok=True)
    count=0
    for kind in KINDS:
        frame=pd.DataFrame(template_data(kind))
        for extension in ("csv","xlsx"):
            target=folder/(kind+"."+extension)
            if target.exists(): continue
            if extension=="csv": frame.to_csv(target,index=False,encoding="utf-8-sig")
            else: frame.to_excel(target,index=False,engine="openpyxl")
            count+=1
    return count

if __name__=="__main__":
    print("新增模板文件：",create_templates())
