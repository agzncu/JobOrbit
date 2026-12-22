"""Local, evidence-based internship recommendations for a selected resume."""
import re
from functools import lru_cache

from packages.internships.classification import PAT, SKILLS

# Match short ASCII tool names as whole tokens, including beside Chinese text.
TOOLS = list(dict.fromkeys(SKILLS + [
    "R", "SPSS", "pandas", "NumPy", "MySQL", "Java", "JavaScript", "TypeScript",
    "Go", "C++", "Figma", "Axure", "Linux", "Git", "Docker", "PyTorch",
    "机器学习", "用户调研", "内容运营", "项目管理", "视频剪辑", "文案策划",
]))
PATTERNS = {name: re.compile(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])"
                             if name.isascii() else re.escape(name), re.I) for name in TOOLS}
PATTERNS.update({key: re.compile(pattern, re.I) for key, pattern in PAT.items() if key != "AI"})


@lru_cache(maxsize=10000)
def signals(text):
    folded = text.casefold()
    return frozenset(name for name, pattern in PATTERNS.items()
                     if (name in PAT or name.casefold() in folded) and pattern.search(text))


def score_internships(items, resume_text, search_terms=()):
    available = signals(resume_text)
    for job in items:
        body = "\n".join(filter(None, [job.get("requirements"), job.get("description")]))
        required = signals(job["title"] + "\n" + body) if body.strip() else set()
        searchable = (job["title"] + body).casefold()
        relevant = {w for w in search_terms if w.casefold() in searchable} if body.strip() else set()
        required = required | relevant
        matches = sorted((available & required) | relevant)
        score = round(100 * len(matches) / len(required)) if required else None
        grade = None if score is None else "A" if score >= 70 else "B" if score >= 35 else "C"
        job["resume_match"] = dict(grade=grade, score=score, matched=matches, missing=sorted(required - available))


def match_priority(job, search_terms):
    match = job["resume_match"]
    title = job["title"].casefold()
    role_hits = sum(term.casefold() in title for term in search_terms)
    return (match["score"] if match["score"] is not None else -1, role_hits, len(match["matched"]))



def rank_internships(items, resume_text, search_terms=()):
    score_internships(items, resume_text, search_terms)
    items.sort(key=lambda job: match_priority(job, search_terms), reverse=True)
