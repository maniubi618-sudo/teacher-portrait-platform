"""公开PDF原文与可追溯提取：文本层优先，扫描页可选离线OCR。"""
import hashlib
import json
from pathlib import Path
from pypdf import PdfReader
from .parsers import ParseError

_OCR=None

def sha256_file(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def read_pdf(path,cache_dir=None,page_numbers=None,heartbeat=None,ocr=True,need_boxes=False):
    path=Path(path);digest=sha256_file(path)
    root=Path(cache_dir or path.parent);root.mkdir(parents=True,exist_ok=True)
    cache=root/(digest+'.text-v1.json')
    reader=PdfReader(path)
    if len(reader.pages)>1000:raise ParseError('PDF超过1000页限制')
    selected=list(page_numbers or range(1,len(reader.pages)+1))
    cached=json.loads(cache.read_text(encoding='utf-8')) if cache.exists() else {}
    document=None;pages=[]
    for number in selected:
        if not 1<=number<=len(reader.pages):raise ParseError('PDF页码无效')
        key=str(number);item=cached.get(key)
        needs_layout=bool(item and need_boxes and item.get('method')=='rapidocr' and any('box' not in t for t in item.get('tokens',[])))
        if not item or (ocr and item.get('method')=='pending_ocr') or needs_layout:
            text=reader.pages[number-1].extract_text() or ''
            item={'page':number,'text':text,'method':'pdf_text','confidence':1.0}
            if len(text.strip())<80:
                if ocr:
                    try:
                        global _OCR
                        import numpy as np
                        import pypdfium2 as pdfium
                        from rapidocr_onnxruntime import RapidOCR
                        if _OCR is None:_OCR=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)
                        if document is None:document=pdfium.PdfDocument(path)
                        bitmap=document[number-1].render(scale=2).to_pil().convert('RGB')
                        result,_=_OCR(np.asarray(bitmap))
                        tokens=[{'text':row[1],'confidence':round(float(row[2]),4),'box':[[float(v) for v in pair] for pair in row[0]]} for row in result or []]
                        item={'page':number,'text':'\n'.join(t['text'] for t in tokens),'method':'rapidocr',
                              'confidence':round(float(np.mean([t['confidence'] for t in tokens])),4) if tokens else 0,'tokens':tokens}
                    except ImportError:
                        item.update(method='pending_ocr',confidence=0)
                else:item.update(method='pending_ocr',confidence=0)
            cached[key]=item
        pages.append(item)
        if heartbeat:heartbeat(number,len(selected))
    cache.write_text(json.dumps(cached,ensure_ascii=False,indent=2),encoding='utf-8')
    if document is not None:document.close()
    return {'sha256':digest,'pages':pages,'page_count':len(reader.pages),'text_path':str(cache)}

def field_evidence(pages,pattern,flags=0):
    import re
    matches=[]
    for page in pages:
        text=page['text']
        for match in re.finditer(pattern,text,flags):
            matches.append({'value':match.group(1),'page':page['page'],
                'quote':text[max(0,match.start()-25):match.end()+100],'method':page['method'],'confidence':page['confidence']})
    return matches
