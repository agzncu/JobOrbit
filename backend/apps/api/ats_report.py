"""RecruitOps ATS V2.0. General attachment check, without a target JD or application form."""
import re
from difflib import SequenceMatcher

GROUPS = ("文件与文字提取", "版面与阅读顺序", "字段完整性与归属", "岗位要求与证据", "一致性与文本卫生")
WEIGHTS = dict(A1=6, A2=7, A3=12, B1=8, B2=6, B3=6, C1=7, C2=10, C3=5, C4=3,
               D1=10, D2=7, D3=3, E1=4, E2=4, E3=2)
CONTACT = re.compile(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}|(?<!\d)1[3-9]\d{9}(?!\d)|\+\d[\d ()-]{7,}\d")
DATE = re.compile(r"(?:19|20)\d{2}(?:[./年-](?:0?[1-9]|1[0-2]))?")
SCHOOL = re.compile(r"大学|学院|University|College|Institute", re.I)
DEGREE = re.compile(r"本科|学士|硕士|博士|专科|Bachelor|Master|Ph\.?D", re.I)


def aggregate(rows, *, blocked=False, severe=False):
    applicable = sum(WEIGHTS[r["id"]] for r in rows if r["state"] != "NA")
    verified = sum(WEIGHTS[r["id"]] for r in rows if isinstance(r["state"], (int, float)))
    losses = {}
    for r in sorted(rows, key=lambda r: r["id"]):
        r["netLoss"] = 0
        if isinstance(r["state"], (int, float)) and r["state"] < 1:
            roots = r.get("roots") or [r["id"]]
            loss = WEIGHTS[r["id"]] * (1 - r["state"]) / len(roots)
            for root in roots:
                if root not in losses or losses[root][0] < loss:
                    losses[root] = (loss, r)
    for loss, r in losses.values():
        r["netLoss"] += loss
    coverage = 100 * verified / applicable if applicable else 0
    raw = 100 * (verified - sum(v[0] for v in losses.values())) / verified if verified else None
    score = min(raw, 59) if severe and raw is not None else raw
    official = coverage >= 80 and not blocked
    return {"coverage": round(coverage, 1), "score": round(score, 1) if coverage >= 60 and not blocked else None,
            "official": official, "status": "阻断" if blocked else "待核实" if not official else "通过" if score >= 85 else "待改善",
            "severity": "阻断" if blocked else "严重可修复" if severe else "未检出严重异常"}


def inspect(record):
    text = record.extracted_text or ""
    layout = record.layout or {}
    sections = record.sections or []
    compact = lambda v: re.sub(r"\s+", "", v).casefold()
    body = compact(text)
    plain = record.filename.lower().endswith((".txt", ".md"))
    pages = layout.get("first_pages", [])
    rows = []

    def check(key, state, result, impact, suggestion, location):
        rows.append(dict(id=key, state=state, result=result, impact=impact, suggestion=suggestion, location=location))

    check("A1", "U", "未指定企业投递渠道。", "各网站的附件限制不同。", "投递前核对文件类型和大小。", "投递渠道")
    check("A2", 1, "工作台已成功读取这份附件。", "附件可以进入解析流程。", "保留可打开的原文件。", "文件")
    visible = compact("".join(p.get("layout_text", "") for p in pages))
    anchors = [compact(s["content"])[:12] for s in sections if len(compact(s["content"])) >= 12]
    matched = [a for a in anchors if a in body]
    check("A3", 1 if matched and len(matched)==len(anchors) and (plain or any(a in visible for a in matched)) else "U",
          f"抽查 {len(anchors)} 个模块开头，{len(matched)} 个可回到提取文字。", "可定位的文字方便系统回填。",
          "对照附件检查姓名、近期经历和教育信息。", "各模块首行")
    order = [a for a in matched if a in visible]
    ordered = len(order)>=2 and sorted(order,key=visible.find)==sorted(order,key=body.find)
    check("B1", 1 if plain or (ordered and layout.get("page_count")==len(pages) and len(order)==len(anchors)) else "U",
          "纯文本按原序读取。" if plain else f"有 {len(order)} 个模块可对照排版抽取顺序。", "跨栏串读会混淆经历。",
          "核对抽取顺序，必要时改为单栏。","版面抽样")
    titles = [s["name"] for s in sections if compact(s["name"]) in body]
    check("B2", 1 if titles and len(titles)==len(sections) else .5 if titles else "U",
          f"解析出 {len(sections)} 个模块，{len(titles)} 个标题可直接定位。","清楚的标题有助于区分教育和项目。",
          "为每段经历添加明确的栏目标题。","章节标题")
    # Only score layout carriers when a complete second extraction corroborates the text.
    full_layout = (not plain and layout.get("page_count") == len(pages) and visible
                   and all(len(p.get("layout_text", "")) < 2400 for p in pages))
    corroborated = plain or (full_layout and visible == body)
    check("B3", 1 if corroborated else "U",
          "纯文本没有浮动文本框。" if plain else "两次全文抽取一致。" if corroborated else "未逐项核对图形和文本框中的字段。",
          "图形中的字段可能漏读。","把关键联系方式和日期放在正文中。","正文载体")
    contact=bool(CONTACT.search(text))
    named=bool(re.search(r"(?:姓名|Name)\s*[:：]?\s*[\u4e00-\u9fffA-Za-z]{2,}",text,re.I))
    check("C1",1 if contact and named else "U" if contact else 0,
          ("找到联系方式和姓名标签。" if named else "找到联系方式，姓名需核实。") if contact else "正文未识别出常见格式的邮箱或电话。",
          "联系方式影响招聘方后续联系。","在正文写明姓名及有效邮箱或电话。","个人信息")
    exp=[s for s in sections if re.search(r"经历|经验|项目|科研|实习|experience|project|research",s["name"],re.I)]
    complete=[s for s in exp if DATE.search(s["content"]) and re.search(r"负责|担任|开发|设计|分析|研究|工程师|intern|engineer|develop|led",s["content"],re.I)]
    bound = [s for s in complete if compact(s["content"]) in body and re.search(
        r"公司|实验室|研究院|项目名称|团队|company|laboratory|organization", s["content"], re.I)]
    check("C2", 1 if exp and len(bound)==len(exp) else .5 if exp and len(complete)<len(exp) else "U" if exp else 0,
          f"找到 {len(exp)} 个经历模块，其中 {len(complete)} 个同时包含日期和职责线索。","单位、角色和时间需要对应到同一段经历。",
          "在每段项目、实习或科研经历开头列出单位、角色及起止年月。","、".join(s["name"] for s in exp) or "全部模块")
    edu=next((s for s in sections if re.search("教育|学历|education",s["name"],re.I)),None)
    education=edu["content"] if edu else text
    flags=[bool(p.search(education)) for p in (SCHOOL,DEGREE,DATE)]
    check("C3",1 if all(flags) and edu else .5 if any(flags[:2]) else "U",
          "教育信息中可定位："+("、".join(n for n,v in zip(["院校","学历","时间"],flags) if v) or "需核实"),
          "教育字段决定系统能否正确填写学历记录。","将院校、学历及毕业年月写在同一段。","教育信息")
    check("C4","NA","本次仅检查附件。","未比较招聘网站表单。","投递前核对表单和附件。","通用检测")
    for k in ("D1","D2","D3"):
        check(k,"NA","本次通用检测未绑定岗位描述。","岗位匹配需有具体要求。","投递时逐条核对岗位要求与经历。","通用检测")
    reversed_dates=re.search(r"((?:19|20)\d{2})[年./-]\d{1,2}\s*(?:至|到|~|—|–)\s*((?:19|20)\d{2})[年./-]\d{1,2}",text)
    bad=bool(reversed_dates and reversed_dates[1]>reversed_dates[2])
    check("E1",0 if bad else 1 if DATE.search(text) else "U","发现结束年份早于开始年份。" if bad else "检查正文中可识别的年份与日期区间。",
          "矛盾日期可能导致履历顺序错误。","核对起止年月，统一日期格式。",reversed_dates[0] if bad else "正文日期")
    residue=re.search(r"请在此填写[^\n]{0,12}|\[Your Name\]|\ufffd+",text,re.I)
    check("E2",.5 if residue else 1,"找到疑似模板残留或乱码。" if residue else "未发现已知模板占位符或替换乱码。",
          "残留文字会混入解析结果。","替换占位符并重新导出。" if residue else "继续使用干净的文本导出。",residue[0] if residue else "全文")
    link=bool(re.search(r"https?://|作品集|portfolio",text,re.I))
    check("E3","U" if link else "NA","链接可访问性待核实。" if link else "通用检测未要求作品链接。","失效链接会阻碍作品查看。","如需作品集，请自行打开确认。","附加链接")
    severe = text.count("\ufffd") > 20 and text.count("\ufffd") > len(text.strip()) * .25
    if severe:
        next(r for r in rows if r["id"]=="A3").update(state=0, result="正文中超过四分之一是无法还原的替换字符。", roots=["正文乱码"])
        next(r for r in rows if r["id"]=="E2").update(state=0, roots=["正文乱码"])
    summary=aggregate(rows, severe=severe)
    groups=[]
    for code,name in zip("ABCDE",GROUPS):
        rules=[r for r in rows if r["id"][0]==code]
        v=sum(WEIGHTS[r["id"]] for r in rules if isinstance(r["state"],(int,float)))
        groups.append(dict(id=code,name=name,score=round(100*(v-sum(r["netLoss"] for r in rules))/v,1) if v else None,
                           status="不适用" if all(r["state"]=="NA" for r in rules) else "待核实" if not v else "已检测",
                           rules=sorted(rules,key=lambda r:-r["netLoss"])))
    return dict(**summary, groups=groups, filename=record.filename, version="V2.0")
