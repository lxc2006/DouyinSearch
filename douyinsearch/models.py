"""Video metadata, deduplication, and local search filters."""

from dataclasses import dataclass, fields, replace
from datetime import datetime, timedelta
from enum import StrEnum
import re
from typing import Iterable
from urllib.parse import parse_qs, urlsplit, urlunsplit
from zoneinfo import ZoneInfo


BEIJING = ZoneInfo("Asia/Shanghai")
VIDEO_PATH = re.compile(r"/video/(\d+)(?:/|$)")


class TimePrecision(StrEnum):
    EXACT = "精确时间戳"
    MINUTE = "分钟"
    DATE = "日期"
    RELATIVE = "相对时间"


class SortOrder(StrEnum):
    ORIGINAL = "原始搜索顺序"
    NEWEST = "发布时间降序"
    OLDEST = "发布时间升序"
    MOST_LIKED = "点赞量降序"
    LEAST_LIKED = "点赞量升序"
    LONGEST = "视频时长降序"
    SHORTEST = "视频时长升序"


def terms(text: str) -> tuple[str, ...]:
    unique = {}
    for part in re.split(r"[\n,，]+", text):
        if value := part.strip():
            unique.setdefault(value.casefold(), value)
    return tuple(unique.values())


def tag_name(text: str) -> str:
    return text.strip().strip("#＃").strip()


def search_queries(keywords: str, topics: str) -> tuple[str, ...]:
    topic_queries = (f"#{name}" for topic in terms(topics) if (name := tag_name(topic)))
    return terms("\n".join((*terms(keywords), *topic_queries)))


def http_url(value: str | None) -> str | None:
    if not value:
        return None
    try:
        url = urlsplit(value)
        if url.scheme in ("https", "http") and url.hostname and not url.username:
            return value
    except ValueError:
        pass
    return None


def video_link(value: str | None) -> tuple[str | None, str | None]:
    if not http_url(value):
        return None, None
    url = urlsplit(value)
    if url.hostname not in ("www.douyin.com", "douyin.com", "v.douyin.com"):
        return None, None
    match = VIDEO_PATH.fullmatch(url.path)
    modal_id = parse_qs(url.query).get("modal_id", [""])[0]
    video_id = match[1] if match else modal_id if modal_id.isdecimal() else None
    if video_id:
        return video_id, f"https://www.douyin.com/video/{video_id}"
    hostname = "www.douyin.com" if url.hostname == "douyin.com" else url.hostname
    link = urlunsplit(("https", hostname, url.path.rstrip("/"), "", ""))
    return None, link


@dataclass(frozen=True, slots=True)
class Video:
    collected_at: datetime
    video_id: str | None = None
    title: str | None = None
    description: str | None = None
    author_name: str | None = None
    author_id: str | None = None
    published_at: datetime | None = None
    published_precision: TimePrecision | None = None
    published_label: str | None = None
    duration_seconds: float | None = None
    like_count: int | None = None
    like_label: str | None = None
    like_estimated: bool | None = None
    comment_count: int | None = None
    comment_label: str | None = None
    comment_estimated: bool | None = None
    share_count: int | None = None
    share_label: str | None = None
    share_estimated: bool | None = None
    favorite_count: int | None = None
    favorite_label: str | None = None
    favorite_estimated: bool | None = None
    hashtags: tuple[str, ...] = ()
    cover_url: str | None = None
    permalink: str | None = None
    preview_source: str | None = None
    source_keywords: tuple[str, ...] = ()

    @property
    def playback_url(self) -> str | None:
        if self.preview_source == self.permalink:
            return None
        return http_url(self.preview_source)

    @property
    def identity(self) -> str | None:
        link_id, link = video_link(self.permalink)
        if video_id := self.video_id or link_id:
            return f"video:{video_id}"
        return link

    @property
    def exact_time(self) -> bool:
        return self.published_at is not None and self.published_precision == TimePrecision.EXACT


TIME_QUALITY = {
    None: 0,
    TimePrecision.RELATIVE: 1,
    TimePrecision.DATE: 2,
    TimePrecision.MINUTE: 3,
    TimePrecision.EXACT: 4,
}


def merge_video(old: Video, new: Video) -> Video:
    values = {
        field.name: getattr(new, field.name)
        for field in fields(old)
        if getattr(old, field.name) is None and getattr(new, field.name) is not None
    }
    if len(new.description or "") > len(old.description or ""):
        values["description"] = new.description
    if TIME_QUALITY[new.published_precision] > TIME_QUALITY[old.published_precision]:
        values.update(
            published_at=new.published_at,
            published_precision=new.published_precision,
            published_label=new.published_label,
        )
    for metric in ("like", "comment", "share", "favorite"):
        estimated = f"{metric}_estimated"
        if getattr(old, estimated) is True and getattr(new, estimated) is False:
            for suffix in ("count", "label", "estimated"):
                attr = f"{metric}_{suffix}"
                values[attr] = getattr(new, attr)
    values["hashtags"] = terms("\n".join((*old.hashtags, *new.hashtags)))
    values["source_keywords"] = terms("\n".join((*old.source_keywords, *new.source_keywords)))
    return replace(old, **values)


class VideoResults:
    def __init__(self) -> None:
        self._videos: dict[str | int, Video] = {}

    def add(self, video: Video) -> None:
        key = video.identity
        if key is None:
            self._videos[len(self._videos)] = video
            return
        old = self._videos.get(key)
        self._videos[key] = merge_video(old, video) if old else video

    def all(self) -> tuple[Video, ...]:
        return tuple(self._videos.values())


@dataclass(frozen=True, slots=True)
class Filters:
    required_words: tuple[str, ...] = ()
    excluded_words: tuple[str, ...] = ()
    required_tags: tuple[str, ...] = ()
    excluded_tags: tuple[str, ...] = ()
    all_words: bool = True
    all_tags: bool = True
    from_time: datetime | None = None
    to_time: datetime | None = None
    keep_unknown_time: bool = False
    min_seconds: float | None = None
    max_seconds: float | None = None
    min_likes: int | None = None
    max_likes: int | None = None
    unreviewed_only: bool = False

    def matches(self, video: Video, reviewed: set[str]) -> bool:
        if self.unreviewed_only and video.identity in reviewed:
            return False
        text = "\n".join(item for item in (video.title, video.description) if item).casefold()
        tags = {tag_name(tag).casefold() for tag in video.hashtags}
        if self.required_words:
            matches = (word.casefold() in text for word in self.required_words)
            if not (all(matches) if self.all_words else any(matches)):
                return False
        if self.required_tags:
            matches = (tag_name(tag).casefold() in tags for tag in self.required_tags)
            if not (all(matches) if self.all_tags else any(matches)):
                return False
        if any(word.casefold() in text for word in self.excluded_words):
            return False
        if any(tag_name(tag).casefold() in tags for tag in self.excluded_tags):
            return False
        if self.from_time is not None or self.to_time is not None:
            if not video.exact_time:
                if not self.keep_unknown_time:
                    return False
            elif not within(video.published_at, self.from_time, self.to_time):
                return False
        return within(video.duration_seconds, self.min_seconds, self.max_seconds) and within(
            video.like_count, self.min_likes, self.max_likes
        )


def within(value, lower, upper) -> bool:
    if lower is None and upper is None:
        return True
    return value is not None and (lower is None or value >= lower) and (upper is None or value <= upper)


def select_videos(
    videos: Iterable[Video], filters: Filters, reviewed: set[str], order: SortOrder
) -> list[Video]:
    selected = [video for video in videos if filters.matches(video, reviewed)]
    if order == SortOrder.ORIGINAL:
        return selected
    field, desc = {
        SortOrder.NEWEST: ("published_at", True),
        SortOrder.OLDEST: ("published_at", False),
        SortOrder.MOST_LIKED: ("like_count", True),
        SortOrder.LEAST_LIKED: ("like_count", False),
        SortOrder.LONGEST: ("duration_seconds", True),
        SortOrder.SHORTEST: ("duration_seconds", False),
    }[order]
    present = [video for video in selected if getattr(video, field) is not None]
    missing = [video for video in selected if getattr(video, field) is None]
    present.sort(key=lambda video: getattr(video, field), reverse=desc)
    return present + missing


def duration_text(seconds: float | None) -> str:
    if seconds is None:
        return "时长未知"
    minutes, secs = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    clock = f"{minutes:02d}:{secs:02d}"
    return f"{hours}:{clock}" if hours else clock


def relative_time(value: datetime, now: datetime) -> str:
    seconds = max(0, int((now - value).total_seconds()))
    if seconds < 60:
        return "刚刚"
    if seconds < 3600:
        return f"{seconds // 60} 分钟前"
    if seconds < 86400:
        return f"{seconds // 3600} 小时前"
    return f"{seconds // 86400} 天前"


@dataclass(frozen=True, slots=True)
class CollectionOptions:
    per_keyword: int = 100
    total: int = 300
    pages: int = 5
    valid_limit: int | None = None
    network_seconds: int = 30
    task_seconds: int = 300
    retries: int = 2
    concurrency: int = 1
    page_size: int = 12
    stop_on_valid: bool = False
    platform_sort: str = "综合排序"


def platform_time_labels(filters: Filters, reference: datetime) -> tuple[str, ...]:
    if filters.from_time is None or filters.keep_unknown_time:
        return ()
    span = reference - filters.from_time
    if span <= timedelta(days=1):
        return ("一天内", "最近一天", "24小时内")
    if span <= timedelta(days=7):
        return ("一周内", "最近一周", "7天内")
    if span <= timedelta(days=180):
        return ("半年内", "最近半年", "180天内")
    return ()
