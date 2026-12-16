#!/usr/bin/env python3
"""Construtor FlowEditor experimental, sem dependencias externas (Python 3.9+).
Gera novo documento com instancias de metadados de referencia por reutilizacao explicita.
Nao gera novos metadados nem regras clinicas. Testar apenas em homologacao.
"""
import argparse, copy, hashlib, json, re, sys, zipfile
from pathlib import Path

class BuildError(Exception): pass

def read(path):
    try: return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except Exception as e: raise BuildError(f'Falha ao ler JSON {path}: {e}') from e

def slug(s):
    t=re.sub(r'[^A-Z0-9_]', '_',str(s).upper())
    return re.sub('_+', '_',t).strip('_')[:75]

def build(spec,base):
    if not isinstance(spec.get('fields'),list) or not spec['fields']:
        raise BuildError('Especificacao sem campos.')
    doc=spec.get('document') or {}
    name=str(doc.get('name') or '').strip()
    ident=slug(doc.get('identifier') or '')
    if not name or not ident:raise BuildError('Nome e identificador obrigatorios.')
    if ident==base.get('identifier'):raise BuildError('Identificador igual ao documento de referencia.')
    if len(spec['fields'])>300:raise BuildError('Limite experimental: 300 campos.')
    base_layouts=base.get('version',{}).get('layouts',[])
    if not base_layouts:raise BuildError('Referencia sem layouts.')
    by_type={}
    for lay in base_layouts:
        by_type[lay['layoutType']['identifier']]=lay
    if not {'TELA','RELATORIO'}.issubset(by_type):raise BuildError('Referencia precisa de TELA e RELATORIO.')
    catalog={}
    for lay in base_layouts:
        for f in lay.get('ioFieldDTOS',[]):
            if f.get('identifier'):catalog.setdefault(f['identifier'],f)
    labels=[f for f in catalog.values() if (f.get('visualizationType') or {}).get('identifier')=='LABEL']
    if not labels:raise BuildError('Referencia nao contem LABEL para clonar.')
    label_template=labels[0]
    validated=[];issues=[]
    for i,item in enumerate(spec['fields'],1):
        target=item.get('reuseIdentifier')
        label=str(item.get('label') or '').strip()
        typ=item.get('type')
        if not label:issues.append(f'{i}: descricao vazia');continue
        if not target:issues.append(f'{i} {label}: sem metadado reutilizado');continue
        f=catalog.get(target)
        if f is None:issues.append(f'{i} {label}: {target} ausente na referencia');continue
        if (f.get('visualizationType') or {}).get('identifier')!=typ:
            issues.append(f'{i} {label}: tipo diferente do metadado {target}');continue
        if not f.get('fieldParent') or f.get('fieldParentId') is None:
            issues.append(f'{i} {label}: origem do metadado incompleta');continue
        if item.get('options'):
            issues.append(f'{i} {label}: opcoes propostas exigem conferencia; nao sobrescrever campo existente');continue
        validated.append((item,f))
    if issues:raise BuildError('Geracao bloqueada:\n - '+'\n - '.join(issues))
    result=copy.deepcopy(base)
    result['name']=name;result['identifier']=ident;result['code']=None;result['active']=True
    data=result['data'];data['id']=None;data['identifier']=ident;data['name']=name
    version=result['version'];version['id']=None;version['documentId']=None;version['documentIdentifier']=ident;version['documentName']=name;version['vlVersion']=1
    version['published']=False;version['active']=True
    # Unknown importer behavior: no claim of guaranteed compatibility.
    for layout in version['layouts']:
        is_report=layout['layoutType']['identifier']=='RELATORIO'
        layout['versionId']=None;layout['rules']=[]
        fields=[];children={};y=28;current=None
        for i,(item,source) in enumerate(validated,1):
            section=str(item.get('section') or 'Geral').strip()[:120]
            if section!=current:
                current=section
                lid=f'LBL_{ident}_S_{i:03}'
                label=copy.deepcopy(label_template)
                label['identifier']=lid;label['name']=section;label['id']=None;label['oldId']=None;label['hash']=hashlib.md5(lid.encode()).hexdigest()
                fields.append(label)
                children[lid]={'identifier':lid,'id':lid,'name':section,'hint':section,'type':'label','x':40,'y':y,'width':700,'height':28,'style':{'fontFamily':'Arial','fontSize':'15px','fontWeight':'bold','zIndex':1}}
                y+=44
            fid=f'{ident}_F_{i:03}'
            f=copy.deepcopy(source)
            f['identifier']=fid;f['name']=item['label'];f['id']=None;f['oldId']=None;f['hash']=hashlib.md5(fid.encode()).hexdigest()
            # Preserve parent identifier, parent definition, and field values exactly.
            fields.append(f)
            typ=item['type']
            lid=f'LBL_{ident}_F_{i:03}'
            lf=copy.deepcopy(label_template)
            lf['identifier']=lid;lf['name']=item['label'];lf['id']=None;lf['oldId']=None;lf['hash']=hashlib.md5(lid.encode()).hexdigest()
            fields.append(lf)
            label_y=y
            children[lid]={'identifier':lid,'id':lid,'name':item['label'],'hint':item['label'],'type':'label','x':52,'y':label_y,'width':675,'height':23,'style':{'fontFamily':'Arial','fontSize':'12px','zIndex':1}}
            y+=25
            height=64 if typ=='TEXTAREA' else 40 if typ in ('RADIOBUTTON','CHECKBOX') else 30
            visual={'TEXT':'text','TEXTAREA':'textarea','DATE':'date','RADIOBUTTON':'radiobutton','CHECKBOX':'checkbox','COMBOBOX':'combobox','LABEL':'label'}.get(typ,typ.lower())
            children[fid]={'identifier':fid,'id':fid,'name':item['label'],'hint':item['label'],'type':visual,'x':52,'y':y,'width':675,'height':height,'style':{'fontFamily':'Arial','fontSize':'12px','zIndex':1}}
            y+=height+15
        layout['ioFieldDTOS']=fields;layout['height']=y+50;layout['width']=794
        layout['content']=json.dumps({'pageBody':{'children':children,'style':{}},'type':'page'},ensure_ascii=False,separators=(',',':'))
        if len(children)!=len(fields):raise BuildError('Divergencia entre componentes visuais e metadados.')
        if len(set(f['identifier'] for f in fields))!=len(fields):raise BuildError('Identificadores duplicados.')
    return result,{'documento':ident,'campos_reutilizados':len(validated),'regras_executaveis':0,'prescricoes_automaticas':False,'compatibilidade_importacao':'NAO VALIDADA','avisos':['Nao usar em producao','Campos de selecao usam opcoes do repositorio; nunca foram sobrescritas','IDs de documento e versao nulos: comportamento do importador ainda requer teste','O layout de relatorio e simplificado e requer homologacao']}

def main():
    p=argparse.ArgumentParser(description='Construtor experimental FlowEditor')
    for n in ['spec','referencia','versao','cabecalho','rodape']:p.add_argument('--'+n,required=True)
    p.add_argument('--saida',default='MVPEP_EXPERIMENTAL.zip')
    args=p.parse_args()
    try:
        spec=read(args.spec);base=read(args.referencia);doc,report=build(spec,base)
        dest=Path(args.saida);dest.parent.mkdir(parents=True,exist_ok=True)
        with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
            for name,path in [('1.editor.version.edt',args.versao),('3.headers_REFERENCIA.edt',args.cabecalho),('4.footers_REFERENCIA.edt',args.rodape)]:
                # Preserve real original filenames, including header/footer identifiers.
                real=Path(path).name
                if real.endswith('.txt'):real=real[:-4]+'.edt'
                if not real.endswith('.edt'):raise BuildError('Arquivo auxiliar deve ser .txt ou .edt')
                z.write(path,real)
            z.writestr('5.documents_'+doc['identifier']+'.edt',json.dumps(doc,ensure_ascii=False,indent=2))
        with zipfile.ZipFile(dest) as z:
            if z.testzip():raise BuildError('ZIP corrompido')
        print(json.dumps(report,ensure_ascii=False,indent=2));print('Arquivo:',dest)
    except (BuildError,OSError) as e:
        print('ERRO:',e,file=sys.stderr);return 2
    return 0
if __name__=='__main__':sys.exit(main())
