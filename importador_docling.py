"""Docling-based structural importer. No clinical decisions, no AI or network requests.
Optional dependency: docling. Returns the same fields schema as the existing editor.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import re

CHECK_RE = re.compile(r'[\u2610\u2611\u2612\u25a1\u25a0\u25cb\u25ef]|(?<!\w)\[\s?[xX]?\s?\]|(?<!\w)\(\s?\)')

def clean(s): return re.sub(r'\s+', ' ', str(s or '')).strip()

def extract_blocks(document):
    """Iterate DoclingDocument elements in reading order, including table cells."""
    blocks=[]
    for item,level in document.iterate_items():
        kind=type(item).__name__.lower()
        label=str(getattr(item,'label','')).lower()
        if 'table' in kind:
            try:
                table=item.export_to_dataframe()
                rows=[list(table.columns)] + table.fillna('').astype(str).values.tolist()
                blocks.append({'kind':'table','rows':[[clean(x) for x in row] for row in rows], 'level':level})
            except Exception:
                blocks.append({'kind':'table','rows':[], 'level':level})
        elif 'text' in kind or 'title' in kind or 'heading' in kind or 'list' in kind:
            text=clean(getattr(item,'text',''))
            if text:blocks.append({'kind':'heading' if any(x in label or x in kind for x in ('title','heading','section_header')) else 'text','text':text,'level':level})
    return blocks

def infer_fields(blocks):
    fields=[];notes=[];sections=[];section='Geral';title='Documento importado';pending=None
    def add(text,typ='TEXT',opts=None,origin='text',review=True):
        if len(fields)>=250:return
        fields.append({'section':section,'label':clean(text)[:190], 'type':typ,'options':opts or [],
          'required':False,'reuseIdentifier':None,'reviewRequired':review,'sourceKind':origin})
    def classify(text,origin='text'):
        nonlocal pending
        text=clean(text)
        if not text:return
        if CHECK_RE.search(text):
            # A line with multiple checkboxes is a question with multiple selectable alternatives.
            parts=[clean(p) for p in CHECK_RE.split(text) if clean(p)]
            if len(parts)>=2:
                kind='RADIOBUTTON' if len(parts)==2 and {x.casefold().strip(' .:') for x in parts}=={'sim','não'} else 'CHECKBOX'
                add('Alternativas de '+section if len(parts[0])>85 else ' / '.join(parts[:2])[:120], kind,parts,origin)
            else:add(CHECK_RE.sub('',text).strip(),'CHECKBOX',origin=origin)
        elif re.search(r'\b(data|dt\.|nascimento)\b',text,re.I) and len(text)<110:add(text,'DATE',origin=origin)
        elif re.search(r'\b(observa[cç][oõ]es|justificativa|descri[cç][aã]o|conduta)\b',text,re.I):add(text,'TEXTAREA',origin=origin)
        elif re.search(r'[:?]\s*_{2,}|_{4,}',text):add(re.sub(r'_{2,}','',text).strip(' :'),'TEXT',origin=origin)
        elif text.endswith('?') or text.endswith(':'):add(text,'TEXT',origin=origin)
        else:notes.append(text)
    for block in blocks:
        if block['kind']=='heading':
            text=block['text'];
            if title=='Documento importado':title=text
            else:
                section=text[:110];sections.append(section)
            continue
        if block['kind']=='table':
            rows=block['rows']
            for row in rows:
                nonempty=[x for x in row if x]
                if not nonempty:continue
                if len(nonempty)>=2 and all(CHECK_RE.search(x) for x in nonempty):
                    options=[CHECK_RE.sub('',x).strip() for x in nonempty]
                    add('Alternativas de '+section,'CHECKBOX',options,'table')
                elif len(nonempty)>=2 and all(len(x)<80 for x in nonempty) and any(CHECK_RE.search(x) for x in nonempty):
                    options=[CHECK_RE.sub('',x).strip() for x in nonempty]
                    add('Alternativas de '+section,'CHECKBOX',options,'table')
                else:
                    for cell in nonempty:classify(cell,'table')
        else:classify(block['text'])
    return {'name':title,'fields':fields,'headings':sections,'totalLines':len(blocks),'notes':notes,
      'warning':'Extração estrutural Docling. Tipos e alternativas são sugestões; revisar antes de gerar metadados MV.'}

def parse_docling(data,filename):
    try:
        from docling.document_converter import DocumentConverter
    except ImportError as e:
        raise RuntimeError('Docling não instalado. Instale as dependências descritas no README para ativar a importação estrutural.') from e
    suffix=Path(filename).suffix.lower()
    if suffix not in ('.docx','.pdf'):raise ValueError('Formato aceito: .docx ou .pdf')
    with TemporaryDirectory(prefix='mvpep_docling_') as directory:
        path=Path(directory)/('entrada'+suffix)
        path.write_bytes(data)
        result=DocumentConverter().convert(str(path))
        doc=result.document
        blocks=extract_blocks(doc)
        response=infer_fields(blocks)
        response['engine']='docling'
        response['structuralBlocks']=len(blocks)
        response['tables']=sum(b['kind']=='table' for b in blocks)
        return response
