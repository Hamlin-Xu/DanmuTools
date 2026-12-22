import re
import json
import time
import base64
import hashlib
import random
import string
import queue
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from time import mktime, strptime
from .base import BaseFetcher


OPENAPI_CLIENT_ID = "53e6cc67237fc59a"
OPENAPI_SHOW_URL = "https://openapi.youku.com/v2/shows/show.json"
OPENAPI_VIDEOS_URL = "https://openapi.youku.com/v2/shows/videos.json"


def get_youku_token(session):
    """纯 requests 获取优酷 _m_h5_tk token（替代 Selenium）。

    直接 GET 弹幕接口 URL（无需签名）即可让服务端下发 _m_h5_tk 与
    _m_h5_tk_enc cookie，从而免去启动浏览器获取 Cookie 的繁琐流程。
    """
    url = "https://acs.youku.com/h5/mopen.youku.danmu.list/1.0/?jsv=2.6.1&appKey=24679788"
    session.get(url, timeout=10)
    tok = session.cookies.get_dict().get("_m_h5_tk", "")
    if not tok or "_" not in tok:
        raise RuntimeError("未获取到 _m_h5_tk")
    return tok.split("_")[0]


def parse_initial_data(html):
    """从优酷页面提取 window.__INITIAL_DATA__ 的 JSON 对象"""
    marker = "window.__INITIAL_DATA__"
    idx = html.find(marker)
    if idx == -1:
        return None
    brace = html.find("{", idx)
    if brace == -1:
        return None
    depth, in_str, esc = 0, False, False
    for i in range(brace, len(html)):
        ch = html[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(html[brace:i + 1])
                except Exception:
                    return None
    return None


class YoukuFetcher(BaseFetcher):
    """优酷弹幕抓取器（支持单集与全集）

    全集枚举使用优酷开放接口（无需登录）：
        shows/videos.json?client_id=...&show_id=<showId>&page=N&count=50
    showId 从视频页 window.__INITIAL_DATA__.pageMap.extra.showId 取得，
    名称模式下来自 core/search.py 的搜索结果。
    """
    platform = "youku"
    MINUTE_WORKERS = 4     # 并发拉取弹幕分钟的线程上限（同时控制对接口的压力）
    MINUTE_BATCH = 12      # 每批提交的分钟数：保持并发饱满，同时缩小 token 失效时的重试范围
    TOKEN_REFRESH_LIMIT = 2

    def __init__(self, url=None, full_series=False, keyword=None, entry=None,
                 episodes=None):
        super().__init__(url=url, full_series=full_series, keyword=keyword,
                         entry=entry, episodes=episodes)
        self._session = None
        self._page_data_cache = None
        self._youku_token = None
        self._youku_token_expiry = 0.0
        self._worker_sessions = []

    # ---- 基础工具 ----
    def _http(self):
        if self._session is None:
            self._session = requests.Session()
            self._session.headers.update({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                              "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            })
        return self._session

    def _get_token(self, session, force=False):
        """复用 _m_h5_tk token（按 cookie 过期时间刷新），失败时可强制刷新"""
        now = time.time()
        if not force and self._youku_token and now < self._youku_token_expiry:
            return self._youku_token
        if force:
            session.cookies.clear()
        token = get_youku_token(session)
        expiry = now + 1800
        tok_full = session.cookies.get_dict().get("_m_h5_tk", "")
        suffix = tok_full.rsplit("_", 1)[-1] if "_" in tok_full else ""
        if suffix.isdigit():
            ts = int(suffix)
            if ts > 10 ** 12:
                ts /= 1000.0
            if ts > now + 60:
                expiry = ts - 60
        self._youku_token = token
        self._youku_token_expiry = expiry
        return token

    def _new_worker_session(self, base_session):
        """建立独立 Session 并复制 cookie/headers；Session 不跨线程同时使用"""
        worker = requests.Session()
        worker.headers.update(base_session.headers)
        worker.cookies.update(base_session.cookies)
        return worker

    def _worker_sessions_for(self, base_session, count):
        """按需准备 worker Session（跨分集复用连接池），并同步当前主会话 cookie"""
        while len(self._worker_sessions) < count:
            self._worker_sessions.append(self._new_worker_session(base_session))
        workers = self._worker_sessions[:count]
        self._sync_worker_sessions(workers, base_session)
        return workers

    @staticmethod
    def _sync_worker_sessions(workers, base_session):
        for worker in workers:
            worker.cookies.clear()
            worker.cookies.update(base_session.cookies)

    def extract_video_id(self):
        if not getattr(self, "url", None):
            return None
        m = re.search(r'id_(X[\w=]+)\.html', self.url)
        return m.group(1) if m else None

    def gen_guid(self, length=22):
        return ''.join(random.choices(string.ascii_letters + string.digits, k=length))

    def safe_timestamp(self, ts):
        if isinstance(ts, (int, float)):
            return int(ts)
        if isinstance(ts, str) and "-" in ts:
            try:
                return int(mktime(strptime(ts, "%Y-%m-%d %H:%M:%S")))
            except Exception:
                return int(time.time())
        try:
            return int(ts)
        except Exception:
            return int(time.time())

    def get_sign(self, token, t, appkey, data):
        return hashlib.md5(f"{token}&{t}&{appkey}&{data}".encode('utf-8')).hexdigest()

    # ---- 页面信息 ----
    def fetch_page_json(self):
        """缓存整个页面 HTML 和解析出的 __INITIAL_DATA__"""
        if self._page_data_cache is not None:
            return self._page_data_cache
        self._page_data_cache = {}
        try:
            resp = self._http().get(self.url, timeout=15)
            resp.raise_for_status()
            html = resp.text
            self._page_html = html
            self._page_data_cache = {"html": html, "data": parse_initial_data(html) or {}}
        except Exception:
            self._page_data_cache = {"html": "", "data": {}}
        return self._page_data_cache

    def _page_extra(self):
        """返回页面 pageMap.extra（含 showId / videoId / showName 等）"""
        data = (self.fetch_page_json() or {}).get("data") or {}
        try:
            return ((data.get("pageMap") or {}).get("extra") or {})
        except Exception:
            return {}

    def _show_id(self):
        """剧集 showId：名称模式取自搜索结果，链接模式取自页面"""
        if self.entry:
            show_id = (self.entry.get("extra") or {}).get("showId") or self.entry.get("id")
            if show_id:
                return str(show_id)
        if not self.url:
            return None
        return self._page_extra().get("showId")

    def get_video_info(self):
        """自动生成文件名"""
        if self.entry and self.entry.get("title"):
            return {"title": self.entry["title"]}
        if self.keyword and not self.url:
            return {"title": self.keyword}
        if hasattr(self, "video_title") and self.video_title:
            return {"title": self.video_title}

        title = "弹幕"
        extra = self._page_extra()
        show_name = (extra.get("showName") or "").strip()
        video_title = (extra.get("videoTitle") or "").strip()
        if show_name and video_title and video_title != show_name:
            title = f"{show_name} {video_title}"
        elif show_name or video_title:
            title = show_name or video_title
        else:
            html = getattr(self, "_page_html", "")
            m = re.search(r'<meta\s+property="og:title"\s+content="(.*?)"\s*/?>', html)
            if m:
                title = m.group(1)
            else:
                m2 = re.search(r'<title>(.*?)</title>', html)
                if m2:
                    title = m2.group(1)
        self.video_title = title.strip()
        return {"title": self.video_title}

    def get_video_duration(self):
        """解析视频时长（秒）"""
        extra = self._page_extra()
        for key in ("seconds", "duration", "videoDuration"):
            try:
                val = int(extra.get(key) or 0)
                if val > 0:
                    return val
            except Exception:
                pass
        html = getattr(self, "_page_html", "")
        patterns = [
            r'(?:seconds|"seconds")\s*[:=]\s*"(\d+)"',
            r'"duration"\s*:\s*(\d+)',
            r'"videoDuration"\s*:\s*(\d+)',
            r'"time"\s*:\s*"(\d+)"',
        ]
        for pat in patterns:
            m = re.search(pat, html)
            if m:
                try:
                    return int(m.group(1))
                except Exception:
                    continue
        return 60  # 默认 60 秒

    # ---- 全集枚举 ----
    def _openapi(self, url, params):
        params = dict(params)
        params["client_id"] = OPENAPI_CLIENT_ID
        resp = self._http().get(url, params=params, timeout=15)
        resp.raise_for_status()
        text = resp.text.strip()
        if not text:
            raise ValueError("优酷开放接口返回空内容")
        return resp.json()

    def enumerate_episodes(self):
        """枚举优酷剧集（开放接口分页，按 vid 去重）"""
        show_id = self._show_id()
        if not show_id:
            return None

        episodes, seen = [], set()
        page, count = 1, 50
        total = None
        while not self.check_stop():
            try:
                data = self._openapi(OPENAPI_VIDEOS_URL,
                                     {"show_id": show_id, "page": page, "count": count})
            except Exception:
                break
            videos = data.get("videos") or []
            if total is None:
                try:
                    total = int(data.get("total") or 0)
                except Exception:
                    total = 0
            for v in videos:
                vid = v.get("id")
                if not vid or vid in seen:
                    continue
                seen.add(vid)
                seq = str(v.get("seq") or "").strip()
                name = (v.get("title") or "").strip()
                if seq and name:
                    title = name
                    # 优酷的标题常带尾号（「少年歌行 01」），界面已显示集号，去掉重复
                    tail = re.search(r'[ \.\-_]*(\d+)\s*$', title)
                    if tail and tail.group(1).lstrip("0") == seq.lstrip("0"):
                        title = title[:tail.start()].strip() or f"第{seq}集"
                elif name:
                    title = name
                elif seq:
                    title = f"第{seq}集"
                else:
                    title = f"第{len(episodes) + 1}集"
                try:
                    duration = int(float(v.get("duration") or 0))
                except Exception:
                    duration = None
                episodes.append({"vid": vid, "title": title, "duration": duration,
                                 "_seq": seq})
            page += 1
            if not videos:
                break
            if total and len(episodes) >= total:
                break
            if page > 100:  # 防御：最多 5000 集
                break

        if not episodes:
            if total == 0:
                raise ValueError(
                    "优酷没有该剧集的分集数据（多为优酷收录的其他平台内容，"
                    "或已下架/地区限制），换一个候选项试试")
            return None
        # 若大量分集标题只是剧名（「少年歌行」×45），统一改成「第N集」，避免列表全是同一行字
        counts = {}
        for ep in episodes:
            counts[ep["title"]] = counts.get(ep["title"], 0) + 1
        for pos, ep in enumerate(episodes, 1):
            if counts.get(ep["title"], 0) > 3:
                ep["title"] = f"第{pos}集"
        for ep in episodes:
            ep.pop("_seq", None)
        if self.entry and self.entry.get("title"):
            self.series_title = self.entry["title"]
        elif self.keyword and not self.url:
            self.series_title = self.keyword
        else:
            extra = self._page_extra()
            self.series_title = (extra.get("showName") or self.series_title).strip()
        return episodes

    # ---- 单集弹幕 ----
    def _request_danmu_json(self, session, token, vid, guid, minute, app_key, salt):
        """请求某一分钟的弹幕原始 JSON（jsonp 包裹时先剥离外层）"""
        ctime = int(time.time() * 1000)
        data_dict = {"ctime": ctime, "ctype": 10004, "cver": "v1.0", "guid": guid, "mat": minute,
                     "mcount": 1, "pid": 0, "sver": "3.1.0", "type": 1, "vid": vid}
        msg_base64 = base64.b64encode(json.dumps(data_dict, separators=(',', ':')).encode()).decode()
        sign_msg = hashlib.md5((msg_base64 + salt).encode()).hexdigest()
        post_data = {**data_dict, "msg": msg_base64, "sign": sign_msg}
        post_data_json = json.dumps(post_data, separators=(',', ':'))
        sign = self.get_sign(token, ctime, app_key, post_data_json)
        params = {"jsv": "2.6.1", "appKey": app_key, "t": ctime, "sign": sign,
                  "api": "mopen.youku.danmu.list", "v": "1.0", "type": "originaljson",
                  "timeout": "20000", "dataType": "jsonp"}
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        try:
            resp = session.post("https://acs.youku.com/h5/mopen.youku.danmu.list/1.0/",
                                params=params, data={"data": post_data_json}, headers=headers,
                                timeout=10)
        except Exception as e:
            raise RuntimeError(f"优酷弹幕请求失败: {e}")

        text = resp.text
        if not text.strip().startswith("{"):
            m = re.match(r'^[^(]*\((.*)\)[^)]*$', text, re.S)
            if m:
                text = m.group(1)
        try:
            return json.loads(text)
        except Exception as e:
            raise RuntimeError(f"优酷弹幕解析错误: {e}")

    @staticmethod
    def _ret_text(resp_json):
        ret = (resp_json or {}).get("ret")
        return " ".join(str(x) for x in ret) if isinstance(ret, list) else str(ret or "")

    def _parse_danmu_items(self, items):
        """把接口返回的弹幕条目转成统一字段；纯函数，可在工作线程执行"""
        parsed = []
        for item in items:
            props = {}
            try:
                p_str = item.get("propertis", "{}")
                props = json.loads(p_str) if isinstance(p_str, str) else (p_str or {})
                if not isinstance(props, dict):
                    props = {}
            except Exception:
                props = {}
            try:
                val = props.get("pos", 1)
                mode = int(val) if not isinstance(val, str) else int(val.strip('"').strip("'"))
                mode = {3: 1, 4: 5}.get(mode, 4)
            except Exception:
                mode = 1
            try:
                val = props.get("size", 25)
                font_size = int(val) if not isinstance(val, str) else int(val.strip('"').strip("'"))
                font_size = {1: 25, 2: 30, 4: 36, 0: 20, 3: 18}.get(font_size, 25)
            except Exception:
                font_size = 25
            ts = item.get("createtime", "")
            timestamp = self.safe_timestamp(ts) if ts else int(time.time())
            try:
                val = props.get("color", 16777215)
                color = int(val) if not isinstance(val, str) else int(val.strip('"').strip("'"))
            except Exception:
                color = 16777215
            try:
                playat = float(item.get("playat", 0))
            except Exception:
                playat = 0.0
            content = str(item.get("content", "") or "")
            parsed.append({"time_offset": playat, "mode": mode, "font_size": font_size,
                           "color": color, "timestamp": timestamp, "content": content})
        return parsed

    def _fetch_minute(self, session, token, vid, guid, minute, app_key, salt):
        """抓取并解析一分钟弹幕，返回 (items, token_error, ret_text)"""
        resp_json = self._request_danmu_json(session, token, vid, guid, minute,
                                             app_key, salt)
        ret_text = self._ret_text(resp_json)
        ret_upper = ret_text.upper()
        if "TOKEN" in ret_upper or "ILLEGAL_ACCESS" in ret_upper:
            # token 过期，或 token 与 cookie 会话不匹配；交给上层刷新后重试
            return None, True, ret_text
        if "FAIL" in ret_upper:
            raise RuntimeError(f"优酷弹幕接口返回错误: {ret_text}")

        result_str = ((resp_json or {}).get("data") or {}).get("result", "")
        items = []
        if result_str:
            try:
                items = json.loads(result_str).get("data", {}).get("result", [])
            except Exception:
                items = []
        if not isinstance(items, list):
            items = [items]
        return self._parse_danmu_items(items), False, ret_text

    def _fetch_episode(self, ep):
        """下载单集弹幕（ep 需含 vid，可选 duration 秒）

        按分钟分段，默认最多 4 路并发。每个 worker 持有独立 Session，cookie
        从主会话复制、由队列保证同一 Session 不会被多个线程同时使用；连接池
        跨分钟与跨分集复用。结果按分钟号写回并在最后顺序合并，与逐分钟串行
        拉取内容/顺序一致。token 失效时等当前批次结束后刷新并优先重试失败
        分钟；停止时取消未开始任务，保留已拿到的分钟数据。
        """
        vid = ep.get("vid")
        if not vid:
            raise ValueError("无法提取优酷视频ID")

        app_key = '24679788'
        salt = "MkmC9SoIw6xCkSKHhJ7b5D2r51kBiREr"

        duration = ep.get("duration")
        if not duration:
            if self.url:
                self.fetch_page_json()
                duration = self.get_video_duration()
            else:
                duration = 60
        duration_minutes = max(1, int(duration // 60) + 1)

        session = self._http()
        token = self._get_token(session)
        guid = self.gen_guid()

        def emit_progress(done):
            if not self.full_series:
                try:
                    self.progress.emit(min(100, int(done / duration_minutes * 100)))
                except Exception:
                    pass

        workers_n = max(1, min(self.MINUTE_WORKERS, duration_minutes))
        if workers_n == 1:
            # 只有一分钟（或显式关闭并发）时顺序请求即可，不创建线程池
            danmu = []
            for minute in range(duration_minutes):
                if self.check_stop():
                    break
                token_error = False
                items = []
                ret_text = ""
                for attempt in range(2):
                    items, token_error, ret_text = self._fetch_minute(
                        session, token, vid, guid, minute, app_key, salt)
                    if not token_error:
                        break
                    if attempt == 0:
                        token = self._get_token(session, force=True)
                if token_error:
                    raise RuntimeError(f"优酷弹幕接口返回错误: {ret_text}")
                if items:
                    danmu.extend(items)
                emit_progress(minute + 1)
            return danmu

        worker_sessions = self._worker_sessions_for(session, workers_n)
        session_pool = queue.Queue()
        for worker in worker_sessions:
            session_pool.put(worker)

        def fetch_task(minute, current_token):
            worker = session_pool.get()
            try:
                return minute, self._fetch_minute(
                    worker, current_token, vid, guid, minute, app_key, salt)
            finally:
                session_pool.put(worker)

        results_by_minute = [None] * duration_minutes
        pending = list(range(duration_minutes))
        completed = 0
        refreshes = 0
        last_token_ret = ""
        futures = []
        executor = ThreadPoolExecutor(max_workers=workers_n,
                                      thread_name_prefix="youku-danmu")
        try:
            while pending and not self.check_stop():
                batch_limit = self.MINUTE_BATCH or workers_n * 3
                batch = pending[:min(len(pending), batch_limit)]
                pending = pending[len(batch):]
                futures = [executor.submit(fetch_task, minute, token) for minute in batch]
                token_errors = []
                hard_error = None
                for future in as_completed(futures):
                    if self.check_stop():
                        for future_item in futures:
                            future_item.cancel()
                        break
                    try:
                        minute, (items, is_token_error, ret_text) = future.result()
                    except Exception as exc:
                        hard_error = hard_error or exc
                        for future_item in futures:
                            future_item.cancel()
                        continue
                    if is_token_error:
                        token_errors.append(minute)
                        last_token_ret = ret_text
                        continue
                    results_by_minute[minute] = items
                    completed += 1
                    emit_progress(completed)

                if self.check_stop():
                    break
                if hard_error is not None:
                    raise hard_error
                if token_errors:
                    if refreshes >= self.TOKEN_REFRESH_LIMIT:
                        raise RuntimeError(f"优酷弹幕接口返回错误: {last_token_ret}")
                    refreshes += 1
                    token = self._get_token(session, force=True)
                    self._sync_worker_sessions(worker_sessions, session)
                    # 失效的分钟优先重试，尚未提交的分钟排在其后
                    pending = sorted(token_errors) + pending
        finally:
            for future_item in futures:
                future_item.cancel()
            executor.shutdown(wait=True, cancel_futures=True)

        danmu = []
        for minute in range(duration_minutes):
            chunk = results_by_minute[minute]
            if chunk:
                danmu.extend(chunk)
        return danmu

    def _run_single(self):
        """单集弹幕下载（链接模式取 URL 里的 vid；名称模式取枚举到的第一集）"""
        try:
            vid = self.extract_video_id()
            duration = None
            if not vid and (self.keyword or self.entry):
                if not self.resolve_entry():
                    self.error.emit(f"未找到「{self.keyword}」对应的优酷剧集")
                    return
                episodes = self.enumerate_episodes()
                if not episodes:
                    self.error.emit("未能获取该剧集的分集列表")
                    return
                first = episodes[0]
                vid = first.get("vid")
                duration = first.get("duration")
                self.series_title = first.get("title") or self.series_title
            if not vid:
                self.error.emit("无法提取优酷视频ID")
                return
            danmu = self._fetch_episode({"vid": vid, "duration": duration})
            try:
                self.progress.emit(100)
            except Exception:
                pass
            self.finished.emit(danmu, self.running)
        except Exception as e:
            self.error.emit(f"优酷弹幕抓取失败: {e}")
