"""Automatic FlowEditor export preparation using bundled reference corpus.
No speculative metadata reuse: exact normalized label + exact type, otherwise pending.
"""
import json,re,unicodedata,zipfile,io,copy
from pathlib import Path
from construtor_floweditor import build,BuildError
ASSETS=Path(__file__).resolve().parent/'assets'
FILES=['5.documents_RESUMO_DE_ALTA.edt','5.documents_TESTE_CAMPOS.edt','5.documents_AVALIACAO_INICIAL.edt']
def normalized(s):
 s=unicodedata.normalize('NFKD',str(s or ''))
 return re.sub(r'[^a-z0-9]+',' ',''.join(c for c in s if not unicodedata.combining(c)).lower()).strip()
def corpus():
 result=[]
 for file in FILES:
  data=json.loads((ASSETS/file).read_text(encoding='utf-8-sig'))
  for lay in data['version']['layouts']:
   for f in lay['ioFieldDTOS']:
    typ=(f.get('visualizationType') or {}).get('identifier')
    if not typ or typ in ('LABEL','CONDITIONAL-SECTION') or not f.get('fieldParent'):continue
    result.append((file,f))
 return result
def prepare(spec):
 fields=spec.get('fields') or []
 if not fields:return {'ready':False,'issues':[{'label':'Documento','reason':'Adicione campos antes de exportar.'}],'matched':0,'total':0},None
 candidates=corpus();matched=[];issues=[];source_files=set()
 for f in fields:
  label=f.get('label','');typ=f.get('type','')
  if f.get('role')=='calculated':
   issues.append({'label':label,'reason':'Campo calculado: regra clínica ainda não implementada.'});continue
  if f.get('options'):
   issues.append({'label':label,'reason':'Opções de resposta exigem validação no catálogo MV; não serão sobrescritas.'});continue
  # Prefer an explicitly linked, type-matching identifier, then exact label match.
  explicit=f.get('reuseIdentifier')
  hits=[(file,ref) for file,ref in candidates if (ref.get('visualizationType') or {}).get('identifier')==typ and ((ref.get('identifier')==explicit) if explicit else normalized(ref.get('name'))==normalized(label))]
  unique={ref['fieldParentIdentifier']:(file,ref) for file,ref in hits if ref.get('fieldParentIdentifier')}
  if len(unique)!=1:
   reason='Nenhum metadado compatível encontrado nos exemplos disponíveis.' if not unique else 'Mais de um metadado possível; seleção manual necessária.'
   issues.append({'label':label,'reason':reason});continue
  file,ref=next(iter(unique.values()));source_files.add(file)
  ff=copy.deepcopy(f);ff['reuseIdentifier']=ref['identifier'];matched.append(ff)
 # Current builder accepts one reference document. Do not silently mix parents from distinct exports.
 if len(source_files)>1:issues.append({'label':'Catálogo','reason':'Metadados identificados em documentos de referência diferentes. O motor ainda não consolida as origens.'})
 report={'ready':not issues,'matched':len(matched),'total':len(fields),'issues':issues,'catalogDocuments':len(FILES),'message':'Catálogo interno carregado automaticamente; nenhum arquivo precisa ser selecionado.'}
 if issues:return report,None
 file=next(iter(source_files));base=json.loads((ASSETS/file).read_text(encoding='utf-8-sig'))
 try:doc,details=build({'document':spec['document'],'fields':matched},base)
 except (BuildError,KeyError) as e:
  report['ready']=False;report['issues'].append({'label':'Construtor','reason':str(e)});return report,None
 stream=io.BytesIO()
 with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as z:
  for name in ['1.editor.version.edt','3.headers_CAD_ACSC_V.1461.edt','4.footers_RDP_REDE_SC1.edt']:
   z.write(ASSETS/name,name)
  z.writestr('5.documents_'+doc['identifier']+'.edt',json.dumps(doc,ensure_ascii=False,indent=2))
 report['warning']='ZIP experimental: importação MV não homologada; sem regras clínicas e prescrições.'
 return report,stream.getvalue()
