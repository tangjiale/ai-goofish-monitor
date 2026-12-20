import json

from src.infrastructure.persistence.sqlite_connection import init_schema, sqlite_connection
from src.infrastructure.persistence.storage_names import build_result_filename
from src.services.retry_failed_analysis import load_candidates, save_analysis


def test_retry_only_updates_selected_failed_ai_and_preserves_identity(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_DATABASE_FILE", str(tmp_path / "sample.sqlite3"))
    keyword = "test"
    filename = build_result_filename(keyword)
    with sqlite_connection() as db:
        init_schema(db)
        db.execute(
            """INSERT INTO tasks (id,task_name,enabled,keyword,analyze_images,max_pages,
               personal_only,ai_prompt_base_file,ai_prompt_criteria_file,account_strategy,
               free_shipping,new_publish_option,decision_mode,keyword_rules_json,is_running)
               VALUES(0,'test',1,?,1,1,0,'a','b','default',0,'','ai','[]',0)""",
            (keyword,),
        )
        for ident, analysis in (
            (1, {"analysis_source": "ai", "error": "bad", "is_recommended": False}),
            (2, {"analysis_source": "ai", "is_recommended": False}),
            (3, {"analysis_source": "keyword", "error": "irrelevant", "is_recommended": False}),
        ):
            db.execute(
                """INSERT INTO result_items (id,result_filename,keyword,task_name,crawl_time,
                   link_unique_key,status,is_recommended,keyword_hit_count,raw_json)
                   VALUES(?,?,?,'test','2026-12-18',?,'active',0,0,?)""",
                (ident, filename, keyword, str(ident),
                 json.dumps({"商品信息": {"商品ID": str(ident)}, "ai_analysis": analysis})),
            )
        db.commit()

    _, rows = load_candidates([1, 2, 3], 0)
    assert [row["id"] for row in rows] == [1]
    _, recent = load_candidates([], 0, latest=10)
    assert [row["id"] for row in recent] == [1]
    answer = {"is_recommended": True, "reason": "confirmed"}
    assert save_analysis(rows[0], answer)
    assert not save_analysis(rows[0], answer)
    assert load_candidates([], 0, latest=10)[1] == []
    with sqlite_connection() as db:
        row = db.execute("SELECT * FROM result_items WHERE id=1").fetchone()
        raw = json.loads(row["raw_json"])
        assert row["is_recommended"] == 1 and row["status"] == "active"
        assert raw["商品信息"]["商品ID"] == "1"
        assert raw["ai_analysis"]["reason"] == "confirmed"
        assert "error" not in raw["ai_analysis"]
