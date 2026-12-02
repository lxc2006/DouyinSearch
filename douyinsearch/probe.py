"""Run the V0.1 and V0.2 browser-source probe without starting Qt."""

import argparse
import asyncio
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from douyinsearch.models import BEIJING, CollectionOptions, Filters, search_queries
from douyinsearch.search import Control, SearchRequest, Snapshot, collect
from douyinsearch.source import SORT_LABELS
from douyinsearch.storage import data_directory


def render_report(snapshot: Snapshot, queries: tuple[str, ...], reference: datetime) -> str:
    lines = [
        "# DouyinSearch V1.0 数据源实测",
        "",
        f"- 北京时间：{reference.isoformat(timespec='seconds')}",
        f"- 查询：{', '.join(queries)}",
        f"- 结束原因：{snapshot.reason}",
        f"- 原始候选 {snapshot.raw} 条，去重后 {len(snapshot.videos)} 条，"
        f"完成 {snapshot.completed} 个查询，失败 {snapshot.failures} 个，用时 {snapshot.elapsed:.1f} 秒。",
        f"- 发现的平台排序：{'、'.join(snapshot.sorts)}（含网页默认排序）。",
        f"- 发现的原生时间范围：{'、'.join(snapshot.times) or '此次未观察到'}。",
        f"- 发现的原生时长范围：{'、'.join(snapshot.durations) or '此次未观察到'}。",
        "- 话题以带 # 的关键词提交到视频搜索页。",
        "",
        "## 批次",
        "",
        "| 查询 | 批次 | 读取 | 重复 | 网页控件 | 已知精度的记录顺序 |",
        "| --- | ---: | ---: | ---: | --- | --- |",
    ]
    for batch in snapshot.batches:
        keyword = batch.keyword.replace("|", "｜")
        ordered = {None: "样本不足", True: "符合", False: "存在逆序"}[batch.ordered]
        lines.append(
            f"| {keyword} | {batch.page} | {batch.raw} | {batch.duplicates} | "
            f"{'、'.join(batch.platform_filters) or '默认'} | {ordered} |"
        )
    lines += ["", "## 字段覆盖", "", "| 字段 | 已取得 / 去重后 |", "| --- | ---: |"]
    for field in (
        "video_id", "title", "description", "author_name", "author_id", "published_at",
        "duration_seconds", "like_count", "comment_count", "share_count", "favorite_count",
        "hashtags", "cover_url", "permalink", "preview_source", "collected_at", "source_keywords",
    ):
        present = sum(
            getattr(video, field) is not None and getattr(video, field) != ()
            for video in snapshot.videos
        )
        coverage = f"{present} / {len(snapshot.videos)}" if snapshot.videos else "无样本"
        lines.append(f"| {field} | {coverage} |")
    time_precision = Counter(
        video.published_precision or "未知" for video in snapshot.videos
    )
    estimates = sum(video.like_estimated is True for video in snapshot.videos)
    lines += [
        "",
        f"- 时间精度：{'、'.join(f'{name} {count} 条' for name, count in time_precision.items()) or '无样本'}。",
        f"- 点赞近似值：{estimates} 条。" if snapshot.videos else "- 点赞精度：无样本。",
        "- 预览字段是浏览器取得的媒体地址。实际播放需在桌面播放器中核查。",
    ]
    if snapshot.notices:
        lines += ["", "## 读取问题", "", *(f"- {message}" for message in snapshot.notices)]
    return "\n".join(lines) + "\n"


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("请输入大于 0 的整数")
    return parsed


def main() -> int:
    parser = argparse.ArgumentParser(description="在获准范围内探测抖音网页搜索，用实际样本生成报告。")
    parser.add_argument("--keywords", default="", help="以逗号分隔的关键词")
    parser.add_argument("--topics", default="", help="以逗号分隔的话题")
    parser.add_argument("--limit", type=positive_int, default=12, help="全局候选数上限")
    parser.add_argument("--pages", type=positive_int, default=2, help="每个查询的批次上限")
    parser.add_argument("--timeout", type=positive_int, default=30, help="网页等待时限（秒）")
    parser.add_argument("--sort", choices=SORT_LABELS, default="综合排序", help="网页排序")
    parser.add_argument("--recent-hours", type=positive_int, help="最近 N 小时")
    parser.add_argument("--min-seconds", type=float, help="最短视频时长")
    parser.add_argument("--max-seconds", type=float, help="最长视频时长")
    parser.add_argument("--report", type=Path, help="将实测报告写入指定文件")
    args = parser.parse_args()
    queries = search_queries(args.keywords, args.topics)
    if not queries:
        parser.error("请提供 --keywords 或 --topics")
    reference = datetime.now(BEIJING)
    filters = Filters(
        from_time=reference - timedelta(hours=args.recent_hours) if args.recent_hours else None,
        to_time=reference if args.recent_hours else None,
        min_seconds=args.min_seconds,
        max_seconds=args.max_seconds,
    )
    options = CollectionOptions(
        per_keyword=args.limit, total=args.limit, pages=args.pages, network_seconds=args.timeout, platform_sort=args.sort
    )
    request = SearchRequest(queries, filters, options, set(), reference)
    profile = data_directory() / "browser-profile"
    try:
        result = asyncio.run(collect(request, profile, Control(), lambda _: None))
    except KeyboardInterrupt:
        return 130
    report = render_report(result, queries, reference)
    if args.report:
        args.report.write_text(report, encoding="utf-8")
    print(report)
    return 1 if result.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
