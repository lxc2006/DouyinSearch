"""Search task lifecycle and limits shared by the desktop and source probe."""

import asyncio
from dataclasses import dataclass
from datetime import datetime
import logging
from pathlib import Path
from threading import Event
from time import monotonic
from typing import Callable

from playwright.async_api import Error

from douyinsearch.models import CollectionOptions, Filters, Video, VideoResults, platform_time_labels
from douyinsearch.source import (
    DOUYIN,
    SORT_LABELS,
    AccessStopped,
    BrowserSearch,
    Checkpoint,
    SourceError,
    browser_session,
    duration_labels,
    temporary_error,
)


log = logging.getLogger(__name__)


class Control:
    def __init__(self) -> None:
        self.cancelled = Event()
        self.paused = Event()
        self.verifying = Event()

    async def checkpoint(self) -> None:
        while (self.paused.is_set() or self.verifying.is_set()) and not self.cancelled.is_set():
            await asyncio.sleep(0.15)
        if self.cancelled.is_set():
            raise asyncio.CancelledError


@dataclass(frozen=True, slots=True)
class SearchRequest:
    queries: tuple[str, ...]
    filters: Filters
    options: CollectionOptions
    reviewed: set[str]
    reference: datetime


@dataclass(frozen=True, slots=True)
class Batch:
    keyword: str
    page: int
    raw: int
    duplicates: int
    platform_filters: tuple[str, ...]
    ordered: bool | None


@dataclass(frozen=True, slots=True)
class Snapshot:
    videos: tuple[Video, ...] = ()
    batches: tuple[Batch, ...] = ()
    raw: int = 0
    completed: int = 0
    failures: int = 0
    elapsed: float = 0
    sorts: tuple[str, ...] = ("综合排序",)
    times: tuple[str, ...] = ()
    durations: tuple[str, ...] = ()
    notices: tuple[str, ...] = ()
    reason: str = ""
    awaiting_verification: bool = False


class Run:
    def __init__(self) -> None:
        self.results = VideoResults()
        self.batches: list[Batch] = []
        self.raw = 0
        self.completed = 0
        self.failures = 0
        self.started = monotonic()
        self.sorts = {"综合排序"}
        self.times: set[str] = set()
        self.durations: set[str] = set()
        self.notices: list[str] = []
        self.reason = ""
        self.verification_pages = 0

    def snapshot(self) -> Snapshot:
        return Snapshot(
            videos=self.results.all(),
            batches=tuple(self.batches),
            raw=self.raw,
            completed=self.completed,
            failures=self.failures,
            elapsed=monotonic() - self.started,
            sorts=tuple(name for name in SORT_LABELS if name in self.sorts),
            times=tuple(sorted(self.times)),
            durations=tuple(sorted(self.durations)),
            notices=tuple(self.notices),
            reason=self.reason,
            awaiting_verification=self.verification_pages > 0,
        )

    def finish(self, reason: str) -> None:
        if not self.reason:
            self.reason = reason


async def retry(operation, options: CollectionOptions, checkpoint: Checkpoint):
    for attempt in range(options.retries + 1):
        await checkpoint()
        try:
            return await operation()
        except (Error, SourceError) as error:
            if attempt == options.retries or not temporary_error(error):
                raise
            await asyncio.sleep(0.5)


def ordering_value(video: Video, applied: tuple[str, ...]):
    if "最新发布" in applied:
        return video.published_at if video.exact_time else None
    if "点赞最多" in applied or "最多点赞" in applied:
        return video.like_count if video.like_estimated is False else None
    return None


async def collect(
    request: SearchRequest, profile: Path, control: Control, on_update: Callable[[Snapshot], None]
) -> Snapshot:
    run = Run()
    options = request.options
    times = platform_time_labels(request.filters, request.reference)
    durations = duration_labels(request.filters.min_seconds, request.filters.max_seconds)
    queries = iter(request.queries)
    loop = asyncio.get_running_loop()
    task_timeout = asyncio.timeout(options.task_seconds)
    seconds_remaining = float(options.task_seconds)

    async def checkpoint() -> None:
        await control.checkpoint()
        if run.reason:
            raise asyncio.CancelledError

    def verification_changed(waiting: bool) -> None:
        nonlocal seconds_remaining
        if waiting:
            run.verification_pages += 1
            if run.verification_pages == 1:
                if (deadline := task_timeout.when()) is not None and not task_timeout.expired():
                    seconds_remaining = max(0, deadline - loop.time())
                    task_timeout.reschedule(None)
                control.verifying.set()
        else:
            run.verification_pages -= 1
            if run.verification_pages == 0:
                control.verifying.clear()
                if not task_timeout.expired():
                    task_timeout.reschedule(loop.time() + seconds_remaining)
        on_update(run.snapshot())

    async def use_browser() -> None:
        async with browser_session(profile, options.network_seconds) as context:
            async def worker() -> None:
                for keyword in queries:
                    if run.reason:
                        break
                    await checkpoint()
                    source = BrowserSearch(context, options.network_seconds, checkpoint, verification_changed)
                    try:
                        await search_keyword(source, keyword)
                    except AccessStopped as error:
                        run.failures += 1
                        run.finish(str(error))
                    except (Error, SourceError) as error:
                        run.failures += 1
                        message = str(error) if isinstance(error, SourceError) else str(error).splitlines()[0]
                        run.notices.append(f"{keyword}：{message}")
                        log.warning("Search for a keyword failed: %s", message)
                    finally:
                        await source.close()
                    on_update(run.snapshot())

            async with asyncio.TaskGroup() as group:
                for _ in range(min(len(request.queries), options.concurrency)):
                    group.create_task(worker())

    async def search_keyword(source: BrowserSearch, keyword: str) -> None:
        async def prepare() -> None:
            await source.open(keyword)
            await source.wait_ready()
            await source.apply_filters(options.platform_sort, times, durations)

        await retry(prepare, options, checkpoint)
        run.sorts.update(source.sorts)
        run.times.update(source.times)
        run.durations.update(source.durations)
        if options.platform_sort not in source.sorts:
            run.notices.append(f"{keyword}：网页未提供所选平台排序，使用网页默认顺序。")
        seen: set[str] = set()
        gathered = 0
        previous_value = None
        for page in range(1, options.pages + 1):
            if run.reason:
                return
            first = page == 1
            records = await retry(lambda: source.next_batch(seen, keyword, first), options, checkpoint)
            await checkpoint()
            if run.reason:
                return
            raw = 0
            duplicates = 0
            ordered = None
            known = {video.identity for video in run.results.all()}
            for video in records:
                if gathered == options.per_keyword or run.reason:
                    break
                duplicates += int(video.identity in known)
                run.results.add(video)
                known.add(video.identity)
                gathered += 1
                run.raw += 1
                raw += 1
                value = ordering_value(video, source.applied)
                if value is not None and previous_value is not None:
                    ordered = (ordered is not False) and previous_value >= value
                if value is not None:
                    previous_value = value
                if run.raw >= options.total:
                    run.finish("已达到全局采集上限")
                elif options.stop_on_valid and options.valid_limit is not None:
                    valid = sum(request.filters.matches(item, request.reviewed) for item in run.results.all())
                    if valid >= options.valid_limit:
                        run.finish("已达到有效结果数量")
            run.batches.append(Batch(keyword, page, raw, duplicates, source.applied, ordered))
            on_update(run.snapshot())
            if run.reason:
                return
            if not records or gathered == options.per_keyword:
                break
        run.completed += 1

    async def wait_for_stop() -> None:
        while not (run.reason or control.cancelled.is_set()):
            await asyncio.sleep(0.15)

    try:
        async with task_timeout:
            collecting = asyncio.create_task(use_browser())
            stopping = asyncio.create_task(wait_for_stop())
            try:
                await asyncio.wait((collecting, stopping), return_when=asyncio.FIRST_COMPLETED)
                if collecting.done():
                    await collecting
            finally:
                for task in (collecting, stopping):
                    if not task.done():
                        task.cancel()
                await asyncio.gather(collecting, stopping, return_exceptions=True)
    except TimeoutError:
        run.finish("已达到任务时长上限")
    except asyncio.CancelledError:
        if not control.cancelled.is_set():
            raise
    except Error as error:
        run.failures += 1
        run.finish(f"浏览器无法启动或已关闭。请检查 Microsoft Edge。{str(error).splitlines()[0]}")
    except ExceptionGroup as error:
        run.failures += 1
        run.finish(f"浏览器任务中断。{error.exceptions[0]}")
    if control.cancelled.is_set():
        run.finish("任务已取消")
    if not run.reason:
        run.finish("搜索结束，部分关键词未能读取" if run.failures else "搜索完成")
    result = run.snapshot()
    on_update(result)
    return result


async def login(profile: Path, timeout_seconds: int, control: Control, ready: Callable[[], None]) -> None:
    async with browser_session(profile, timeout_seconds) as context:
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(DOUYIN, wait_until="domcontentloaded")
        ready()
        while not control.cancelled.is_set() and any(not item.is_closed() for item in context.pages):
            await asyncio.sleep(0.2)
