"""DOCX -> proposta estruturada de componentes. Sem inferir regras clinicas executaveis."""
from io import BytesIO
import re
from docx import Document

SECTION_NAMES = ('condições específicas', 'riscos (', 'alto risco', 'profilaxia farmacológica', 'profilaxia mecânica')

def norm(s):
    return re.sub(r'\s+', ' ', s).strip()

def parse_word(data):
    doc = Document(BytesIO(data))
    paragraphs=[]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    text=norm(p.text)
                    if text: paragraphs.append(text)
    if not paragraphs:
        paragraphs=[norm(p.text) for p in doc.paragraphs if norm(p.text)]
    fields=[];sections=[];notes=[];section='Identificação';title=paragraphs[0] if paragraphs else 'Documento importado';pending=None
    def add(label,typ='TEXT',options=None,role='field',review=True):
        if len(fields)>=250:return
        fields.append({'section':section,'label':norm(label)[:190],'type':typ,'options':options or [],'required':False,'reuseIdentifier':None,'reviewRequired':review,'role':role})
    def start(label):
        nonlocal section,pending
        if pending and pending['options']:
            add(pending['label'],'RADIOBUTTON',pending['options'])
        section=label.strip().rstrip(':');pending=None
        if section not in sections:sections.append(section)
    for idx,text in enumerate(paragraphs):
        low=text.lower()
        if idx==0 and ('protocolo' in low or 'avaliação' in low):continue
        if low.startswith('obs:') or low.startswith('no caso de outra dose'):
            notes.append(text);continue
        if low.startswith('condições específicas'):start('Condições específicas');continue
        if low.startswith('riscos (') or low=='riscos:':start('Avaliação de riscos');continue
        if low=='alto risco':start('Alto risco');continue
        if low=='profilaxia farmacológica':start('Profilaxia farmacológica');continue
        if low=='profilaxia mecânica':start('Profilaxia mecânica');continue
        if low.startswith('profilaxia farmacológica de escolha'):
            pending={'label':'Profilaxia farmacológica de escolha','options':[]};continue
        if low.startswith('profilaxia mecânica de escolha'):
            if pending and pending['options']:add(pending['label'],'RADIOBUTTON',pending['options'])
            pending=None;continue
        if re.match(r'^há contraindicação\s*:',low):
            add('Há contraindicação?', 'RADIOBUTTON',['Sim','Não']);continue
        if re.match(r'^se sim\s*[-–]\s*qual',low):
            add('Qual contraindicação?', 'TEXTAREA');continue
        if pending and (low.startswith('enoxaparina') or low.startswith('heparina não fracionada') or low.startswith('outra dose')):
            if low.startswith('outra dose'):
                pending['options'].append('Outra dose')
                add('Qual medicamento e dose?', 'TEXTAREA')
            else:pending['options'].append(text)
            continue
        if pending and pending['options']:
            # Finish the single-choice group before the next unrelated block.
            field={'section':section,'label':pending['label'],'type':'RADIOBUTTON','options':pending['options'], 'required':False,'reuseIdentifier':None,'reviewRequired':True,'role':'field'}
            position=next((i for i,f in enumerate(fields) if f['section']==section and f['label']=='Qual medicamento e dose?'),len(fields))
            fields.insert(position,field);pending=None
        if low.startswith('fisioterapia motora'):
            add('Fisioterapia motora','RADIOBUTTON',['1x/dia','2x/dia']);continue
        if 'fisioterapia respiratória e motora 3x/dia' in low:
            add('Fisioterapia respiratória e motora 3x/dia (UTI)','CHECKBOX');continue
        if re.match(r'^escore\s*:',low):add('Escore Pádua','TEXT',role='calculated');continue
        if re.match(r'^risco calculado\s*:',low):add('Classificação de risco','TEXT',role='calculated');continue
        if low.startswith('última avaliação de risco de tev'):
            add('Última avaliação de risco de TEV','TEXTAREA',role='history');continue
        if low.startswith('preenchedor atual'):add('Preenchedor atual','TEXT');continue
        if low.startswith('risco avaliado'):add('Risco avaliado anteriormente','TEXT');continue
        if low.startswith('outro:'):
            add('Outro motivo / contraindicação','TEXTAREA');continue
        if low.startswith('nenhum') or low.startswith('nenhuma'):
            add(text,'CHECKBOX');continue
        if section in ('Condições específicas','Avaliação de riscos'):
            add(text,'CHECKBOX');continue
        if section=='Profilaxia farmacológica' and any(low.startswith(x) for x in ['sangramento','úlcera','uso de anticoagulação','plaquetopenia','hipersensibilidade','avc hemorrágico','punção']):
            add(text,'CHECKBOX');continue
        if section=='Profilaxia mecânica' and any(low.startswith(x) for x in ['deambulação','meias elásticas','compressor pneumático']):
            add(text,'CHECKBOX');continue
        if len(text)<3:continue
        # Unrecognized material remains an explicit review item, not a guessed clinical field.
        if ':' in text and len(text)<140:
            label=text.split(':',1)[0]
            if re.search(r'[_]{3,}',text):add(label,'TEXTAREA' if 'qual' in low else 'TEXT')
            else:notes.append(text)
        else:notes.append(text)
    if pending and pending['options']:
        add(pending['label'],'RADIOBUTTON',pending['options'])
    scores={'neoplasia em atividade':3,'tvp ou ep pregressas':3,'mobilidade reduzida':3,'trombofilia conhecida':3,'traumatismo e/ou cirurgia < 30 dias':2,'idade > 70 anos':1,'icc ou insuficiência respiratória':1,'iam ou avci':1,'infecção ou distúrbio reumatológico':1,'imc > 30 kg/m2':1,'uso de contraceptivo, terapia de reposição ou terapia hormonal.':1}
    for f in fields:
        if f['section']=='Avaliação de riscos' and f['type']=='CHECKBOX':
            f['scoreSuggested']=scores.get(f['label'].lower())
    return {'name':title,'fields':fields,'headings':sections,'totalLines':len(paragraphs),'omittedLongLines':0,'notes':notes,
            'warning':'Tipos sugeridos por estrutura e contexto do Word. Validar todos os campos, opcoes, pontuacoes e regras com a equipe clinica. Nao gera prescricoes.'}
