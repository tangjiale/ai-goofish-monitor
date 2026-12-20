"""Re-run selected failed analysis rows with the current task prompt and model."""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import tempfile

from src.infrastructure.persistence.sqlite_connection import sqlite_connection
from src.infrastructure.persistence.storage_names import build_result_filename


def is_failed(analysis: dict) -> bool:
    return analysis.get('analysis_source') != 'keyword' and bool(
        analysis.get('error') or str(analysis.get('reason', '')).startswith('AI分析异常:')
    )


def load_candidates(ids: list[int], task_id: int, latest: int | None = None):
    with sqlite_connection() as db:
        task = db.execute(
            "SELECT * FROM tasks WHERE id=? AND decision_mode='ai'", (task_id,)
        ).fetchone()
        if task is None:
            raise ValueError('找不到指定的 AI 任务。')
        filename = build_result_filename(task['keyword'])
        if latest is not None:
            rows = db.execute(
                """SELECT id,raw_json FROM result_items
                   WHERE task_name=? AND result_filename=? AND status='active'
                     AND COALESCE(json_extract(raw_json,'$.ai_analysis.analysis_source'),'ai') != 'keyword'
                     AND (NULLIF(json_extract(raw_json,'$.ai_analysis.error'),'') IS NOT NULL
                          OR json_extract(raw_json,'$.ai_analysis.reason') LIKE 'AI分析异常:%')
                   ORDER BY crawl_time DESC,id DESC LIMIT ?""",
                (task['task_name'], filename, latest),
            ).fetchall()
        else:
            placeholders = ','.join('?' for _ in ids)
            rows = db.execute(
                f"""SELECT id,raw_json FROM result_items
                    WHERE id IN ({placeholders}) AND task_name=? AND result_filename=?""",
                (*ids, task['task_name'], filename),
            ).fetchall()
        return task, [row for row in rows if is_failed(
            json.loads(row['raw_json']).get('ai_analysis') or {}
        )]


def save_analysis(row, analysis: dict) -> bool:
    record = json.loads(row['raw_json'])
    if not is_failed(record.get('ai_analysis') or {}):
        return False
    analysis = dict(analysis, analysis_source='ai', keyword_hit_count=0)
    analysis.pop('error', None)
    analysis.pop('error_code', None)
    record['ai_analysis'] = analysis
    with sqlite_connection() as db:
        result = db.execute(
            """UPDATE result_items
               SET raw_json=?,is_recommended=?,analysis_source='ai',keyword_hit_count=0
               WHERE id=? AND raw_json=?""",
            (json.dumps(record, ensure_ascii=False), int(analysis['is_recommended']),
             row['id'], row['raw_json']),
        )
        db.commit()
        return result.rowcount == 1


def backup_database() -> Path:
    with sqlite_connection() as db:
        root = Path(db.execute('PRAGMA database_list').fetchone()[2]).parent / 'backups'
        root.mkdir(mode=0o700, exist_ok=True)
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        path = root / f'before-analysis-retry-{stamp}.sqlite3'
        path.touch(mode=0o600, exist_ok=False)
        with sqlite3.connect(path) as backup:
            db.backup(backup)
            if backup.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise RuntimeError('数据库备份校验失败，未执行重试。')
    return path


async def retry_rows(task, rows) -> int:
    from src import ai_handler as handler

    base = Path(task['ai_prompt_base_file']).read_text(encoding='utf-8')
    criteria = Path(task['ai_prompt_criteria_file']).read_text(encoding='utf-8')
    prompt = base.replace('{{CRITERIA_SECTION}}', criteria)
    if not prompt.strip() or handler.client is None:
        raise RuntimeError('AI 模型或任务提示词未配置。')
    # Limit historical jobs separately from the scheduled crawler.
    handler.client = handler.client.with_options(timeout=100, max_retries=0)
    max_parallel = asyncio.Semaphore(2)

    async def retry_one(row) -> bool:
        async with max_parallel:
            record = json.loads(row['raw_json'])
            data = {key: value for key, value in record.items() if key != 'ai_analysis'}
            if task['description']:
                data['任务购买需求'] = task['description']
            info = data.get('商品信息', {})
            try:
                paths = []
                urls = info.get('商品图片列表') or []
                if task['analyze_images'] and urls:
                    paths = await handler.download_all_images(
                        str(row['id']), urls, f'retry_{row["id"]}', concurrency=4
                    )
                    if not paths:
                        print(f'{row["id"]}: 图片不可用，按文字分析。', flush=True)
                result = await asyncio.wait_for(
                    handler.get_ai_analysis(data, paths, prompt), timeout=180
                )
                if not result or not handler.validate_ai_response_format(result):
                    raise ValueError('invalid result')
                result['retry_image_count'] = len(paths)
                result['reanalyzed_at'] = datetime.now().astimezone().isoformat()
                result['analysis_model'] = handler.MODEL_NAME
                if not save_analysis(row, result):
                    print(f'{row["id"]}: 记录已变化，未覆盖。', flush=True)
                    return False
                print(f'{row["id"]}: 已更新（{len(paths)} 张图）。', flush=True)
                return True
            except Exception as exc:
                print(f'{row["id"]}: 未覆盖旧记录（{type(exc).__name__}）。', flush=True)
                return False

    old_dir = handler.IMAGE_SAVE_DIR
    try:
        with tempfile.TemporaryDirectory(prefix='goofish-retry-') as images:
            handler.IMAGE_SAVE_DIR = images
            return sum(await asyncio.gather(*(retry_one(row) for row in rows)))
    finally:
        handler.IMAGE_SAVE_DIR = old_dir
        await handler.client.close()


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--task-id', type=int, required=True)
    selector = cli.add_mutually_exclusive_group(required=True)
    selector.add_argument('--ids', type=int, nargs='+', help='result_items 行 ID')
    selector.add_argument('--latest', type=int, choices=range(1, 11), help='最近失败条数')
    cli.add_argument('--apply', action='store_true', help='发起 AI 调用并仅写回成功结果')
    args = cli.parse_args()
    ids = list(dict.fromkeys(args.ids or []))
    if len(ids) > 10 or (ids and min(ids) <= 0):
        cli.error('每次指定 1 到 10 个正整数行 ID。')
    task, rows = load_candidates(ids, args.task_id, latest=args.latest)
    print('符合条件的失败记录:', ', '.join(str(row['id']) for row in rows) or '无', flush=True)
    if not args.apply or not rows:
        return 0
    print(f'已备份数据库: {backup_database().name}', flush=True)
    success = asyncio.run(retry_rows(task, rows))
    print(f'写回 {success}/{len(rows)} 条；未发通知。', flush=True)
    return int(success != len(rows))


if __name__ == '__main__':
    raise SystemExit(main())
