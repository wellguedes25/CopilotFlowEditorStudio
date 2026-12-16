"""Padrao TI Assistencial Corporativa, MV Editor 3.0, novembro/2026."""
import re,unicodedata
PREFIX={'TEXT':'TXT','TEXTAREA':'CXT','COMBOBOX':'CB','RADIOBUTTON':'RB','CHECKBOX':'CHK','IMAGE':'IM','DATE':'DT','BUTTON':'BT','IMAGEMARKER':'MAR','BARCODE':'CDB','FORMATTEDTEXT':'TXF','TABLE':'TAB','DYNAMIC-TABLE':'TAD','CHART':'GRF','HYPERLINK':'HYP','GRID':'GRD','LABEL':'LBL'}
def slug(s):
 s=unicodedata.normalize('NFKD',str(s or ''))
 s=''.join(c for c in s if not unicodedata.combining(c)).upper()
 return re.sub('_+','_',re.sub('[^A-Z0-9]+','_',s)).strip('_')
def identifier(kind,label,doc,idx,custom=None):
 prefix=PREFIX.get(kind)
 if not prefix:raise ValueError('Tipo nao mapeado: '+str(kind))
 if custom:
  result=slug(custom)
  if not result.startswith(prefix+'_'):raise ValueError(f'O identificador {result} deve iniciar com {prefix}_')
 else:
  base=slug(label)[:46]
  if not base:raise ValueError('Descricao vazia')
  result=prefix+'_'+base
 if len(result)>75:raise ValueError('Identificador excede 75 caracteres')
 return result
