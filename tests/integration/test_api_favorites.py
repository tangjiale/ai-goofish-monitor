import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.routes.results import router
from src.infrastructure.persistence.sqlite_connection import sqlite_connection


def test_favorites_are_shared_across_tasks_and_survive_result_deletion(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("APP_DATABASE_FILE", str(tmp_path / "favorites.sqlite3"))
    jsonl = tmp_path / "jsonl"
    jsonl.mkdir()
    filenames = ("first_full_data.jsonl", "second_full_data.jsonl")
    listings = (
        ("101", "iPad Pro", "¥2000", "王", {"is_recommended": True}),
        ("102", "Mac mini", "¥1700", "张", {"error_code": "incomplete"}),
        ("103", "iPad Air", "¥1200", "李", {"is_recommended": False}),
    )

    def record(listing, task):
        item_id, title, price, seller, result = listing
        return json.dumps({
            "任务名称": task, "爬取时间": "2026-12-18T12:00:00",
            "商品信息": {"商品ID": item_id, "商品标题": title, "当前售价": price,
                         "商品链接": f"https://www.goofish.com/item?id={item_id}"},
            "卖家信息": {"卖家昵称": seller}, "ai_analysis": result,
        }, ensure_ascii=False)

    for filename, task, catalog in [
        (filenames[0], "第一组", listings[:2]),
        (filenames[1], "第二组", (listings[0], listings[2])),
    ]:
        (jsonl / filename).write_text("\n".join(record(entry, task) for entry in catalog))

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    base = "/api/results/favorites"
    assert client.get(base).json()["total_items"] == 0
    assert client.put(f"{base}/missing", json={"filename": filenames[0]}).status_code == 404
    assert client.put(f"{base}/101", json={"filename": "../bad.jsonl"}).status_code == 400
    for item_id, filename in [("101", filenames[0]), ("101", filenames[1]),
                              ("102", filenames[0]), ("103", filenames[1])]:
        assert client.put(f"{base}/{item_id}", json={"filename": filename}).json() == {"favorited": True}
    assert client.get(f"/api/results/{filenames[1]}").json()["items"][-1]["_favorited"]
    favorites = client.get(base).json()
    assert favorites["total_items"] == 3
    assert favorites["items"][-1]["任务名称"] == "第一组"
    assert favorites["items"][-1]["_favorited_at"]
    assert {item["label"] for item in favorites["file_options"]} == {"第一组", "第二组"}

    def search(**params):
        data = client.get(base, params=params).json()
        return data["total_items"], [item["商品信息"]["商品ID"] for item in data["items"]]

    assert search(keyword="  IPAD ", sort="price_asc", limit=1, page=2) == (2, ["101"])
    assert search(keyword="王") == (1, ["101"])
    assert search(keyword="103") == (1, ["103"])
    assert search(filename=filenames[0], result_status="failed") == (1, ["102"])
    assert search(sort="price_desc") == (3, ["101", "102", "103"])
    assert search(result_status="pending") == (0, [])

    with sqlite_connection() as conn:
        conn.execute("UPDATE result_items SET raw_json = ? WHERE item_id = '102'",
                     (record((*listings[1][:4], {"is_recommended": True}), "第一组"),))
        conn.commit()
    assert search(result_status="recommended") == (2, ["102", "101"])
    assert client.delete(f"/api/results/files/{filenames[0]}").status_code == 200
    assert search(keyword="Mac") == (1, ["102"])
    assert search(result_status="recommended") == (2, ["102", "101"])  # last known snapshot
    for _ in range(2):
        assert client.delete(f"{base}/101").json() == {"favorited": False}
    assert search(keyword="王") == (0, [])
    assert not client.get(f"/api/results/{filenames[1]}").json()["items"][-1]["_favorited"]
