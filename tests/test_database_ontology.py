import json, sqlite3
from pathlib import Path
def test_database_ontology_schema():
    sql = Path("docs/schemas/ontology_schema.sql").read_text()
    sql_sq = sql.replace("JSONB DEFAULT '{}'::jsonb", "TEXT").replace("TIMESTAMPTZ", "TEXT").replace("UUID", "TEXT")
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(sql_sq)
    core = json.loads(Path("engine/nist_mapping/nist_csf2_core.json").read_text())
    for fid, fdata in core["functions"].items():
        conn.execute("INSERT INTO nist_functions VALUES (?, ?, ?)", (fid, fdata["name"], ""))
        for cid, cname in fdata["categories"].items():
            conn.execute("INSERT INTO nist_categories VALUES (?, ?, ?)", (cid, fid, cname))
    assert conn.execute("SELECT COUNT(*) FROM nist_categories").fetchone()[0] == 22
    er = Path("docs/schemas/ontology_er_diagram.md").read_text()
    assert "erDiagram" in er and "TECHNICAL_CHECKS" in er
    print("3/3 ALL DATABASE ONTOLOGY & ER DIAGRAM TESTS PASSED!")
if __name__ == "__main__": test_database_ontology_schema()
