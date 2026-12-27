import runpy
from pathlib import Path

import pytest

# The scripts directory is outside the installed application package.
benchmark = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "scripts/wiki_m7/benchmark.py")
)
cases = benchmark["cases"]
fusion = benchmark["fusion"]
grade = benchmark["grade"]
local = benchmark["local"]
stats = benchmark["stats"]


def hit(name, quote):
    return {"title": name, "excerpt": quote}


def test_evidence_requires_the_correct_document_and_all_phrases():
    case = {"titles": ["A", "B"], "phrases": ["one", "two"]}
    wrong = grade(case, [hit("A", "two"), hit("B", "one")])
    assert wrong["source"] and not wrong["evidence"] and not wrong["first"]
    correct = grade(case, [hit("A", "one"), hit("B", "two")])
    assert correct["first"] and correct["evidence"] and correct["relevant"] == 2
    assert grade({"titles": []}, []) == {"empty": True}
    assert grade({"titles": []}, [hit("C", "")]) == {"empty": False}


def test_fusion_counts_each_channel_once_and_caps_results():
    a = hit("A", "first")
    b = hit("B", "second")
    hits = fusion(
        [a, a, a, b], [hit("B", "top"), hit("C", ""), hit("D", ""), hit("E", ""), hit("F", "")]
    )
    assert hits[0] == hit("B", "top")
    assert len(hits) == len({h["title"] for h in hits}) == 5
    assert hits.count(a) == 1


def test_blind_labels_and_single_negative(tmp_path):
    f = tmp_path / "questions.csv"
    f.write_text("问题,期望答案,期望来源,证据短语\n问,答,A,不存在\n", encoding="utf8")
    with pytest.raises(ValueError):
        cases(f, [{"title": "A", "content": "正文"}])
    f.write_text("问题,期望答案,期望来源,证据短语\n问,无依据,,\n", encoding="utf8")
    row = cases(f, [])[0]
    row["rag"] = {"grade": grade(row, []), "hits": [], "ms": 1}
    assert stats([row], "rag")["empty"] == 1
    assert stats([row], "rag")["n"] == 0


def test_refuse_wrong_target(monkeypatch):
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql+asyncpg://localhost/agent_platform")
    with pytest.raises(ValueError):
        local("TEST_DATABASE_URL", "nexusdesk_wiki_m1")
