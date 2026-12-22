"""
结果数据的 SQLite 读写服务。
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from src.infrastructure.persistence.sqlite_bootstrap import bootstrap_sqlite_storage
from src.infrastructure.persistence.sqlite_connection import sqlite_connection
from src.infrastructure.persistence.storage_names import build_result_filename
from src.services.price_history_service import parse_price_value
from src.services.result_blacklist_service import (
    match_blacklist_keywords,
    normalize_blacklist_keywords,
)


@dataclass(frozen=True)
class ProductFilters:
    query: str = ""
    min_price: float | None = None
    max_price: float | None = None


class ResultStatus(str, Enum):
    ALL = "all"
    RECOMMENDED = "recommended"
    NOT_RECOMMENDED = "not_recommended"
    FAILED = "failed"
    PENDING = "pending"
    SKIPPED = "skipped"


def classify_result_status(record: dict) -> ResultStatus:
    analysis = record.get("ai_analysis")
    if not isinstance(analysis, dict):
        return ResultStatus.PENDING
    reason = str(analysis.get("reason") or "")
    if analysis.get("error") or analysis.get("error_code") or reason.startswith(
        ("AI分析异常:", "AI analysis returned None", "任务未配置AI prompt")
    ):
        return ResultStatus.FAILED
    if analysis.get("analysis_skipped") is True or reason == "商品已跳过AI分析，直接通知":
        return ResultStatus.SKIPPED
    if analysis.get("is_recommended") is True:
        return ResultStatus.RECOMMENDED
    if analysis.get("is_recommended") is False:
        return ResultStatus.NOT_RECOMMENDED
    return ResultStatus.PENDING


SORT_COLUMN_MAP = {
    "crawl_time": "crawl_time",
    "publish_time": "COALESCE(publish_time, '')",
    "price": "COALESCE(price, 0)",
    "keyword_hit_count": "keyword_hit_count",
}


def _get_link_unique_key(link: str) -> str:
    return link.split("&", 1)[0]


def _fallback_unique_key(record: dict, item: dict) -> str:
    item_id = str(item.get("商品ID") or "").strip()
    if item_id:
        return f"item:{item_id}"
    digest = hashlib.sha1(
        json.dumps(record, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    return f"hash:{digest}"


def _parse_raw_record(raw_json: str, *, status: str | None = None) -> dict:
    record = json.loads(raw_json)
    if status is not None:
        record["_status"] = status
    return record


def _build_query_conditions(
    *,
    filename: str,
    ai_recommended_only: bool,
    keyword_recommended_only: bool,
) -> tuple[str, list]:
    conditions = ["result_filename = ?"]
    params: list = [filename]
    if ai_recommended_only:
        conditions.append("is_recommended = 1")
        conditions.append("analysis_source = ?")
        params.append("ai")
    if keyword_recommended_only:
        conditions.append("is_recommended = 1")
        conditions.append("analysis_source = ?")
        params.append("keyword")
    return " AND ".join(conditions), params


def _sort_expression(sort_by: str, sort_order: str) -> str:
    column = SORT_COLUMN_MAP.get(sort_by, SORT_COLUMN_MAP["crawl_time"])
    direction = "ASC" if sort_order == "asc" else "DESC"
    return f"(CASE WHEN status = 'active' THEN 0 ELSE 1 END), {column} {direction}, id {direction}"


def _load_blacklist_keywords_from_conn(conn, filename: str) -> list[str]:
    row = conn.execute(
        """
        SELECT blacklist_keywords_json
        FROM result_blacklist_rules
        WHERE result_filename = ?
        """,
        (filename,),
    ).fetchone()
    if row is None:
        return []
    try:
        payload = json.loads(row["blacklist_keywords_json"] or "[]")
    except json.JSONDecodeError:
        return []
    return normalize_blacklist_keywords(payload)


def _decorate_record_visibility(record: dict, status: str | None, blacklist_keywords: list[str]) -> dict:
    matched_keywords = match_blacklist_keywords(record, blacklist_keywords)
    hidden_reason = None
    if status == "expired":
        hidden_reason = "expired"
    elif status and status != "active":
        hidden_reason = "manual"
    elif matched_keywords:
        hidden_reason = "rule"

    record["_status"] = status or "active"
    record["_matched_blacklist_keywords"] = matched_keywords
    record["_hidden_reason"] = hidden_reason
    record["_effective_hidden"] = hidden_reason is not None
    return record


def _is_record_visible(record: dict) -> bool:
    return record.get("_effective_hidden") is not True


def _load_filtered_records_from_conn(
    conn,
    *,
    filename: str,
    ai_recommended_only: bool,
    keyword_recommended_only: bool,
    sort_by: str,
    sort_order: str,
    include_hidden: bool,
    result_status: ResultStatus = ResultStatus.ALL,
    product_filters: ProductFilters = ProductFilters(),
) -> list[dict]:
    where_clause, params = _build_query_conditions(
        filename=filename,
        ai_recommended_only=ai_recommended_only,
        keyword_recommended_only=keyword_recommended_only,
    )
    if product_filters.min_price is not None:
        where_clause += " AND price >= ?"
        params.append(product_filters.min_price)
    if product_filters.max_price is not None:
        where_clause += " AND price <= ?"
        params.append(product_filters.max_price)
    order_clause = _sort_expression(sort_by, sort_order)
    rows = conn.execute(
        f"""
        SELECT raw_json, status, EXISTS (
            SELECT 1 FROM result_favorites AS f WHERE f.item_id = result_items.item_id
        ) AS favorited
        FROM result_items
        WHERE {where_clause}
        ORDER BY {order_clause}
        """,
        tuple(params),
    ).fetchall()
    blacklist_keywords = _load_blacklist_keywords_from_conn(conn, filename)

    records: list[dict] = []
    search_terms = product_filters.query.casefold().split()
    for row in rows:
        record = _parse_raw_record(str(row["raw_json"]), status=row["status"])
        if search_terms:
            product = record.get("商品信息") or {}
            seller = record.get("卖家信息") or {}
            haystack = " ".join(str(field or "") for field in (
                product.get("商品标题"), product.get("商品ID"),
                seller.get("卖家昵称") or product.get("卖家昵称"),
            )).casefold()
            if not all(term in haystack for term in search_terms):
                continue
        status = classify_result_status(record)
        if result_status != ResultStatus.ALL and status != result_status:
            continue
        if (ai_recommended_only or keyword_recommended_only) and status != ResultStatus.RECOMMENDED:
            continue
        record["_result_status"] = status.value
        record["_favorited"] = bool(row["favorited"])
        decorated = _decorate_record_visibility(record, row["status"], blacklist_keywords)
        if include_hidden or _is_record_visible(decorated):
            records.append(decorated)
    return records


async def save_result_record(record: dict, keyword: str) -> bool:
    return await asyncio.to_thread(_save_result_record_sync, record, keyword)


def _save_result_record_sync(record: dict, keyword: str) -> bool:
    bootstrap_sqlite_storage()
    item = record.get("商品信息", {}) or {}
    analysis = record.get("ai_analysis", {}) or {}
    link = str(item.get("商品链接") or "")
    link_unique_key = _get_link_unique_key(link) if link else _fallback_unique_key(record, item)
    keyword_hit_count = analysis.get("keyword_hit_count", 0)
    try:
        keyword_hit_count = int(keyword_hit_count)
    except (TypeError, ValueError):
        keyword_hit_count = 0

    with sqlite_connection() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO result_items (
                result_filename, keyword, task_name, crawl_time, publish_time, price,
                price_display, item_id, title, link, link_unique_key, seller_nickname,
                is_recommended, analysis_source, keyword_hit_count, raw_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                build_result_filename(keyword),
                record.get("搜索关键字", keyword),
                record.get("任务名称", ""),
                record.get("爬取时间", ""),
                item.get("发布时间"),
                parse_price_value(item.get("当前售价")),
                item.get("当前售价"),
                item.get("商品ID"),
                item.get("商品标题"),
                link,
                link_unique_key,
                (record.get("卖家信息", {}) or {}).get("卖家昵称") or item.get("卖家昵称"),
                1 if analysis.get("is_recommended") else 0,
                analysis.get("analysis_source"),
                keyword_hit_count,
                json.dumps(record, ensure_ascii=False),
            ),
        )
        conn.commit()
    return True


def load_processed_link_keys(keyword: str) -> set[str]:
    bootstrap_sqlite_storage()
    filename = build_result_filename(keyword)
    with sqlite_connection() as conn:
        rows = conn.execute(
            "SELECT link_unique_key FROM result_items WHERE result_filename = ?",
            (filename,),
        ).fetchall()
    return {str(row["link_unique_key"]) for row in rows if row["link_unique_key"]}


async def list_result_filenames() -> list[str]:
    return await asyncio.to_thread(_list_result_filenames_sync)


def _list_result_filenames_sync() -> list[str]:
    bootstrap_sqlite_storage()
    with sqlite_connection() as conn:
        rows = conn.execute(
            """
            SELECT result_filename, MAX(crawl_time) AS latest_crawl_time
            FROM result_items
            GROUP BY result_filename
            ORDER BY latest_crawl_time DESC, result_filename DESC
            """
        ).fetchall()
    return [str(row["result_filename"]) for row in rows]


async def result_file_exists(filename: str) -> bool:
    return await asyncio.to_thread(_result_file_exists_sync, filename)


def _result_file_exists_sync(filename: str) -> bool:
    bootstrap_sqlite_storage()
    with sqlite_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM result_items WHERE result_filename = ? LIMIT 1",
            (filename,),
        ).fetchone()
    return row is not None


async def delete_result_file_records(filename: str) -> int:
    return await asyncio.to_thread(_delete_result_file_records_sync, filename)


def _delete_result_file_records_sync(filename: str) -> int:
    bootstrap_sqlite_storage()
    with sqlite_connection() as conn:
        # Keep the most recent saved-card data before the source is removed.
        conn.execute(
            """
            UPDATE result_favorites AS f
            SET (raw_json, price, status) = (
                SELECT raw_json, price, status FROM result_items WHERE id = f.source_result_id
            )
            WHERE result_filename = ? AND EXISTS (
                SELECT 1 FROM result_items WHERE id = f.source_result_id
            )
            """,
            (filename,),
        )
        cursor = conn.execute(
            "DELETE FROM result_items WHERE result_filename = ?",
            (filename,),
        )
        conn.commit()
    return int(cursor.rowcount or 0)


async def query_result_records(
    filename: str,
    *,
    ai_recommended_only: bool,
    keyword_recommended_only: bool,
    sort_by: str,
    sort_order: str,
    page: int,
    limit: int,
    include_hidden: bool = False,
    result_status: ResultStatus = ResultStatus.ALL,
    product_filters: ProductFilters = ProductFilters(),
) -> tuple[int, list[dict]]:
    return await asyncio.to_thread(
        _query_result_records_sync,
        filename,
        ai_recommended_only,
        keyword_recommended_only,
        sort_by,
        sort_order,
        page,
        limit,
        include_hidden,
        result_status,
        product_filters,
    )


def _query_result_records_sync(
    filename: str,
    ai_recommended_only: bool,
    keyword_recommended_only: bool,
    sort_by: str,
    sort_order: str,
    page: int,
    limit: int,
    include_hidden: bool,
    result_status: ResultStatus,
    product_filters: ProductFilters,
) -> tuple[int, list[dict]]:
    bootstrap_sqlite_storage()
    offset = max(page - 1, 0) * limit
    with sqlite_connection() as conn:
        records = _load_filtered_records_from_conn(
            conn,
            filename=filename,
            ai_recommended_only=ai_recommended_only,
            keyword_recommended_only=keyword_recommended_only,
            sort_by=sort_by,
            sort_order=sort_order,
            include_hidden=include_hidden,
            result_status=result_status,
            product_filters=product_filters,
        )
    total = len(records)
    return total, records[offset: offset + limit]


async def load_all_result_records(
    filename: str,
    *,
    ai_recommended_only: bool,
    keyword_recommended_only: bool,
    sort_by: str,
    sort_order: str,
    include_hidden: bool = False,
    result_status: ResultStatus = ResultStatus.ALL,
    product_filters: ProductFilters = ProductFilters(),
) -> list[dict]:
    return await asyncio.to_thread(
        _load_all_result_records_sync,
        filename,
        ai_recommended_only,
        keyword_recommended_only,
        sort_by,
        sort_order,
        include_hidden,
        result_status,
        product_filters,
    )


def _load_all_result_records_sync(
    filename: str,
    ai_recommended_only: bool,
    keyword_recommended_only: bool,
    sort_by: str,
    sort_order: str,
    include_hidden: bool,
    result_status: ResultStatus,
    product_filters: ProductFilters,
) -> list[dict]:
    bootstrap_sqlite_storage()
    with sqlite_connection() as conn:
        return _load_filtered_records_from_conn(
            conn,
            filename=filename,
            ai_recommended_only=ai_recommended_only,
            keyword_recommended_only=keyword_recommended_only,
            sort_by=sort_by,
            sort_order=sort_order,
            include_hidden=include_hidden,
            result_status=result_status,
            product_filters=product_filters,
        )


async def build_result_ndjson(filename: str) -> str:
    return await asyncio.to_thread(_build_result_ndjson_sync, filename)


def _build_result_ndjson_sync(filename: str) -> str:
    bootstrap_sqlite_storage()
    with sqlite_connection() as conn:
        rows = conn.execute(
            "SELECT raw_json FROM result_items WHERE result_filename = ? ORDER BY id ASC",
            (filename,),
        ).fetchall()
    return "\n".join(str(row["raw_json"]) for row in rows)


async def load_result_summary(filename: str) -> dict | None:
    return await asyncio.to_thread(_load_result_summary_sync, filename)


def _load_result_summary_sync(filename: str) -> dict | None:
    bootstrap_sqlite_storage()
    with sqlite_connection() as conn:
        visible_records = _load_filtered_records_from_conn(
            conn,
            filename=filename,
            ai_recommended_only=False,
            keyword_recommended_only=False,
            sort_by="crawl_time",
            sort_order="desc",
            include_hidden=False,
        )
    if not visible_records:
        return None

    recommended_records = [
        record
        for record in visible_records
        if (record.get("ai_analysis", {}) or {}).get("is_recommended") is True
    ]
    ai_recommended_items = 0
    keyword_recommended_items = 0
    for record in recommended_records:
        source = (record.get("ai_analysis", {}) or {}).get("analysis_source")
        if source == "ai":
            ai_recommended_items += 1
        elif source == "keyword":
            keyword_recommended_items += 1

    return {
        "total_items": len(visible_records),
        "recommended_items": len(recommended_records),
        "ai_recommended_items": ai_recommended_items,
        "keyword_recommended_items": keyword_recommended_items,
        "latest_crawl_time": visible_records[0].get("爬取时间"),
        "latest_record": visible_records[0],
        "latest_recommendation": recommended_records[0] if recommended_records else None,
    }


async def update_item_status(filename: str, item_id: str, status: str) -> bool:
    valid = {"active", "hidden", "expired"}
    if status not in valid:
        raise ValueError(f"status must be one of {valid}")
    return await asyncio.to_thread(_update_item_status_sync, filename, item_id, status)


def _update_item_status_sync(filename: str, item_id: str, status: str) -> bool:
    bootstrap_sqlite_storage()
    with sqlite_connection() as conn:
        cursor = conn.execute(
            "UPDATE result_items SET status = ? WHERE result_filename = ? AND item_id = ?",
            (status, filename, item_id),
        )
        conn.commit()
        return cursor.rowcount > 0


async def load_result_blacklist_keywords(filename: str) -> list[str]:
    return await asyncio.to_thread(_load_result_blacklist_keywords_sync, filename)


def _load_result_blacklist_keywords_sync(filename: str) -> list[str]:
    bootstrap_sqlite_storage()
    with sqlite_connection() as conn:
        return _load_blacklist_keywords_from_conn(conn, filename)


async def save_result_blacklist_keywords(filename: str, keywords: list[str]) -> list[str]:
    return await asyncio.to_thread(_save_result_blacklist_keywords_sync, filename, keywords)


def _save_result_blacklist_keywords_sync(filename: str, keywords: list[str]) -> list[str]:
    bootstrap_sqlite_storage()
    normalized_keywords = normalize_blacklist_keywords(keywords)
    now = datetime.now().isoformat()
    with sqlite_connection() as conn:
        conn.execute(
            """
            INSERT INTO result_blacklist_rules (
                result_filename, blacklist_keywords_json, updated_at
            ) VALUES (?, ?, ?)
            ON CONFLICT(result_filename) DO UPDATE SET
                blacklist_keywords_json = excluded.blacklist_keywords_json,
                updated_at = excluded.updated_at
            """,
            (filename, json.dumps(normalized_keywords, ensure_ascii=False), now),
        )
        conn.commit()
    return normalized_keywords


def load_visible_result_item_ids(filename: str) -> set[str]:
    bootstrap_sqlite_storage()
    with sqlite_connection() as conn:
        visible_records = _load_filtered_records_from_conn(
            conn,
            filename=filename,
            ai_recommended_only=False,
            keyword_recommended_only=False,
            sort_by="crawl_time",
            sort_order="desc",
            include_hidden=False,
        )
    item_ids: set[str] = set()
    for record in visible_records:
        product = record.get("商品信息", {}) or {}
        item_id = str(product.get("商品ID") or "").strip()
        if item_id:
            item_ids.add(item_id)
    return item_ids


def set_result_favorite(item_id: str, filename: str, favorited: bool) -> bool:
    """Store one snapshot per listing, independent of the result file lifecycle."""
    bootstrap_sqlite_storage()
    with sqlite_connection() as conn:
        if not favorited:
            conn.execute("DELETE FROM result_favorites WHERE item_id = ?", (item_id,))
            conn.commit()
            return True
        cursor = conn.execute(
            """
            INSERT INTO result_favorites (
                item_id, source_result_id, result_filename, task_name, favorited_at, price, status, raw_json
            )
            SELECT item_id, id, result_filename, task_name, ?, price, status, raw_json
            FROM result_items WHERE result_filename = ? AND item_id = ?
            ORDER BY id DESC LIMIT 1
            ON CONFLICT(item_id) DO NOTHING
            """,
            (datetime.now().isoformat(), filename, item_id),
        )
        conn.commit()
        return cursor.rowcount > 0 or conn.execute(
            "SELECT 1 FROM result_favorites WHERE item_id = ?", (item_id,)
        ).fetchone() is not None


def query_result_favorites(
    *, keyword: str, filename: str | None, result_status: ResultStatus,
    sort: str, page: int, limit: int,
) -> tuple[int, list[dict], list[dict]]:
    orders = {
        "recent": "f.favorited_at DESC",
        "price_asc": "favorite_price IS NULL, favorite_price ASC, f.favorited_at DESC",
        "price_desc": "favorite_price IS NULL, favorite_price DESC, f.favorited_at DESC",
    }
    bootstrap_sqlite_storage()
    keyword = keyword.strip().casefold()
    offset = (page - 1) * limit
    total = 0
    items: list[dict] = []
    task_options: dict[str, str] = {}
    with sqlite_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT f.item_id, f.result_filename, f.task_name, f.favorited_at,
                   COALESCE(r.price, f.price) AS favorite_price,
                   COALESCE(r.status, f.status) AS status,
                   COALESCE(r.raw_json, f.raw_json) AS raw_json
            FROM result_favorites AS f
            LEFT JOIN result_items AS r ON r.id = f.source_result_id
            ORDER BY {orders[sort]}, f.item_id
            """
        )
        blacklist_by_file: dict[str, list[str]] = {}
        for row in rows:
            source = row["result_filename"]
            task_options.setdefault(source, row["task_name"] or source)
            if filename and filename != source:
                continue
            record = _parse_raw_record(row["raw_json"])
            status = classify_result_status(record)
            if result_status != ResultStatus.ALL and status != result_status:
                continue
            if keyword:
                product = record.get("商品信息") or {}
                seller = record.get("卖家信息") or {}
                fields = (
                    product.get("商品标题"), row["item_id"], row["task_name"],
                    record.get("搜索关键字"), seller.get("卖家昵称"), product.get("卖家昵称"),
                )
                if not any(keyword in str(field or "").casefold() for field in fields):
                    continue
            if offset <= total < offset + limit:
                if source not in blacklist_by_file:
                    blacklist_by_file[source] = _load_blacklist_keywords_from_conn(conn, source)
                record.update(
                    _result_status=status.value, _favorited=True,
                    _favorite_source=source, _favorited_at=row["favorited_at"],
                )
                items.append(_decorate_record_visibility(record, row["status"], blacklist_by_file[source]))
            total += 1
    options = [{"value": key, "label": label} for key, label in task_options.items()]
    return total, items, options


class CandidateStatus(str, Enum):
    ALL = "all"
    BUYABLE = "buyable"
    NEEDS_REVIEW = "needs_review"


def _candidate_status(record: dict, task_limits: dict[str, tuple[float | None, float | None]]) -> CandidateStatus | None:
    if classify_result_status(record) != ResultStatus.RECOMMENDED:
        return None
    analysis = record["ai_analysis"]
    if analysis.get("analysis_source") == "keyword":
        return None
    item = record.get("商品信息") or {}
    price = parse_price_value(item.get("当前售价"))
    task_name = str(record.get("任务名称") or "")
    if task_name not in task_limits:
        return None
    minimum, maximum = task_limits[task_name]
    if price is None or (minimum is not None and price < minimum) or (maximum is not None and price > maximum):
        return None
    checks = analysis.get("hard_checks")
    if not isinstance(checks, list) or not checks:
        return CandidateStatus.NEEDS_REVIEW
    statuses = [c.get("status") if isinstance(c, dict) else None for c in checks]
    # A known conflict must never enter either category, even if AI recommended it.
    if "unmet" in statuses:
        return None
    if all(status == "met" for status in statuses):
        return CandidateStatus.BUYABLE
    return CandidateStatus.NEEDS_REVIEW


def _is_buyable_candidate(record: dict, task_limits: dict[str, tuple[float | None, float | None]]) -> bool:
    return _candidate_status(record, task_limits) == CandidateStatus.BUYABLE


def _query_buyable_candidates_sync(
    page: int, limit: int, query: str = "", category: CandidateStatus = CandidateStatus.BUYABLE,
) -> tuple[int, list[dict], dict[str, int]]:
    bootstrap_sqlite_storage()
    with sqlite_connection() as conn:
        tasks = {str(r["task_name"]): (parse_price_value(r["min_price"]), parse_price_value(r["max_price"])) for r in conn.execute("SELECT task_name,min_price,max_price FROM tasks").fetchall()}
        rows = conn.execute("SELECT raw_json,status,result_filename,analysis_source FROM result_items WHERE is_recommended = 1 AND status = 'active' ORDER BY crawl_time DESC,id DESC").fetchall()
        blacklist_map = {str(r["result_filename"]): _load_blacklist_keywords_from_conn(conn, str(r["result_filename"])) for r in conn.execute("SELECT DISTINCT result_filename FROM result_items").fetchall()}
    terms = str(query or "").casefold().split()
    grouped: dict[str, list[dict]] = {"buyable": [], "needs_review": []}
    for row in rows:
        if row["analysis_source"] == "keyword":
            continue
        record = _parse_raw_record(str(row["raw_json"]), status=row["status"])
        decorated = _decorate_record_visibility(record, row["status"], blacklist_map.get(str(row["result_filename"]), []))
        if decorated.get("_effective_hidden"):
            continue
        candidate = _candidate_status(record, tasks)
        if candidate is None:
            continue
        if terms:
            item = record.get("商品信息") or {}
            seller = record.get("卖家信息") or {}
            haystack = " ".join(str(x or "") for x in (item.get("商品标题"), item.get("商品ID"), seller.get("卖家昵称"), item.get("卖家昵称"))).casefold()
            if not all(t in haystack for t in terms):
                continue
        record["_result_status"] = ResultStatus.RECOMMENDED.value
        record["_candidate"] = candidate == CandidateStatus.BUYABLE
        record["_candidate_status"] = candidate.value
        grouped[candidate.value].append(record)
    counts = {key: len(records) for key, records in grouped.items()}
    items = grouped["buyable"] + grouped["needs_review"] if category == CandidateStatus.ALL else grouped[category.value]
    total = len(items)
    offset = max(page - 1, 0) * limit
    return total, items[offset:offset + limit], counts


async def query_buyable_candidates(
    page: int = 1, limit: int = 24, query: str = "", category: CandidateStatus = CandidateStatus.BUYABLE,
) -> tuple[int, list[dict], dict[str, int]]:
    return await asyncio.to_thread(_query_buyable_candidates_sync, page, limit, query, category)
