"""Offline administrative mapping; ambiguous districts never guessed."""
import json,re
from pathlib import Path
from functools import lru_cache
DATA=Path(__file__).with_name('data')
CONFIG=Path(__file__).resolve().parents[2]/'config/internship-regions.json'

def short(name):
 return name[:-1] if name.endswith('市') else name

@lru_cache(maxsize=1)
def catalog():
 cities=json.loads((DATA/'cities.json').read_text(encoding='utf-8'))
 provinces={x['code']:x['name'] for x in json.loads((DATA/'provinces.json').read_text(encoding='utf-8'))}
 names={x['code']:short(provinces[x['provinceCode']] if x['name'] in ['市辖区','县'] else x['name']) for x in cities}
 mapping={}
 def add(alias,city): mapping.setdefault(alias.casefold(),set()).add(city)
 for x in cities:
  n=names[x['code']]
  for alias in [n,n+'市' if not n.endswith(('州','盟')) else n]:add(alias,n)
 for x in json.loads((DATA/'areas.json').read_text(encoding='utf-8')):
  city=names.get(x['cityCode'])
  if city and city not in ['省直辖县级行政区划','自治区直辖县级行政区划']:add(x['name'],city)
  elif city:
   city=short(x['name']); names[x['code']]=city;add(city,city);add(x['name'],city)
 policy=json.loads(CONFIG.read_text(encoding='utf-8-sig'))
 for n,aliases in policy.get('aliases',{}).items():
  for alias in aliases:add(alias,n)
 return sorted(set(names.values())-{'省直辖县级行政区划','自治区直辖县级行政区划'}),mapping,policy

def resolve(value):
 _,mapping,_=catalog();out=set()
 for part in re.split(r'[/、,，;；\s]+',value or ''):
  candidates=mapping.get(part.casefold(),set())
  if len(candidates)==1:out.update(candidates)
  elif not candidates:
   # Qualified city+district address: city prefix is sufficient.
   for alias,cs in mapping.items():
    if len(cs)==1 and part.casefold().startswith(alias) and alias in {c.casefold() for c in cs}|{(c+'市').casefold() for c in cs}:out.update(cs)
 return out

def region_result(location, selected, nearby, grade, policy=None):
 selected=set(selected)
 if not selected:return dict(visible=True,region_status='unrestricted',grade=grade)
 places=resolve(location)
 if places & selected:return dict(visible=True,region_status='selected',grade=grade)
 if not places and (location or '').strip() not in {'','未知','地点未知','待定','待确认'}:
  return dict(visible=False,region_status='unresolved_location',grade='C')
 if not places:
  return dict(visible=True,region_status='unknown',grade='A' if nearby and grade=='A' else 'C')
 neighbors=set()
 for city in selected:neighbors.update(nearby_cities(city))
 if nearby and places & neighbors:
  # Unknown classification is not a negative relevance decision.
  return dict(visible=grade in ('A', None),region_status='nearby',grade=grade)
 return dict(visible=False,region_status='outside',grade=grade)

@lru_cache(maxsize=1)
def centers():
 return json.loads((DATA/'city-centers.json').read_text(encoding='utf-8'))


def distance_km(a,b):
 from math import radians,sin,cos,asin,sqrt
 x,y,u,v=map(radians,(*a,*b))
 return 6371.0088*2*asin(sqrt(min(1,sin((u-x)/2)**2+cos(x)*cos(u)*sin((v-y)/2)**2)))


@lru_cache(maxsize=512)
def nearby_cities(city):
 points=centers()
 if city not in points:return frozenset()
 return frozenset(n for n in catalog()[0] if n in points and distance_km(points[city],points[n])<=500)


def location_mentions(text):
 return {n for n in catalog()[0] if n in text and len(n)>=2 and (n != '吉林' or '吉林市' in text)}


def extract_location(evidence,title='',jd='',current=''):
 import html
 if current:return current
 values=[]
 for key in ('cities','city','location','work_location','workplace','job_location'):
  value=evidence.get(key)
  if isinstance(value,str):
   try:value=json.loads(value)
   except (ValueError,TypeError):pass
  if isinstance(value,list):values.extend(v for v in value if isinstance(v,str))
  elif isinstance(value,str) and value:values.append(value)
 if current:values.append(current)
 places=set()
 for value in values:places.update(resolve(value) or location_mentions(value) or {value})
 if places:return ' / '.join(sorted(places))
 text=html.unescape(re.sub(r'<[^>]+>', '\n', jd or ''))
 clauses=re.findall(r'(?:工作地点|工作城市|办公地点|办公地址|工作地址|实习地点|地点|Location)\s*[:：]\s*([^\n。；;]+)',text,re.I)
 for clause in clauses:places.update(resolve(clause) or location_mentions(clause))
 if places:return ' / '.join(sorted(places))
 for clause in re.split(r'[()（）【】\[\]/、,，—–\-]',title or ''):
  if not re.search(r'大学|学院|公司|集团|航空|银行',clause):places.update(location_mentions(clause))
 if places:return ' / '.join(sorted(places))
 provinces=json.loads((DATA/'provinces.json').read_text(encoding='utf-8'))
 for province in provinces:
  name=province['name']
  if name in (title or '') or (name.endswith('省') and name[:-1] in (title or '')):return name
 for clause in [*values,*clauses]:
  if clause.strip() and clause.strip() not in ('未知','待定','待确认','地点未知'):return clause.strip()
 return ''
