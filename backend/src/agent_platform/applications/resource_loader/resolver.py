from .catalog import load

MANUAL_RESOURCES = [
    {"resource": "skills", "path": "official/skills", "status": "prepared_not_importable",
     "note": "19 upstream Agent Skills; importing.py has no directory-to-zip pipeline yet"},
    {"resource": "knowledge", "path": "official/knowledge", "status": "prepared_not_importable",
     "note": "6 libraries, 60 documents, 300 structured evaluations; loader needs DB wiring"},
    {"resource": "examples", "path": "examples", "status": "prepared_not_importable",
     "note": "5 cases, 15 knowledge documents, 30 evaluations; connectors are templates"},
    {"resource": "assets", "path": "official/assets", "status": "manual"},
    {"resource": "system", "path": "system", "status": "reuse_existing_bootstrap"},
]


def plan(mode):
    people, teams = load()
    engine = "react" if mode == "react" else "codex"
    return {
        "engine": engine,
        "employees": [
            {"key": p["key"], "preferred": p["preferred_engine"], "selected": engine}
            for p in people
        ],
        "teams": [] if mode == "react" else [t["key"] for t in teams],
        "manual_resources": MANUAL_RESOURCES,
    }
