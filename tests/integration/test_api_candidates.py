import asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.routes.results import router
from src.domain.models.task import Task
from src.infrastructure.persistence.sqlite_task_repository import SqliteTaskRepository
from src.services.result_storage_service import save_result_record


def test_candidates_classification_and_search(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("APP_DATABASE_FILE", str(tmp_path / "test.sqlite3"))
    asyncio.run(SqliteTaskRepository().save(Task(
        task_name="Demo", keyword="demo", enabled=False, max_pages=1, personal_only=False, min_price="100", max_price="200",
        ai_prompt_base_file="base.txt", ai_prompt_criteria_file="criteria.txt",
    )))
    def add(item_id, price, checks=None, **extra):
        analysis = {"is_recommended": True, "reason": "AI推荐", "analysis_source": "ai", **extra}
        if checks is not None:
            analysis["hard_checks"] = checks
        record = {"任务名称": "Demo", "搜索关键字": "demo", "爬取时间": "2026-12-22T10:00:00",
                  "商品信息": {"商品ID": item_id, "商品标题": f"Demo {item_id}", "当前售价": str(price),
                               "商品链接": f"https://www.goofish.com/item?id={item_id}"},
                  "卖家信息": {"卖家昵称": "Seller"}, "ai_analysis": analysis}
        asyncio.run(save_result_record(record, "demo"))

    met = {"condition": "型号", "status": "met"}
    unknown = {"condition": "电池", "status": "unknown"}
    unmet = {"condition": "拆修", "status": "unmet"}
    add("buyable", 150, [met])
    add("legacy", 150)
    add("empty", 150, [])
    add("unknown", 150, [met, unknown])
    add("blocked", 150, [met, unknown, unmet])
    add("expensive", 300, [met])
    add("failed", 150, [met], error_code="timeout")
    add("keyword", 150, [met], analysis_source="keyword")
    add("not-recommended", 150, [met], is_recommended=False)
    add("hidden", 150, [met])
    add("expired", 150, [met])
    from src.infrastructure.persistence.sqlite_connection import sqlite_connection
    with sqlite_connection() as conn:
        conn.execute("UPDATE result_items SET status='hidden' WHERE item_id='hidden'")
        conn.execute("UPDATE result_items SET status='expired' WHERE item_id='expired'")
        conn.commit()
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    def get(**params):
        response = client.get("/api/results/candidates", params=params)
        assert response.status_code == 200
        return response.json()

    all_items = get(category="all")
    assert all_items["counts"] == {"buyable": 1, "needs_review": 3}
    assert all_items["total_items"] == 4
    assert all_items["items"][0]["_candidate_status"] == "buyable"
    assert [i["商品信息"]["商品ID"] for i in get()["items"]] == ["buyable"]
    review = get(category="needs_review")
    assert {i["商品信息"]["商品ID"] for i in review["items"]} == {"legacy", "empty", "unknown"}
    assert all(i["_candidate_status"] == "needs_review" and not i["_candidate"] for i in review["items"])
    assert get(category="all", q="legacy")["counts"] == {"buyable": 0, "needs_review": 1}
    assert len(get(category="all", limit=2, page=2)["items"]) == 2
    assert client.get("/api/results/candidates", params={"category": "invalid"}).status_code == 422
