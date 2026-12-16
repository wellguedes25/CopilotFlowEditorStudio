"""FlowEditor V10 JSON builder, adapted from supplied zipBuilder.ts/layoutEngine.ts.
Experimental only. Does not implement clinical rules or guarantee MV import.
"""
import copy, hashlib, json, re, unicodedata
from datetime import datetime
from pathlib import Path
from construtor_floweditor import BuildError
from naming_standard import identifier as naming_identifier
from flowstudio_group import load_destination, apply_destination

ASSETS=Path(__file__).resolve().parent/'assets'
FILES=['5.documents_RESUMO_DE_ALTA.edt','5.documents_TESTE_CAMPOS.edt','5.documents_AVALIACAO_INICIAL.edt']
TYPES={'TEXT','TEXTAREA','DATE','CHECKBOX','RADIOBUTTON','COMBOBOX','LABEL'}
VIS={'TEXT':(1,'Texto'),'TEXTAREA':(2,'Caixa de Texto'),'COMBOBOX':(3,'ComboBox'),'CHECKBOX':(4,'CheckBox'),'RADIOBUTTON':(6,'Radio Button'),'DATE':(9,'Data'),'LABEL':(11,'Label')}

def digest(x):return hashlib.md5(str(x).encode('utf-8')).hexdigest()
def slug(text):
 s=unicodedata.normalize('NFKD',str(text or ''))
 s=''.join(c for c in s if not unicodedata.combining(c)).upper()
 return re.sub('_+','_',re.sub('[^A-Z0-9]+','_',s)).strip('_')[:64]
def templates():
 result={}
 for name in FILES:
  data=json.loads((ASSETS/name).read_text(encoding='utf-8-sig'))
  for lay in data['version']['layouts']:
   for f in lay['ioFieldDTOS']:
    typ=(f.get('visualizationType') or {}).get('identifier')
    if typ not in result and f.get('fieldParent'):
     result[typ]=f
 return result

def props(values, overrides):
 """Mirrors updatePropList: preserve property definitions, null instance ID, hash changed value."""
 out=copy.deepcopy(values or [])
 for entry in out:
  entry['id']=None
  key=(entry.get('property') or {}).get('identifier')
  if key in overrides:
   value=overrides[key]
   entry['value']=None if value is None else str(value)
   entry['hash']=None if value is None else digest(value)
 return out

def new_dto(template, field, idx, doc_ident):
 typ=field['type'];name=str(field['label']).strip();fid=naming_identifier(typ,name,doc_ident,idx,field.get('metadataIdentifier'))
 dto=copy.deepcopy(template);parent_code=99500+idx;dto_id=99600+idx
 vis_id,vis_desc=VIS[typ];now=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
 overrides={'editavel':str(field.get('editable',True)).lower(),'obrigatorio':str(bool(field.get('required'))).lower(),
  'reprocessar':'false','reprocessar_fechado':'true','expor_para_api':'false',
  'cascata_de_regra':'true','hint':name,'descricao_api':fid,'tamanho':str(int(field.get('maxLength') or (4000 if typ=='TEXTAREA' else 200))),
  'criado_por':'FLOWEDITOR','criado_em':now,'importado':'false','migrado':'false',
  'regras_usadas':None,'usado_em':'1','acao':None,'valor_inicial':None,
  'texto_padrao':None,'acao_texto_padrao':None,'parametros_texto_padrao':None,
  'tipo_texto_padrao':None,'requisicao_api':None,'leading':None,'voz':None}
 dto.update(id=dto_id,identifier=fid,name=name,fieldParentId=parent_code,
  fieldParentIdentifier=fid,reprocessed=False,hash=digest(fid))
 dto['visualizationType']={'id':vis_id,'identifier':typ,'description':vis_desc}
 overrides.update({k:str(v) for k,v in (field.get('mvProperties') or {}).items() if v is not None})
 dto['fieldPropertyValues']=props(dto.get('fieldPropertyValues'),overrides)
 apply_destination(dto, load_destination())
 dto['fieldValueDTOS']=[]
 fp=dto['fieldParent'];fp.update(name=name,identifier=fid,code=parent_code,visualizationType=typ)
 fp['fieldPropertyValues']=props(fp.get('fieldPropertyValues'),overrides)
 data=fp['data'];data.update(id=parent_code,name=name,identifier=fid,reprocessed=False,
  hash=digest(fid),visualizationType={'id':vis_id,'identifier':typ,'description':vis_desc})
 raw_options=field.get('options',[])
 if not isinstance(raw_options,list):raise BuildError(f'{name}: alternativas devem ser uma lista.')
 if any(not isinstance(x,str) or not x.strip() for x in raw_options):raise BuildError(f'{name}: alternativa vazia ou inválida. Corrija na interface.')
 options=[x.strip() for x in raw_options]
 if len(options)>30:raise BuildError(f'{name}: máximo de 30 alternativas.')
 if len(set(x.casefold() for x in options))!=len(options):raise BuildError(f'{name}: alternativas duplicadas.')
 if typ in ('RADIOBUTTON','COMBOBOX') and len(options)<2:raise BuildError(f'{name}: configure pelo menos duas alternativas.')
 if len(options)==1 and ',' in options[0]:raise BuildError(f'{name}: revise alternativas separadas por vírgula.')
 if options and typ not in ('CHECKBOX','RADIOBUTTON','COMBOBOX'):
  raise BuildError(f'{name}: alternativas incompatíveis com {typ}')
 if typ in ('RADIOBUTTON','COMBOBOX') and not options:
  raise BuildError(f'{name}: configure as alternativas antes de gerar.')
 fp['fieldValues']=[{'id':None,'value':option,'identifier':None,'selected':False,
  'property':{'id':2,'identifier':'lista_valores','description':'Lista de Valores',
  'defaultValue':None,'keyTranslate':'document.property.list.values'},'order':j}
  for j,option in enumerate(options,1)]
 return dto

def label_dto(template, identifier, text, seq):
 dto=copy.deepcopy(template);dto.update(id=99700+seq,identifier=identifier,name=text,hash=digest(identifier))
 return dto

def layout_fields(fields, template_map, doc_ident, doc_name, is_report=False):
 """Compact single-column layout matching the Studio preview, including inline checkbox labels."""
 children={};dtos=[];y=18;current=None;current_group=None;label_seq=0;tab=1
 # The Studio's dark-teal title was only HTML. Export it as a real FlowEditor LABEL.
 title_id=f'lbl_{doc_ident}_TITLE'
 title=label_dto(template_map['LABEL'],title_id,doc_name.upper(),0)
 dtos.append(title)
 children[title_id]={'identifier':title_id,'id':title_id,'name':doc_name.upper(),'hint':title_id,
  'type':'label','x':25,'y':y,'width':730,'height':42,'sourceCopyId':title['id'],
  'style':{'fontFamily':'Arial','lineHeight':1.5,'fontSize':'16px','fontWeight':'bold',
           'backgroundColor':'#004953','color':'#ffffff','textAlign':'center','zIndex':1}}
 y+=59
 for i,(field,dto) in enumerate(fields,1):
  section=str(field.get('section') or 'Geral');typ=field['type'];label=str(field['label']);fid=dto['identifier']
  if section!=current:
   current=section;label_seq+=1;lid=f'lbl_{doc_ident}_S{label_seq:03}'
   l=label_dto(template_map['LABEL'],lid,section,label_seq);dtos.append(l)
   children[lid]={'identifier':lid,'id':lid,'name':section,'hint':lid,'type':'label','x':25,'y':y,'width':730,'height':28,'sourceCopyId':l['id'],
    'style':{'fontFamily':'Arial','lineHeight':1.5,'fontSize':'12px','fontWeight':'bold','backgroundColor':'#7F7F7F','color':'#20324b','zIndex':1}}
   y+=43
  group=field.get('choiceGroup')
  if group and group!=current_group:
   current_group=group;label_seq+=1;lid=f'lbl_{doc_ident}_G{label_seq:03}'
   group_label=label_dto(template_map['LABEL'],lid,group,label_seq);dtos.append(group_label)
   children[lid]={'identifier':lid,'id':lid,'name':group,'hint':lid,'type':'label',
    'x':42,'y':y,'width':700,'height':23,'sourceCopyId':group_label['id'],
    'style':{'fontFamily':'Arial','fontSize':'12px','fontWeight':'bold','zIndex':1}}
   y+=27
  if not group:current_group=None
  # Checkboxes are compact inline rows in Studio, not a full-width label above a separate box.
  if typ!='CHECKBOX':
   label_seq+=1;lid=f'lbl_{doc_ident}_F{label_seq:03}'
   l=label_dto(template_map['LABEL'],lid,label,label_seq);dtos.append(l)
   children[lid]={'identifier':lid,'id':lid,'name':label,'hint':lid,'type':'label','x':42,'y':y,'width':705,'height':23,'sourceCopyId':l['id'],
    'style':{'fontFamily':'Arial','lineHeight':1.5,'fontSize':'12px','fontWeight':'bold','zIndex':1}}
   y+=25
  dtos.append(dto)
  opts=field.get('options') or []
  height=(72 if typ=='TEXTAREA' else max(30,22*((len(opts)+2)//3)) if typ=='RADIOBUTTON' else 30)
  visual={'TEXT':'text','TEXTAREA':'textarea','DATE':'date','CHECKBOX':'checkbox','RADIOBUTTON':'radiobutton','COMBOBOX':'combobox','LABEL':'label'}[typ]
  layout=field.get('layout') or {}
  pct=max(25,min(100,int(field.get('widthPct') or 100)))
  comp={'metadado':dto['fieldParentId'],'identifier':fid,'visualization':VIS[typ][1],
   'tabIndex':tab,'type':visual,'hint':label,'x':42,'y':y,'width':int(700*pct/100),'height':height,
   'name':label,'id':fid,'sourceCopyId':dto['id'],
   'style':{'fontFamily':'Arial','lineHeight':1,'fontSize':'12px','fontWeight':'bold','zIndex':1}}
  if typ=='RADIOBUTTON':
   comp['jradio']=[{'fontFamily':'Arial','color':'#333333','width':max(50,len(opt)*9+25),
    'fontSize':'12px','value':opt,'height':16} for opt in opts]
   comp['style'].update(margin=0,color='#333333')
  elif typ=='CHECKBOX':
   comp['width']=24;comp['height']=22
   comp['style']={'margin':0,'fontSize':'12px','zIndex':1}
   # A dedicated label to the right preserves the caption and aligns with Studio preview.
   label_seq+=1;lid=f'lbl_{doc_ident}_C{label_seq:03}'
   l=label_dto(template_map['LABEL'],lid,label,label_seq);dtos.append(l)
   children[lid]={'identifier':lid,'id':lid,'name':label,'hint':lid,'type':'label',
    'x':70,'y':y,'width':670,'height':24,'sourceCopyId':l['id'],
    'style':{'fontFamily':'Arial','lineHeight':1.5,'fontSize':'12px','fontWeight':'bold','zIndex':1}}
  if layout:
   for key,lo,hi in [('x',0,740),('y',0,20000),('width',100,746),('height',34,2000)]:
    if key in layout:
     value=int(layout[key]);comp[key]=max(lo,min(hi,value))
   comp['x']=min(comp['x'],max(0,746-comp['width']))
  if is_report:comp.pop('tabIndex',None)
  children[fid]=comp
  y=max(y+(40 if typ=='CHECKBOX' else height+15),int(comp['y'])+int(comp['height'])+20);tab+=1
 return children,dtos,y+40

def make(spec):
 doc=spec.get('document') or {};name=str(doc.get('name') or '').strip();identifier=slug(doc.get('identifier'))
 fields=spec.get('fields') or []
 # A multi-option CHECKBOX in the Studio is a visual group, but the MV
 # CHECKBOX metadata template is one Boolean value. Materialize one
 # independent Boolean metadata field per option to avoid silently losing choices.
 expanded=[]
 for f in fields:
  opts=f.get('options') or []
  if f.get('type')=='CHECKBOX' and len(opts)>1:
   if f.get('reuseIdentifier'):
    raise BuildError('Grupo CHECKBOX com varias alternativas nao pode reutilizar um unico metadado: '+str(f.get('label')))
   for option in opts:
    part=copy.deepcopy(f)
    part['label']=str(option).strip()
    part['options']=[]
    part['choiceGroup']=f.get('label')
    part['metadataIdentifier']=None
    expanded.append(part)
  else:expanded.append(f)
 fields=expanded
 if not name or not identifier or not fields or len(fields)>250:raise BuildError('Documento sem nome, identificador ou campos válidos (máximo 250).')
 templates_map=templates()
 for field in fields:
  if field.get('type') not in TYPES or field.get('type') not in templates_map:raise BuildError('Tipo sem modelo: '+str(field.get('type')))
  if not str(field.get('label') or '').strip():raise BuildError('Campo sem descrição.')
 base=json.loads((ASSETS/'5.documents_TESTE_CAMPOS.edt').read_text(encoding='utf-8-sig'))
 base.update(name=name,identifier=identifier,code=99990,active=True)
 base['data'].update(id=99990,name=name,identifier=identifier)
 version=base['version'];version.update(vlVersion=1,documentId=99990,documentIdentifier=identifier,
  documentName=name,published=False)
 # Identifiers follow corporate naming standard; numeric IDs remain provisional.
 built=[];seen=set();new_ids=set();reused_ids=set()
 catalog={}
 for source_name in FILES:
  ref=json.loads((ASSETS/source_name).read_text(encoding='utf-8-sig'))
  for lay in ref['version']['layouts']:
   for existing in lay['ioFieldDTOS']:
    if existing.get('identifier') and existing.get('fieldParent'):
     catalog.setdefault(existing['identifier'],existing)
 for i,field in enumerate(fields,1):
  reuse=field.get('reuseIdentifier')
  if reuse:
   source=catalog.get(reuse)
   if source is None:raise BuildError('Metadado existente nao encontrado no catalogo: '+reuse)
   if (source.get('visualizationType') or {}).get('identifier')!=field['type']:
    raise BuildError('Tipo incompatível para reutilizacao: '+reuse)
   if field.get('options'):
    raise BuildError('Opcoes novas nao podem sobrescrever metadado reutilizado: '+reuse)
   dto=copy.deepcopy(source)
   if reuse in reused_ids:raise BuildError('Reutilizacao duplicada do mesmo metadado no documento: '+reuse)
   reused_ids.add(reuse)
  else:
   try:dto=new_dto(templates_map[field['type']],field,i,identifier)
   except ValueError as e:raise BuildError(str(e)) from e
   new_ids.add(dto['identifier'])
  if dto['identifier'] in seen:
   if reuse or field.get('metadataIdentifier'):
    raise BuildError('Identificador manual duplicado: '+dto['identifier'])
   # Desambiguar pela secao, sem alterar o prefixo corporativo.
   section=slug(field.get('section') or 'GERAL')[:28]
   base_id=dto['identifier'];candidate=(base_id[:65-len(section)]+'_'+section)[:75]
   n=2
   while candidate in seen:
    candidate=(base_id[:68]+'_'+str(n))[:75];n+=1
   new_ids.discard(dto['identifier']);new_ids.add(candidate)
   dto['identifier']=candidate;dto['fieldParentIdentifier']=candidate
   dto['fieldParent']['identifier']=candidate;dto['fieldParent']['data']['identifier']=candidate
   for block in (dto.get('fieldPropertyValues',[]),dto['fieldParent'].get('fieldPropertyValues',[])):
    for pv in block:
     if (pv.get('property') or {}).get('identifier')=='descricao_api':pv['value']=candidate
  if not reuse and dto['identifier'] in catalog:
   raise BuildError('Identificador de novo metadado ja existe no catalogo: '+dto['identifier'])
  seen.add(dto['identifier']);built.append((field,dto))
 report={'expandedFields':len(fields),'new':len(new_ids),'reused':len(reused_ids),'newIdentifiers':sorted(new_ids),'reusedIdentifiers':sorted(reused_ids),'rulesImplemented':0,'clinicalActionsEnabled':False,
  'importCompatibility':'NAO HOMOLOGADA','warnings':['IDs são provisórios e podem conflitar no ambiente MV.',
  'Regras clínicas e prescrições não implementadas.']}
 for lay in version['layouts']:
  is_report=lay['layoutType']['identifier']=='RELATORIO'
  children,dtos,height=layout_fields(built,templates_map,identifier,name,is_report)
  content=json.loads(lay['content']);content['pageBody']['children']=children;content['pageBody'].setdefault('style',{})['height']=height;content['pageBody']['style']['width']=794
  lay.update(width=794,height=height,rules=[],ioFieldDTOS=dtos,content=json.dumps(content,ensure_ascii=False,separators=(',',':')))
  assert len(children)==len(dtos)
  assert len({d['identifier'] for d in dtos})==len(dtos)
  for d in dtos:
   if d['visualizationType']['identifier']!='LABEL':
    assert d['fieldParentId']==d['fieldParent']['code']==d['fieldParent']['data']['id']
    assert isinstance(d['fieldParent']['visualizationType'],str)
    assert children[d['identifier']]['sourceCopyId']==d['id']
    assert children[d['identifier']]['metadado']==d['fieldParentId']
 return base,report
