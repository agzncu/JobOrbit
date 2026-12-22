from packages.internships.resume_match import rank_internships


def test_version_changes_order_and_missing_evidence_stays_unscored():
    jobs = [
        dict(title="分析实习", description="使用 SQL、Excel 和 Tableau", requirements=""),
        dict(title="开发实习", description="使用 Java、Git 和 Docker", requirements=""),
        dict(title="Python 实习", description=None, requirements=None),
    ]
    rank_internships(jobs, "SQL、Excel")
    assert [(job["title"], job["resume_match"]["grade"]) for job in jobs] == [
        ("分析实习", "B"), ("开发实习", "C"), ("Python 实习", None)]
    assert jobs[0]["resume_match"]["missing"] == ["Tableau"]
    rank_internships(jobs, "Java、Git、Docker")
    assert jobs[0]["title"] == "开发实习"
    assert jobs[0]["resume_match"]["grade"] == "A"
