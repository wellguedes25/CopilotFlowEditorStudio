#!/usr/bin/env python3
"""Servidor local HTTP para interface + construtor. Apenas 127.0.0.1, sem autenticacao.
NAO expor diretamente na rede corporativa.
"""
import base64,io,json,sys,zipfile
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from construtor_floweditor import build,BuildError
from importador_word import parse_word
from importador_docling import parse_docling
from importador_estrutural_docx import parse_structural_docx
from auto_export import prepare
from new_metadata import make
from field_repository import export_fields
ROOT=Path(__file__).resolve().parent
MAX=32*1024*1024
class Handler(BaseHTTPRequestHandler):
 def respond(self,status,body,content_type='application/json; charset=utf-8'):
  self.send_response(status);self.send_header('Content-Type',content_type);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
 def do_GET(self):
  if self.path not in ('/','/index.html'):
   self.respond(404,b'{"erro":"Rota nao encontrada"}');return
  self.respond(200,(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
 def do_POST(self):
  if self.path not in ('/api/gerar','/api/word','/api/preparar','/api/novos','/api/documento'):self.respond(404,b'{"erro":"Rota nao encontrada"}');return
  try:
   n=int(self.headers.get('Content-Length','0'))
   if n<1 or n>MAX:raise BuildError('Requisicao vazia ou maior que 32 MB.')
   data=json.loads(self.rfile.read(n))
   if self.path=='/api/novos':
    doc,report=make(data.get('spec') or {})
    import io,zipfile
    from pathlib import Path
    output=io.BytesIO()
    assets=Path(__file__).resolve().parent/'assets'
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
     for name in ['1.editor.version.edt','3.headers_CAD_ACSC_V.1461.edt','4.footers_RDP_REDE_SC1.edt']:
      z.write(assets/name,name)
     z.writestr('5.documents_'+doc['identifier']+'.edt',json.dumps(doc,ensure_ascii=False,indent=2))
    repo_package,repo_count=export_fields(doc,report['newIdentifiers'])
    report['repositoryFieldsPrepared']=repo_count
    report['repositoryPackageCompatibility']='NAO VALIDADA'
    self.respond(200,json.dumps({'filename':'EXPERIMENTAL_'+doc['identifier']+'.zip','data':base64.b64encode(output.getvalue()).decode(),
     'repositoryFilename':'CAMPOS_FLOWSTUDIO_'+doc['identifier']+'.zip','repositoryData':base64.b64encode(repo_package).decode(),
     'report':report},ensure_ascii=False).encode());return
   if self.path=='/api/preparar':
    report,package=prepare(data.get('spec') or {})
    payload={'report':report}
    if package is not None:payload['filename']='POC_'+str(data['spec']['document']['identifier'])+'.zip';payload['data']=base64.b64encode(package).decode()
    self.respond(200,json.dumps(payload,ensure_ascii=False).encode('utf-8'));return
   if self.path=='/api/documento':
    raw=base64.b64decode(data['data'],validate=True)
    if len(raw)>10*1024*1024:raise BuildError('Documento excede 10 MB.')
    filename=str(data.get('filename') or 'entrada.docx')
    mode=data.get('mode','auto')
    if mode not in ('auto','docling','legacy'):raise BuildError('Modo de leitura inválido.')
    if not filename.lower().endswith(('.docx','.pdf')):raise BuildError('Formato permitido: DOCX ou PDF.')
    if filename.lower().endswith('.pdf') and not raw.startswith(b'%PDF'):raise BuildError('PDF inválido.')
    if filename.lower().endswith('.docx') and not raw.startswith(b'PK'):raise BuildError('DOCX inválido.')
    if mode=='legacy':
     if filename.lower().endswith('.pdf'):raise BuildError('Leitor legado suporta apenas Word.')
     result=parse_word(raw);result['engine']='legacy'
    else:
     try:result=parse_docling(raw,filename)
     except (RuntimeError,ImportError) as error:
      if mode=='docling' or filename.lower().endswith('.pdf'):raise BuildError(str(error))
      result=parse_structural_docx(raw)
      if len(result['fields'])<8:
       result=parse_word(raw);result['engine']='legacy-fallback'
      result['warning']='Docling indisponível. Leitura alternativa utilizada. '+result.get('warning','')
    self.respond(200,json.dumps(result,ensure_ascii=False).encode('utf-8'));return
   if self.path=='/api/word':
    raw=base64.b64decode(data['data'],validate=True)
    if len(raw)>10*1024*1024:raise BuildError('Word excede 10 MB.')
    if not raw.startswith(b'PK'):raise BuildError('Selecione um arquivo Word .docx valido.')
    self.respond(200,json.dumps(parse_word(raw),ensure_ascii=False).encode('utf-8'));return
   def unpack(key,parse=True):
    raw=base64.b64decode(data['files'][key]['data'],validate=True)
    if len(raw)>12*1024*1024:raise BuildError('Arquivo excede 12 MB: '+key)
    return json.loads(raw.decode('utf-8-sig')) if parse else raw
   doc,report=build(data['spec'],unpack('referencia'))
   entries=[('1.editor.version.edt','versao'),('3.headers_REFERENCIA.edt','cabecalho'),('4.footers_REFERENCIA.edt','rodape')]
   out=io.BytesIO()
   with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    for fallback,key in entries:
     original=data['files'][key]['name'].split('/')[-1].split('\\')[-1]
     if original.endswith('.txt'):original=original[:-4]+'.edt'
     if not original.endswith('.edt'):raise BuildError('Extensao auxiliar invalida: '+key)
     z.writestr(original,unpack(key,False))
    z.writestr('5.documents_'+doc['identifier']+'.edt',json.dumps(doc,ensure_ascii=False,indent=2))
   self.respond(200,json.dumps({'filename':'POC_'+doc['identifier']+'.zip','data':base64.b64encode(out.getvalue()).decode(),'report':report}).encode())
  except (BuildError,ValueError,KeyError,TypeError,UnicodeError,Exception) as e:
   self.respond(422,json.dumps({'erro':str(e)[:250]},ensure_ascii=False).encode())
  except Exception:
   self.respond(500,b'{"erro":"Falha interna no construtor. Consulte o console do servidor."}')
 def log_message(self,fmt,*args):pass
if __name__=='__main__':
 port=int(sys.argv[1]) if len(sys.argv)>1 else 8765
 print(f'Copilot MVPEP Studio: http://127.0.0.1:{port}',flush=True)
 ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()
