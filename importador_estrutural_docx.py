"""Fallback estrutural DOCX, independente do TEV. Extrai tabelas e caixas de seleção.
Não decide se opções são exclusivas ou múltiplas sem indicação explícita.
"""
from io import BytesIO
import re
from docx import Document

MARK=re.compile(r'[☐☑☒□■]')
def clean(t):return re.sub(r'\s+',' ',str(t or '')).strip()
def parse_structural_docx(raw):
    doc=Document(BytesIO(raw)); fields=[];notes=[];headings=[];section='Geral';title='Documento importado'
    def add(label,typ='TEXT',options=None,review=True):
        label=clean(label).strip(' :')
        if not label or len(fields)>=250:return
        fields.append({'section':section,'label':label[:190],'type':typ,'options':options or [],'required':False,
                       'reuseIdentifier':None,'reviewRequired':review,'sourceKind':'docx-table'})
    def section_or_title(text):
        nonlocal section,title
        text=clean(text)
        if not text:return
        if title=='Documento importado' and ('DOCUMENTO' in text.upper() or 'PROTOCOLO' in text.upper()):title=text;return
        if re.match(r'^\d{1,2}[.)]\s+[A-ZÀ-Ü]',text) or (text.isupper() and len(text)<110):
            section=re.sub(r'^\d{1,2}[.)]\s*','',text).strip();headings.append(section)
    def classify_cell(text):
        text=clean(text)
        if not text:return
        if MARK.search(text):
            first=MARK.search(text)
            lead=text[:first.start()].strip(' :')
            opts=[clean(x).strip(' :_') for x in MARK.split(text)[1:]]
            opts=[x for x in opts if x]
            if len(opts)>=2:
                # Sim/Não is a single answer. Other groups remain multiple-choice
                # suggestions until the clinical owner validates exclusivity.
                normalized={x.casefold().strip(' .:') for x in opts}
                kind='RADIOBUTTON' if len(opts)==2 and normalized=={'sim','não'} else 'CHECKBOX'
                add(lead or 'Seleção de '+section,kind,opts)
                return
            if len(opts)==1:add(opts[0],'CHECKBOX');return
        if len(text)>190:
            notes.append(text);return
        if text.endswith(':') or re.search(r'_{3,}',text):
            label=re.sub(r'_{3,}','',text).strip(' :')
            if re.search(r'\b(data|nascimento)\b',label,re.I):typ='DATE'
            elif re.search(r'\b(observa|hist[oó]ria|alergias|comorbidades|medica[cç][oõ]es|intercorr[eê]ncias|conduta)\b',label,re.I):typ='TEXTAREA'
            else:typ='TEXT'
            add(label,typ);return
        if re.search(r'\b(observa[cç][oõ]es|intercorr[eê]ncias)\b',text,re.I):add(text,'TEXTAREA');return
        # Label-only table cells often represent input positions (vitals, dose, ASA).
        if len(text)<90 and not re.match(r'^(?:HOSPITAL|DOCUMENTO)',text,re.I):add(text,'TEXT')
        else:notes.append(text)
    for table in doc.tables:
        for row in table.rows:
            seen=set();cells=[]
            for cell in row.cells:
                if id(cell._tc) in seen:continue
                seen.add(id(cell._tc));cells.append(cell.text.strip())
            if len(cells)==1 and (re.match(r'^\d{1,2}[.)]',cells[0]) or (cells[0].isupper() and len(cells[0])<110)):
                section_or_title(cells[0]);continue
            j=0
            while j<len(cells):
                text=cells[j]
                if not text:j+=1;continue
                # Common table pattern: field label in one cell, choices in the next.
                if j+1<len(cells) and not MARK.search(text) and MARK.search(cells[j+1]) and not cells[j+1][:MARK.search(cells[j+1]).start()].strip(' :\n'):
                    classify_cell(clean(text)+' '+clean(cells[j+1]));j+=2;continue
                classify_cell(text);j+=1
    return {'name':title,'fields':fields,'headings':headings,'totalLines':len(fields)+len(notes),
            'notes':notes,'engine':'docx-structural-fallback',
            'warning':'Leitura estrutural sem Docling. CHECKBOX/RADIOBUTTON e campos clínicos exigem revisão.'}
