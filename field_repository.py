"""Separate field repository package, experimental naming; not verified by MV importer."""
import copy,io,json,zipfile
from pathlib import Path

def export_fields(document, new_identifiers=None):
    new_identifiers=set(new_identifiers or [])
    fields={}
    for layout in document['version']['layouts']:
        for instance in layout.get('ioFieldDTOS',[]):
            if (instance.get('visualizationType') or {}).get('identifier')=='LABEL':continue
            origin=instance.get('fieldParent')
            if not origin or not origin.get('identifier'):continue
            if origin['identifier'] in new_identifiers:fields[origin['identifier']]=copy.deepcopy(origin)
    package=io.BytesIO()
    with zipfile.ZipFile(package,'w',zipfile.ZIP_DEFLATED) as z:
        for key,field in sorted(fields.items()):
            if field.get('group',{}).get('id')!=863:raise ValueError('Metadado sem grupo FlowStudio 863: '+key)
            # The independent CAM object is based on the actual exported CAMTEXT3016 sample.
            # The file prefix 2.fields_ is a hypothesis and NOT validated with an importer export.
            name='2.fields_'+key+'.edt'
            z.writestr(name,json.dumps(field,ensure_ascii=False,indent=2))
        z.writestr('LEIA-ME.txt','PACOTE DE CAMPOS EXPERIMENTAL. O nome 2.fields_*.edt NAO FOI VALIDADO COM A MV. NAO IMPORTAR EM PRODUCAO.\n')
    return package.getvalue(),len(fields)
