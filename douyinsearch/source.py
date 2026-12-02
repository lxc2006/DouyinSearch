"""Read the visible results and controls of a regular Douyin browser session."""

import asyncio
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
import math
from pathlib import Path
import re
from typing import Awaitable, Callable
from urllib.parse import quote, unquote, urlsplit

from playwright.async_api import BrowserContext, Error, Page, Response, TimeoutError, async_playwright

from douyinsearch.models import BEIJING, TimePrecision, Video, http_url, terms, video_link


DOUYIN = "https://www.douyin.com"
CARD_SELECTOR = 'a[href*="/video/"], a[href*="modal_id="], [data-video-id], [data-aweme-id]'
SORT_LABELS = {
    "综合排序": ("综合排序",),
    "最新发布": ("最新发布",),
    "点赞最多": ("最多点赞", "点赞最多"),
}
TIME_LABELS = ("一天内", "最近一天", "24小时内", "一周内", "最近一周", "7天内", "半年内", "最近半年", "180天内")
DURATION_LABELS = ("1分钟以内", "1分钟内", "0-1分钟", "1-5分钟", "1–5分钟", "5分钟以上")
VERIFICATION_TEXT = re.compile(r"安全验证|滑块验证|请完成验证")
ACCESS_DENIED_TEXT = re.compile(r"访问受限|访问过于频繁|请求过于频繁|访问频繁|请求频繁|访问被拒绝")
LOGIN_TEXT = re.compile(r"登录后(?:查看|搜索|观看|继续|浏览|查看更多)|请先登录|登录后解锁")
NO_RESULTS = re.compile(r"^(?:暂无搜索结果|未找到相关(?:视频|内容)|暂未找到相关(?:视频|内容)|没有找到相关(?:视频|内容))")
END_TEXT = re.compile(r"^(?:没有更多(?:内容|视频|结果)?了|已加载全部(?:内容|视频|结果)|到底了)$")


PAGE_SAMPLE = r"""
(selector) => {
    const valid = node => !!node && node.getClientRects().length > 0 &&
        getComputedStyle(node).visibility === 'visible';
    const display = node => valid(node) ? (node.innerText || '').trim() : '';
    const httpSource = sources => sources.find(
        source => typeof source === 'string' && /^https?:\/\//i.test(source)
    ) || null;
    const list = [...document.querySelectorAll(selector)].filter(node =>
        valid(node) && !node.closest('header, nav, footer, [role="navigation"]'));
    const candidate = node => {
        const semantic = node.closest('[data-e2e="search-video-item"], [data-e2e="search-result"], [data-e2e="video-item"], article, li');
        if (semantic && semantic.querySelectorAll(selector).length <= 2) return semantic;
        if (node.matches('[data-video-id], [data-aweme-id]')) return node;
        if (node.querySelector('img, video')) return node;
        return node.parentElement?.querySelectorAll(selector).length === 1 ? node.parentElement : node;
    };
    const cards = [];
    const rendered = new Set();
    for (const item of list) {
        const card = candidate(item);
        if (rendered.has(card)) continue;
        const link = card.matches('a[href]') ? card : card.querySelector('a[href*="/video/"], a[href*="modal_id="]');
        const media = card.querySelector('video');
        const videoId = card.dataset.videoId || item.dataset.videoId;
        const awemeId = card.dataset.awemeId || item.dataset.awemeId;
        const timecodes = [...card.querySelectorAll('span, div')].filter(node => node.childElementCount === 0)
            .map(display).filter(text => /^(?:\d+:)?\d{1,2}:\d{2}$/.test(text));
        if (!link && !videoId && !(awemeId && (media || timecodes.length))) continue;
        if (link && !new URL(link.href).pathname.startsWith('/video/') && !videoId && !media && !timecodes.length) continue;
        rendered.add(card);
        const read = (selector) => {
            const node = card.querySelector(selector);
            return valid(node) ? display(node) || node.getAttribute('aria-label') || node.title || '' : '';
        };
        const author = [...card.querySelectorAll('a[href*="/user/"]')].find(valid);
        const image = [...card.querySelectorAll('img')].find(node => valid(node) &&
            !node.closest('a[href*="/user/"]') && (node.width >= 80 || node.height >= 80));
        const clock = card.querySelector('time');
        const text = display(card);
        const tags = [...card.querySelectorAll('a[href*="/topic/"], a[href*="/hashtag/"], [data-e2e="video-challenge"]')]
            .map(display).filter(Boolean);
        cards.push({
            href: link?.href || null,
            videoId: videoId || awemeId || null,
            description: read('[data-e2e="video-desc"], [data-e2e="search-video-desc"], [data-e2e="video-desc-text"]'),
            title: read('[data-e2e="video-title"]') || link?.title || '',
            text,
            author: display(author) || read('[data-e2e="video-author"], [data-e2e="search-video-author"]'),
            authorUrl: author?.href || null,
            datetime: valid(clock) ? clock.getAttribute('datetime') : null,
            time: display(clock) || read('[data-e2e="video-publish-time"], [data-e2e="publish-time"]'),
            duration: Number.isFinite(media?.duration) && media.duration > 0 ? media.duration : null,
            clock: read('[data-e2e="video-duration"], [class*="duration" i]') || timecodes[0] || '',
            like: read('[data-e2e="video-like-count"], [aria-label^="点赞"], [title^="点赞"], [class*="likeCount" i]'),
            comment: read('[data-e2e="video-comment-count"], [aria-label^="评论"], [title^="评论"]'),
            share: read('[data-e2e="video-share-count"], [aria-label^="分享"], [title^="分享"]'),
            favorite: read('[data-e2e="video-collect-count"], [aria-label^="收藏"], [title^="收藏"]'),
            cover: httpSource([image?.currentSrc, image?.src, media?.poster]),
            preview: httpSource([
                media?.currentSrc, media?.src,
                ...[...(media?.querySelectorAll('source[src]') || [])].map(source => source.src),
            ]),
            tags,
        });
    }
    const dialogs = [...document.querySelectorAll('[role="dialog"], [aria-modal="true"], [class*="captcha" i], [id*="captcha" i], [data-e2e*="login"]')]
        .filter(valid).map(display).filter(Boolean);
    const controls = [];
    const textAreas = document.querySelectorAll('p, span, h1, h2, h3, [role="alert"], [role="status"], [data-e2e*="empty"]');
    for (const node of textAreas) {
        if (node.closest(selector) || node.closest('[data-e2e="search-video-item"], [data-e2e="video-item"]')) continue;
        const text = display(node);
        if (text && text.length <= 100) controls.push(text);
    }
    const challenge = [...document.querySelectorAll('iframe[src*="captcha"], iframe[src*="verify"]')].some(valid);
    return {cards, dialogs, controls, challenge};
}
"""

SCROLL_RESULTS = r"""
(selector) => {
    const list = [...document.querySelectorAll(selector)].filter(node => node.getClientRects().length);
    let scroller = list.at(-1)?.parentElement;
    while (scroller && scroller !== document.body) {
        if (/(auto|scroll)/.test(getComputedStyle(scroller).overflowY) && scroller.scrollHeight > scroller.clientHeight) {
            scroller.scrollTo({top: scroller.scrollHeight, behavior: 'instant'});
            return;
        }
        scroller = scroller.parentElement;
    }
    window.scrollTo({top: document.documentElement.scrollHeight, behavior: 'instant'});
}
"""


class SourceError(Exception):
    """A search could not be read."""


class AccessStopped(SourceError):
    """A login, rate limit, or other explicit access restriction stopped the task."""


class NetworkError(SourceError):
    """An ordinary temporary browser or network failure."""


Checkpoint = Callable[[], Awaitable[None]]


@asynccontextmanager
async def browser_session(profile: Path, timeout_seconds: int):
    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            str(profile),
            channel="msedge",
            headless=False,
            locale="zh-CN",
            timeout=timeout_seconds * 1000,
        )
        try:
            context.set_default_timeout(timeout_seconds * 1000)
            yield context
        finally:
            await context.close()


def metric_value(value: str | None) -> tuple[int | None, str | None, bool | None]:
    if not value:
        return None, None, None
    match = re.search(r"(?<![\d.])(\d[\d,]*(?:\.\d+)?)\s*([万亿wWkK])?\s*(\+)?", value)
    if not match:
        return None, None, None
    amount, unit, plus = match.groups()
    factor = {"万": 10000, "w": 10000, "k": 1000, "亿": 100000000}
    count = int(Decimal(amount.replace(",", "")) * factor.get((unit or "").casefold(), 1))
    label = amount + (unit or "") + (plus or "")
    return count, label, bool(unit or plus or "." in amount or "约" in value)


def parse_time(value: str | None, observed_at: datetime, *, structured: bool = False):
    if not value:
        return None, None
    text = re.sub(r"^(?:发布于|发布时间[：:]?)\s*", "", value.strip()).lstrip("· ").strip()
    if structured and re.fullmatch(r"\d{10}|\d{13}", text):
        epoch = int(text) / (1000 if len(text) == 13 else 1)
        return datetime.fromtimestamp(epoch, BEIJING), TimePrecision.EXACT
    iso = re.fullmatch(
        r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?"
        r"(?:(?:T|\s+)(\d{1,2}):(\d{2})(?::(\d{2}(?:\.\d+)?))?(Z|[+-]\d{2}:?\d{2})?)?",
        text,
    )
    if iso:
        year, month, day, hour, minute, seconds, offset = iso.groups()
        normalized = f"{int(year):04}-{int(month):02}-{int(day):02}T{int(hour or 0):02}:{minute or '00'}:{seconds or '00'}{offset or ''}"
        try:
            parsed = datetime.fromisoformat(normalized)
        except ValueError:
            return None, None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=BEIJING)
        precision = TimePrecision.EXACT if seconds is not None else TimePrecision.MINUTE if hour is not None else TimePrecision.DATE
        return parsed.astimezone(BEIJING), precision
    relative = re.fullmatch(r"(\d+)\s*(秒钟?|分钟|小时|天|周)前", text)
    if relative:
        amount, unit = relative.groups()
        factors = {"秒": 1, "秒钟": 1, "分钟": 60, "小时": 3600, "天": 86400, "周": 604800}
        return observed_at - timedelta(seconds=int(amount) * factors[unit]), TimePrecision.RELATIVE
    if text == "刚刚":
        return observed_at, TimePrecision.RELATIVE
    return None, None


def clock_seconds(value: str) -> float | None:
    match = re.fullmatch(r"(?:(\d+):)?(\d{1,2}):([0-5]\d)", value.strip())
    if match:
        hour, minute, second = match.groups()
        return float(int(hour or 0) * 3600 + int(minute) * 60 + int(second))
    return None


def read_video(row: dict, keyword: str, observed_at: datetime) -> Video | None:
    video_id, permalink = video_link(row.get("href"))
    candidate_id = row.get("videoId") or ""
    if not video_id and candidate_id.isdecimal():
        video_id = candidate_id
        permalink = f"{DOUYIN}/video/{video_id}"
    if permalink is None:
        return None
    lines = [line.strip() for line in row["text"].splitlines() if line.strip()]
    time_label = row.get("time") or next((line for line in lines if parse_time(line, observed_at)[0]), None)
    published_at, precision = parse_time(row.get("datetime"), observed_at, structured=True)
    if published_at is None:
        published_at, precision = parse_time(time_label, observed_at)
    author = (row.get("author") or "").lstrip("@").strip() or None
    author_url = http_url(row.get("authorUrl"))
    author_id = None
    if author_url:
        author_id = unquote(urlsplit(author_url).path).removeprefix("/user/").strip("/") or None
    description = row.get("description") or None
    title = row.get("title") or description
    if not title:
        title = next(
            (
                line
                for line in lines
                if line != time_label
                and line.lstrip("@").strip() != author
                and not line.startswith(("点赞", "评论", "收藏", "分享", "@"))
                and not re.fullmatch(r"[\d.,:万亿wWkK+ ]+", line)
            ),
            None,
        )
    tags = (*row["tags"], *re.findall(r"[#＃]([^\s#＃，。！!？?]+)", description or title or ""))
    metrics = {}
    for key, prefix in (("like", "点赞"), ("comment", "评论"), ("share", "分享"), ("favorite", "收藏")):
        label = row[key] or next((line for line in lines if line.startswith(prefix)), None)
        count, label, estimated = metric_value(label)
        metrics.update({f"{key}_count": count, f"{key}_label": label, f"{key}_estimated": estimated})
    duration = row.get("duration")
    if duration is None or not math.isfinite(duration) or duration <= 0:
        duration = clock_seconds(row.get("clock") or "")
    return Video(
        collected_at=observed_at,
        video_id=video_id,
        title=title,
        description=description,
        author_name=author,
        author_id=author_id,
        published_at=published_at,
        published_precision=precision,
        published_label=time_label or row.get("datetime") or None,
        duration_seconds=duration,
        hashtags=terms("\n".join(tags)),
        cover_url=http_url(row.get("cover")),
        permalink=permalink,
        preview_source=http_url(row.get("preview")),
        source_keywords=(keyword,),
        **metrics,
    )


def duration_labels(min_seconds: float | None, max_seconds: float | None) -> tuple[str, ...]:
    if max_seconds is not None and max_seconds < 60:
        return DURATION_LABELS[:3]
    if min_seconds is not None and min_seconds >= 60 and max_seconds is not None and max_seconds < 300:
        return DURATION_LABELS[3:5]
    if min_seconds is not None and min_seconds > 300:
        return DURATION_LABELS[5:]
    return ()


def search_ready(data: dict) -> bool:
    return bool(data["cards"]) or any(NO_RESULTS.search(text) for text in data["controls"])


def media_address(value: object) -> str | None:
    if isinstance(value, str):
        return http_url(value)
    if isinstance(value, dict):
        candidates = value.get("url_list") or value.get("urlList")
        if isinstance(candidates, list):
            return next((url for item in candidates if isinstance(item, str) and (url := http_url(item))), None)
    return None


def search_media(payload: object) -> dict[str, tuple[str | None, str | None]]:
    if not isinstance(payload, dict):
        return {}
    items = payload.get("data") or payload.get("aweme_list")
    if not isinstance(items, list):
        return {}
    media = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        record = item.get("aweme_info") or item.get("awemeInfo") or item
        if not isinstance(record, dict) or not isinstance(video := record.get("video"), dict):
            continue
        video_id = str(record.get("aweme_id") or record.get("awemeId") or "")
        if video_id.isdecimal():
            play = media_address(video.get("play_addr_h264")) or media_address(video.get("play_addr") or video.get("playAddr"))
            cover = media_address(video.get("cover")) or media_address(video.get("origin_cover"))
            if play or cover:
                media[video_id] = (play, cover)
    return media


class BrowserSearch:
    def __init__(
        self,
        context: BrowserContext,
        timeout: int,
        checkpoint: Checkpoint,
        verification_changed: Callable[[bool], None],
    ) -> None:
        self.context = context
        self.timeout = timeout
        self.checkpoint = checkpoint
        self.verification_changed = verification_changed
        self.verification_seconds = 0.0
        self.page: Page | None = None
        self.blocked = ""
        self.sorts: tuple[str, ...] = ("综合排序",)
        self.times: tuple[str, ...] = ()
        self.durations: tuple[str, ...] = ()
        self.applied: tuple[str, ...] = ()
        self.search_responses: list[Response] = []
        self.media_by_id: dict[str, tuple[str | None, str | None]] = {}

    def watch_response(self, response: Response) -> None:
        url = urlsplit(response.url)
        if url.hostname not in ("douyin.com", "www.douyin.com"):
            return
        if response.status == 429:
            self.blocked = "抖音返回限频（HTTP 429）。采集已停止。"
        elif response.status == 401 and response.request.resource_type in ("document", "fetch", "xhr"):
            self.blocked = "抖音要求登录（HTTP 401）。请使用「登录抖音」，完成后再搜索。"
        elif response.status in (403, 451) and response.request.resource_type in ("document", "fetch", "xhr"):
            self.blocked = f"抖音拒绝访问（HTTP {response.status}）。采集已停止。"
        elif (
            response.status == 200
            and response.request.resource_type in ("fetch", "xhr")
            and "search" in url.path.casefold()
            and "json" in response.headers.get("content-type", "")
        ):
            self.search_responses.append(response)

    async def read_search_media(self) -> None:
        # These responses were delivered by the normal browser search. Match media by visible video ID.
        responses, self.search_responses = self.search_responses, []
        for response in responses:
            try:
                self.media_by_id.update(search_media(await response.json()))
            except (Error, ValueError):
                continue

    async def open(self, keyword: str) -> None:
        if self.page is None:
            self.page = await self.context.new_page()
            self.page.on("response", self.watch_response)
        await self.checkpoint()
        url = f"{DOUYIN}/search/{quote(keyword, safe='')}?type=video"
        response = await self.page.goto(url, wait_until="domcontentloaded", timeout=self.timeout * 1000)
        if self.blocked:
            raise AccessStopped(self.blocked)
        if response and response.status >= 500:
            raise NetworkError(f"抖音网页暂时不可用（HTTP {response.status}）")
        if response and response.status >= 400:
            raise SourceError(f"抖音搜索页返回 HTTP {response.status}")

    async def close(self) -> None:
        if self.page is not None and not self.page.is_closed():
            await self.page.close()

    async def state(self) -> dict:
        await self.checkpoint()
        data = await self.read_state()
        if data["challenge"]:
            data = await self.wait_for_verification()
            await self.checkpoint()
        return data

    async def read_state(self) -> dict:
        if self.blocked:
            raise AccessStopped(self.blocked)
        url = urlsplit(self.page.url)
        if re.search(r"/(?:captcha|verify)(?:/|$)", url.path):
            return {"cards": [], "dialogs": [], "controls": [], "challenge": True}
        if re.search(r"/(?:passport|login)(?:/|$)", url.path):
            raise AccessStopped("抖音要求登录。请使用「登录抖音」，完成后再搜索。")
        data = await self.page.evaluate(PAGE_SAMPLE, CARD_SELECTOR)
        messages = (*data["dialogs"], *data["controls"])
        if any(ACCESS_DENIED_TEXT.search(text) for text in messages):
            raise AccessStopped("抖音显示访问限制。采集已停止。")
        data["challenge"] = data["challenge"] or any(VERIFICATION_TEXT.search(text) for text in messages)
        needs_login = any(LOGIN_TEXT.search(text) for text in data["dialogs"]) or (
            not data["cards"] and any(LOGIN_TEXT.search(text) for text in data["controls"])
        )
        if needs_login and not data["challenge"]:
            raise AccessStopped("抖音要求登录。请使用「登录抖音」，完成后再搜索。")
        return data

    async def wait_for_verification(self) -> dict:
        loop = asyncio.get_running_loop()
        started = loop.time()
        self.verification_changed(True)
        try:
            while not self.page.is_closed():
                try:
                    data = await self.read_state()
                except Error as error:
                    if self.page.is_closed():
                        break
                    if "Execution context was destroyed" not in str(error):
                        raise
                else:
                    url = urlsplit(self.page.url)
                    if (
                        not data["challenge"]
                        and url.hostname in ("douyin.com", "www.douyin.com")
                        and (url.path == "/search" or url.path.startswith("/search/"))
                        and search_ready(data)
                    ):
                        return data
                await asyncio.sleep(0.3)
            raise AccessStopped("验证失败。验证网页已关闭。")
        finally:
            self.verification_seconds += loop.time() - started
            self.verification_changed(False)

    async def wait_ready(self) -> dict:
        loop = asyncio.get_running_loop()
        until = loop.time() - self.verification_seconds + self.timeout
        while True:
            data = await self.state()
            if search_ready(data):
                return data
            if loop.time() - self.verification_seconds >= until:
                raise SourceError("搜索页未显示可读取的视频卡片或明确的空结果。请检查登录状态与网页结构。")
            await asyncio.sleep(0.3)

    async def visible_text(self, text: str):
        for locator in await self.page.get_by_text(text, exact=True).all():
            if await locator.is_visible() and await locator.evaluate(
                "(node, selector) => !node.closest(selector)", CARD_SELECTOR
            ):
                return locator
        return None

    async def apply_filters(self, sort: str, time: tuple[str, ...], duration: tuple[str, ...]) -> None:
        # Only use labels that the current page exposes in its visible search controls.
        filter_button = await self.visible_text("筛选")
        if filter_button is None:
            return
        try:
            await filter_button.click(timeout=min(self.timeout * 1000, 2000))
        except TimeoutError:
            await self.state()
            return
        await self.state()
        controls = {}
        for text in (*[item for labels in SORT_LABELS.values() for item in labels], *TIME_LABELS, *DURATION_LABELS):
            if (locator := await self.visible_text(text)) is not None:
                controls[text] = locator
        self.sorts = tuple(name for name, labels in SORT_LABELS.items() if any(label in controls for label in labels))
        self.sorts = self.sorts or ("综合排序",)
        self.times = tuple(label for label in TIME_LABELS if label in controls)
        self.durations = tuple(label for label in DURATION_LABELS if label in controls)
        if not self.times and not self.durations and self.sorts == ("综合排序",):
            return
        applied = []
        for labels in (SORT_LABELS.get(sort, ()) if sort != "综合排序" else (), time, duration):
            selection = next((label for label in labels if label in controls), None)
            if selection is None:
                continue
            await self.checkpoint()
            locator = await self.visible_text(selection)
            if locator is None:
                if (button := await self.visible_text("筛选")) is not None:
                    await button.click(timeout=min(self.timeout * 1000, 2000))
                    locator = await self.visible_text(selection)
            if locator is not None:
                await locator.click(timeout=min(self.timeout * 1000, 2000))
                applied.append(selection)
                await self.state()
        self.applied = tuple(applied)
        if self.applied:
            await self.page.wait_for_timeout(700)

    async def next_batch(self, seen: set[str], keyword: str, first: bool) -> list[Video]:
        await self.checkpoint()
        if not first:
            more = self.page.get_by_role("button", name="加载更多", exact=True)
            if await more.count() == 1 and await more.is_visible():
                await more.click()
            else:
                await self.page.evaluate(SCROLL_RESULTS, CARD_SELECTOR)
        loop = asyncio.get_running_loop()
        until = loop.time() - self.verification_seconds + self.timeout
        while True:
            data = await self.state()
            if data["cards"]:
                await self.read_search_media()
                if self.blocked:
                    raise AccessStopped(self.blocked)
                await self.checkpoint()
            now = datetime.now(BEIJING)
            batch = []
            for row in data["cards"]:
                video = read_video(row, keyword, now)
                if video and video.identity and video.identity not in seen:
                    play, cover = self.media_by_id.get(video.video_id, (None, None))
                    video = replace(video, preview_source=video.playback_url or play, cover_url=video.cover_url or cover)
                    batch.append(video)
                    seen.add(video.identity)
            if batch:
                return batch
            if any(NO_RESULTS.search(text) or END_TEXT.search(text) for text in data["controls"]):
                return []
            if loop.time() - self.verification_seconds >= until:
                if not first and data["cards"]:
                    return []
                raise SourceError("已加载的搜索页没有可识别的视频链接，无法读取这一批结果。")
            await asyncio.sleep(0.35)


def temporary_error(error: Exception) -> bool:
    if isinstance(error, (TimeoutError, NetworkError)):
        return True
    return isinstance(error, Error) and bool(
        re.search(r"ERR_(?:CONNECTION|NETWORK|INTERNET|NAME_NOT_RESOLVED|TIMED_OUT|ADDRESS_UNREACHABLE)", str(error))
    )
