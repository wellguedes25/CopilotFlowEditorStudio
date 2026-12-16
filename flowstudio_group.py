"""Destino de novos metadados extraido do documento real MV."""
import copy
import json
from pathlib import Path
from construtor_floweditor import BuildError
REF = Path(__file__).resolve().parent / 'assets' / '5.documents_FLOWSTUDIO_GROUP_REFERENCE.edt'

def load_destination():
    data = json.loads(REF.read_text(encoding='utf-8-sig'))
    candidate = next((f for lay in data['version']['layouts'] for f in lay['ioFieldDTOS'] if (f.get('visualizationType') or {}).get('identifier') == 'TEXT' and f.get('groupDTO')), None)
    if candidate is None:
        raise BuildError('Grupo FlowStudio nao encontrado no arquivo de referencia.')
    group = copy.deepcopy(candidate['groupDTO'])
    if group.get('id') != 863 or group.get('name') != 'FLOWSTUDIO - METADADOS IMPORTADOS' or (group.get('parentGroup') or {}).get('id') != 1:
        raise BuildError('Referencia de grupo diferente do destino configurado.')
    return group

def apply_destination(dto, group):
    if (dto.get('visualizationType') or {}).get('identifier') == 'LABEL':
        return
    parent = dto.get('fieldParent')
    if not parent or not parent.get('data'):
        raise BuildError('Metadado sem origem completa.')
    dto['groupId'] = group['id']
    dto['groupName'] = group['name']
    dto['groupDTO'] = copy.deepcopy(group)
    parent['group'] = copy.deepcopy(group)
    parent['data']['groupId'] = group['id']
