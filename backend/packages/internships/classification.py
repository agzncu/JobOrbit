"""Extracted from jobradar-validation/filter_v2.py; no IO or AI.
Changes: region handled separately; no assumed personal graduation year/season.
"""
import re, html
def hit(p,t):return bool(re.search(p,t,re.I))
def sentences(t):return [x.strip() for x in re.split(r'[\n。；;]',html.unescape(re.sub('<[^>]+>',' ',t or ''))) if len(x.strip())>6]
PAT={
 '数据分析':r'数据.{0,8}(分析|清洗|处理|挖掘|可视化|洞察)|统计分析|定量.{0,6}(分析|研究)|指标体系|指标.{0,6}(监控|分析|建设)|数据看板|报表.{0,6}(开发|分析|搭建)|A/B|AB测试|实验.{0,6}(分析|设计)|经营分析|商业分析|增长分析|用户行为分析|商业智能|business intelligence',
 'AI应用开发':r'(开发|搭建|构建|实现|集成|部署|编排).{0,40}(Agent|智能体|RAG|LLM|大模型|AI应用|AI工具|AI工作流)|(?:Agent|智能体|RAG|LLM|大模型|AI应用|AI工具|AI工作流).{0,35}(开发|搭建|构建|实现|集成|部署|编排)|Prompt.{0,15}(工程|优化)|提示词.{0,12}(设计|优化)',
 '开发迁移':r'Python.{0,30}(开发|脚本|自动化)|(?:开发|编写).{0,30}(Python|自动化脚本|API|接口|后端服务)|后端.{0,12}(开发|服务)|自动化.{0,15}(工具|开发|脚本)|API.{0,10}(开发|集成)|工具.{0,8}开发',
 '产品':r'需求.{0,10}(分析|调研|挖掘|文档)|PRD|产品.{0,12}(设计|原型|迭代|规划|评估|分析|测试)|原型.{0,8}(设计|制作)|用户研究|效果.{0,8}(评估|评测)|模型.{0,12}(评测|评估)|工作流.{0,8}(设计|编排)|Prompt.{0,8}优化',
 'AI':r'\bAI\b|AIGC|大模型|LLM|Agent|智能体|RAG|人工智能'
}
ACTION=r'负责|参与|协助|支持|完成|开展|搭建|开发|构建|设计|分析|优化|评估|制作|清洗|处理|维护|研究|测试|implement|develop|analy[sz]'
SKILLS=['Python','SQL','PostgreSQL','Excel','RAG','Agent','LLM','PRD','Tableau','Power BI','统计','A/B','自动化','数据清洗','Prompt']

def relevance(row):
 r=dict(row); title=r.get('title') or ''; d=r.get('description') or ''; req=r.get('requirements') or ''; body=d+'\n'+req; flags=[]; reason=''
 r.setdefault('degree_min',None); r.setdefault('company','未知'); r.setdefault('recruit_type','intern')
 intern=hit(r'实习|\bintern(?:ship)?\b',title) or hit(r'日常实习|寒假实习|实习生|在校|在读|实习.{0,12}(个月|每周)|ByteIntern',body)
 if not intern:
  if r['recruit_type']=='intern':flags.append('来源标实习但标题及正文无明确实习证据')
  else:reason=reason or '无实习证据且非实习来源'
 elif r['recruit_type']!='intern':flags.append('招聘类型与实习文字冲突，需核验')
 # Apply qualification rules to requirements, or responsibility text after a qualifications heading.
 qual=req+'\n'+(re.split('任职要求|任职资格|工作要求',d)[-1] if hit('任职要求|任职资格|工作要求',d) else '')
 if hit(r'[3-9三四五六七八九十]年.{0,10}(工作经验|工作经历|管理经验)|(?:工作经验|工作经历).{0,5}[3-9三四五六七八九十]年|高级工程师.{0,8}(证|资质)',qual):reason=reason or '要求多年工作或资深资质'
 if hit(r'在读(?:硕士|博士)|(?:硕士|博士)(?:研究生)?在读|(博士|硕士|研究生).{0,8}(在读|及以上|以上学历)|(?:学历|学位).{0,5}(硕士|博士)',qual) and not hit('本科|学士|bachelor',qual):reason=reason or '明确研究生学历门槛，不匹配本科在读'
 if r['degree_min'] in ['硕士','博士'] and not hit('本科|学士|bachelor',qual):reason=reason or '结构化学历要求高于本科'
 if hit('校招|秋招|提前批',title) and not hit('实习',title):flags.append('标题校招与实习资格可能冲突')
 chunks=re.split(r'(?:^|[\n。；;：:】>]|(?=【))[ \t]*[【\[]?(任职要求|任职资格|工作要求|岗位要求|任职条件|职位要求|任职需求|工作资格|岗位职责|工作职责|工作内容|职位描述|职责描述)[】\]]?[ \t]*(?=[:：\r\n]|$|[0-9]+[、.])', re.sub(r'<(?:br\b[^>]*|/p|/div|/li)>', '\n', d, flags=re.I))
 work=[];in_req=False
 for part in chunks:
  if part in ['任职要求','任职资格','工作要求','岗位要求','任职条件','职位要求','任职需求','工作资格']:in_req=True
  elif part in ['岗位职责','工作职责','工作内容','职位描述','职责描述']:in_req=False
  elif not in_req:work.append(part)
 dwork='\n'.join(work)
 ds=[x for x in sentences(dwork) if hit(ACTION,x) and not hit(r'与.{0,35}(数据分析|研发).{0,15}团队.{0,8}(配合|协作)|作为团队成员|我们|我们的愿景|团队致力',x) and not hit(r'^(?:[0-9]+[、.．]?\s*)?(熟悉|精通|具备|了解|掌握|有.{0,15}经验|一对一导师|可以通过|另一方面)|专业优先|能力：能|能力:能',x) and not x.startswith(('团队介绍','公司介绍','我们是','我们致力','我们的','团队成立'))]
 # No usable responsibility statement is missing evidence, not low relevance.
 insufficient = not ds
 evidence={};dirs=[];direct=False
 for name in ['数据分析','AI应用开发']:
  es=[x for x in ds if hit(PAT[name],x)]
  if es:dirs.append(name);evidence[name]=es[:4];direct=True
 if 'AI应用开发' not in dirs:
  es=[x for x in ds if hit(PAT['开发迁移'],x)]
  if es:dirs.append('AI应用开发');evidence['可迁移开发']=es[:4]
 prod=[x for x in ds if hit(PAT['产品'],x)]
 if hit('产品',title) and 'AI应用开发' in evidence:prod+=evidence['AI应用开发'][:1]
 if prod and (any(hit(PAT['AI'],x) for x in prod) or hit(PAT['AI'],title)):
  dirs.append('AI产品');evidence['AI产品']=prod[:4];direct=True
 elif prod and (hit('产品',title) or any(hit('数据|原型|PRD',x) for x in prod)):
  dirs.append('AI产品');evidence['可迁移产品']=prod[:4]
 if not dirs:
  possible=any(hit(p,title+'\n'+req) for p in PAT.values()) or hit('商业分析|经营分析|业务分析|用户研究|增长策略|商业智能|软件|自动化|产品',title)
  if possible and (len(d)<100 or hit('数据|开发|产品|用户研究|策略|分析|商业智能|AI|Agent|LLM|大模型|软件|自动化|工程师',title)):
   flags.append('职责证据不足，仅标题或要求相关');dirs=[k for k in ['数据分析','AI应用开发'] if hit(PAT[k],title+'\n'+req)] or ['方向待核验'];evidence['待审核']=[x for x in sentences(req) if any(hit(p,x) for p in PAT.values())][:3]
  else:reason=reason or '职责未发现目标方向或可迁移工作证据'
 if direct and len([x for xs in evidence.values() for x in xs])==1 and not hit(r'SQL|Python|统计|指标|实验|Agent|RAG|LLM|大模型|自动化|PRD',str(evidence)):
  direct=False
 if hit(r'211|985|双一流',qual) and not hit(r'(211|985|双一流).{0,12}(优先|加分)',qual):
  flags.append('院校要求涉及211/985/双一流，与个人学校可能冲突')
 if r['company'] in ['公司官网投递','未知']:flags.append('招聘公司名称需核实')
 if len(re.findall(r'(?m)^.{0,45}Intern\s*$',d))>=3:flags.append('一条记录包含多个职位，非单一岗位')
 if len(body)<100:flags.append('JD缺失或过短')
 if hit(r'算法|预训练|芯片|CUDA|量化交易|多模态|世界模型|Infra|推理系统|前沿研究',title) and dirs:flags.append('偏算法/底层或专门领域，适配性待审核')
 flags.extend(f for f in r.get('flags',[]) if f.startswith('抽样人工复核') or '标题地点' in f)
 # Explicit qualification/type exclusions still take precedence over missing JD.
 pending = insufficient and (not reason or reason == '职责未发现目标方向或可迁移工作证据')
 return dict(status='pending' if pending else 'ready', pending_reason='缺少可判断的岗位职责依据' if pending else None, relevance='A' if direct else ('B' if dirs and '方向待核验' not in dirs else 'C'), grade='排除' if reason else ('C' if flags else ('A' if direct else 'B')), flags=flags, reason=reason, directions=sorted(set(dirs)), evidence=evidence)
