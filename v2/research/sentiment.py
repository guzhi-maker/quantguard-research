"""基于可追溯文本证据的研判指示变量：两次调用、只入库 0/1。

流程（与需求一致）：

1. 第一次调用：把公开资讯、公告、最新行情与财务摘要交给大模型，
   生成一份要点式研究报告（事实 + 判断依据，不做投资建议）。
2. 第二次调用：把这份报告单独交给大模型，只做 positive / negative / neutral
   三分类，temperature=0，只返回 JSON。界面分别显示为“有利证据占优 /
   证据不明确 / 风险证据占优”。

为什么不存 0-100 分：同一份报告让模型打分会在 60/70 之间抖动，
连续值噪声会直接污染训练目标；二元判定在 temperature=0 下重复性高得多，
而且可以直接作为 0/1 示性变量进模型、作为偏置项进最终得分。

纪律：
- 每个记录都落盘（报告 + 判定 + 事实快照 + 时间戳），可审计、可复现；
- 只在有可用研判记录时加偏置，缺失时按证据不明确（0 偏置）处理；
- 历史回测不能倒填：研判记录只能在生成日之后使用，模块按 as_of 严格截断。
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

from config.settings import DATA_DIR

VERDICTS = ("positive", "negative", "neutral")
INDICATOR = {"positive": 1, "negative": 0, "neutral": 0}
MIN_CONFIDENCE = 0.5
POSITIVE_FEATURE = "llm_positive"
NEGATIVE_FEATURE = "llm_negative"
SENTIMENT_FEATURES = (POSITIVE_FEATURE, NEGATIVE_FEATURE)

REPORT_SYSTEM = (
    "你是 A 股基本面与事件研究员。只依据用户给出的事实材料撰写研究要点，"
    "不得编造未提供的数字、公告或新闻；材料不足时明确写“材料不足”。"
    "每条要点标明证据来源（行情、财务、公告或新闻）；若只有行情数据，"
    "不得据此推断经营改善、订单增长或事件影响。输出 4-6 条要点："
    "1) 经营与财务变化 2) 近期事件 3) 风险点 4) 需要跟踪的变量。"
    "不要给出评级、目标价或买卖建议。"
)

VERDICT_SYSTEM = (
    "你是可复核的文本证据分类器，不做情感或措辞判断。只使用报告中写明来源的"
    "事实，并输出严格 JSON："
    '{"verdict":"positive|negative|neutral","confidence":0.0-1.0,'
    '"reason":"不超过40字，列明证据类别"}。'
    "固定规则：positive 至少有两类独立的有利证据（经营或财务改善、订单或合同、"
    "分红回购、直接相关且明确正面的政策），且没有同等或更强的风险证据；"
    "negative 至少有两类独立的风险证据（经营或财务恶化、诉讼处罚、减持、"
    "直接相关且明确负面的政策），且没有同等或更强的有利证据；"
    "其余为 neutral。股价涨跌、波动率和回撤只有在报告中与已说明事件建立因果关系时"
    "才能计入；不能仅凭价格走势推断经营或事件方向。材料不足或证据相抵时必须输出"
    "neutral。不要输出 JSON 以外的任何文字。"
)


def _load_dotenv() -> None:
    path = Path(__file__).resolve().parents[2] / ".env"
    if not path.exists():
        return
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())
    except OSError:
        pass


@dataclass
class SentimentRecord:
    as_of: str
    symbol: str
    name: str
    verdict: str
    indicator: int
    confidence: float
    reason: str
    report: str
    facts_digest: str
    model: str
    generated_at: str
    report_tokens: int = 0
    verdict_raw: str = ""
    errors: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


class ChatClient:
    """轻量 DeepSeek 客户端：不带 tool、temperature 固定 0、失败重试。"""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        proxy: str | None = None,
        timeout: int = 90,
        retries: int = 3,
    ):
        _load_dotenv()
        self.api_key = str(api_key or os.getenv("DEEPSEEK_API_KEY") or "").strip()
        self.base_url = str(
            base_url or os.getenv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com"
        ).rstrip("/")
        self.model = str(model or os.getenv("DEEPSEEK_MODEL") or "deepseek-chat")
        self.proxy = str(proxy or os.getenv("DEEPSEEK_PROXY") or "").strip()
        self.timeout = int(timeout)
        self.retries = max(1, int(retries))

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    @property
    def endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return f"{self.base_url}/chat/completions"

    def complete(self, system: str, user: str, max_tokens: int = 800, temperature: float = 0.0) -> str:
        if not self.available:
            raise RuntimeError("未配置 DEEPSEEK_API_KEY")
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": float(temperature),
            "max_tokens": int(max_tokens),
            "stream": False,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        last_error: Exception | None = None
        for attempt in range(self.retries):
            try:
                request = urllib.request.Request(
                    self.endpoint,
                    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    headers=headers,
                    method="POST",
                )
                opener = urllib.request.build_opener()
                if self.proxy:
                    opener = urllib.request.build_opener(
                        urllib.request.ProxyHandler({"http": self.proxy, "https": self.proxy})
                    )
                with opener.open(request, timeout=self.timeout) as response:
                    body = response.read().decode("utf-8")
                parsed = json.loads(body)
                choices = parsed.get("choices") or []
                if not choices:
                    raise RuntimeError(f"DeepSeek 未返回结果: {body[:300]}")
                return str(choices[0]["message"]["content"] or "").strip()
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError) as exc:
                last_error = exc
                time.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"DeepSeek 调用失败: {last_error}")


def sentiment_dir(run_id: str, derived_dir: Path | None = None) -> Path:
    root = Path(derived_dir) if derived_dir else DATA_DIR / "derived"
    return root / run_id / "sentiment"


def sentiment_path(run_id: str, derived_dir: Path | None = None) -> Path:
    return sentiment_dir(run_id, derived_dir) / "llm_sentiment.parquet"


def load(run_id: str, derived_dir: Path | None = None) -> pd.DataFrame:
    path = sentiment_path(run_id, derived_dir)
    if not path.exists():
        return pd.DataFrame()
    try:
        frame = pd.read_parquet(path)
    except Exception:  # noqa: BLE001
        return pd.DataFrame()
    if frame.empty:
        return frame
    frame["symbol"] = frame["symbol"].astype(str).str.zfill(6)
    frame["as_of"] = pd.to_datetime(frame["as_of"], errors="coerce")
    return frame.dropna(subset=["as_of"])


def load_latest(run_id: str, as_of, derived_dir: Path | None = None) -> pd.DataFrame:
    """取每只股票在 as_of 之前（含当日）最近的一条研判记录。"""
    frame = load(run_id, derived_dir)
    if frame.empty:
        return frame
    cutoff = pd.Timestamp(as_of)
    frame = frame[frame["as_of"] <= cutoff]
    if frame.empty:
        return frame
    frame = frame.sort_values(["symbol", "as_of"])
    latest = frame.groupby("symbol", as_index=False).last()
    return latest.set_index("symbol")


def _confidence_membership(frame: pd.DataFrame) -> pd.DataFrame:
    verdict = frame["verdict"].fillna("neutral").astype(str).str.lower()
    confidence = pd.to_numeric(frame["confidence"], errors="coerce").fillna(0.0)
    reliable = confidence >= MIN_CONFIDENCE
    return pd.DataFrame(
        {
            POSITIVE_FEATURE: ((verdict == "positive") & reliable).astype(float),
            NEGATIVE_FEATURE: ((verdict == "negative") & reliable).astype(float),
        },
        index=frame.index,
    )


def indicator_matrices(
    run_id: str,
    dates: pd.DatetimeIndex,
    symbols: pd.Index,
    derived_dir: Path | None = None,
    missing: float = 0.0,
) -> dict[str, pd.DataFrame]:
    """生成严格按 as_of 截断的有利/风险证据 0/1 宽表。

    规则：
    - positive 且置信度达标记 1；negative / neutral / 未覆盖记 0；
    - negative 与 positive 对称编码，neutral / 未覆盖时两列均为 0；
    - 某条记录只从生成日当天起生效，向后延续到下一次更新；
    - 生成日之前全部填 0，绝不把未来报告回填到历史。
    """
    index = pd.DatetimeIndex(pd.to_datetime(dates)).sort_values().unique()
    columns = pd.Index([str(symbol).zfill(6) for symbol in symbols]).unique()
    empty = pd.DataFrame(index=index, columns=columns, dtype=float).fillna(float(missing))
    frame = load(run_id, derived_dir)
    if frame.empty or len(index) == 0 or len(columns) == 0:
        return {feature: empty.copy() for feature in SENTIMENT_FEATURES}
    frame = frame[frame["symbol"].isin(columns)].copy()
    if frame.empty:
        return {feature: empty.copy() for feature in SENTIMENT_FEATURES}
    membership = _confidence_membership(frame)
    output = {}
    for feature in SENTIMENT_FEATURES:
        wide = frame.assign(**{feature: membership[feature]}).pivot_table(
            index="as_of",
            columns="symbol",
            values=feature,
            aggfunc="last",
        ).sort_index()
        all_dates = wide.index.union(index).sort_values()
        aligned = wide.reindex(index=all_dates, columns=columns).ffill()
        output[feature] = aligned.reindex(index=index, columns=columns).fillna(float(missing))
    return output


def indicator_matrix(
    run_id: str,
    dates: pd.DatetimeIndex,
    symbols: pd.Index,
    derived_dir: Path | None = None,
    missing: float = 0.0,
    feature: str = POSITIVE_FEATURE,
) -> pd.DataFrame:
    """兼容接口：默认返回有利证据指示变量宽表。

    风险证据变量请使用 indicator_matrices()，或传 feature=NEGATIVE_FEATURE。
    """
    matrices = indicator_matrices(
        run_id, dates, symbols, derived_dir=derived_dir, missing=missing
    )
    return matrices[feature]



def coverage_stats(
    run_id: str,
    dates: pd.DatetimeIndex,
    symbols: pd.Index,
    derived_dir: Path | None = None,
) -> dict:
    """研判记录与特征覆盖统计，供数据质量和页面展示。"""
    frame = load(run_id, derived_dir)
    stats = {
        "records": int(len(frame)),
        "symbols": 0,
        "dates": 0,
        "start": None,
        "end": None,
        "verdicts": {},
        "features": list(SENTIMENT_FEATURES),
        "feature_coverage": 0.0,
        "positive_rate": 0.0,
        "negative_rate": 0.0,
        "positive_samples": 0,
        "negative_samples": 0,
        "material_insufficient_records": 0,
    }
    if frame.empty:
        return stats
    matrices = indicator_matrices(
        run_id, dates, symbols, derived_dir=derived_dir, missing=0.0
    )
    positive = matrices[POSITIVE_FEATURE] > 0
    negative = matrices[NEGATIVE_FEATURE] > 0
    classified = positive | negative
    reports = frame["report"].fillna("").astype(str)
    material_insufficient = int(reports.str.contains("材料不足", regex=False).sum())
    stats.update(
        {
            "symbols": int(frame["symbol"].nunique()),
            "dates": int(frame["as_of"].nunique()),
            "start": str(pd.Timestamp(frame["as_of"].min()).date()),
            "end": str(pd.Timestamp(frame["as_of"].max()).date()),
            "verdicts": {
                str(key): int(value)
                for key, value in frame["verdict"].value_counts().items()
            },
            "feature_coverage": round(float(classified.to_numpy().mean()), 6),
            "positive_rate": round(float(positive.to_numpy().mean()), 6),
            "negative_rate": round(float(negative.to_numpy().mean()), 6),
            "positive_samples": int(positive.to_numpy().sum()),
            "negative_samples": int(negative.to_numpy().sum()),
            "material_insufficient_records": material_insufficient,
        }
    )
    return stats


def bias_series(
    latest: pd.DataFrame,
    index: pd.Index,
    bias: float,
) -> tuple[pd.Series, pd.Series]:
    """按三分类生成最终得分偏置：有利 +bias，风险 -bias，不明确/缺失 0。"""
    output = pd.Series(0.0, index=index, dtype=float)
    covered = pd.Series(False, index=index, dtype=bool)
    if latest is None or latest.empty:
        return output, covered
    frame = latest.reindex(index)
    verdict = frame.get("verdict", pd.Series(index=index, dtype=object)).fillna("neutral").astype(str).str.lower()
    confidence = pd.to_numeric(
        frame.get("confidence", pd.Series(index=index, dtype=float)), errors="coerce"
    ).fillna(0.0)
    covered = frame["verdict"].notna()
    reliable = covered & (confidence >= MIN_CONFIDENCE)
    output.loc[reliable & (verdict == "positive")] = float(bias)
    output.loc[reliable & (verdict == "negative")] = -float(bias)
    return output, covered


def _digest(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def build_facts(
    symbol: str,
    name: str,
    quote: dict | None = None,
    intelligence: dict | None = None,
    fundamentals: dict | None = None,
    as_of=None,
) -> str:
    """把行情、公告、新闻压成给大模型看的事实材料（不含任何模型推测）。"""
    cutoff = pd.Timestamp(as_of).date() if as_of is not None else datetime.now().date()
    def usable(item: dict, keys: tuple[str, ...]) -> tuple[bool, str]:
        raw = next((item.get(key) for key in keys if item.get(key)), "")
        value = str(raw or "").strip()
        if not value:
            return False, value
        stamp = pd.to_datetime(value, errors="coerce")
        if pd.isna(stamp) or pd.Timestamp(stamp).date() > cutoff:
            return False, value
        return True, value

    lines = [f"股票：{name}（{symbol}）", f"数据截至：{cutoff}"]
    if quote:
        parts = [f"{key}={value}" for key, value in quote.items() if value is not None]
        if parts:
            lines.append("行情：" + "，".join(parts))
    if fundamentals:
        parts = [f"{key}={value}" for key, value in fundamentals.items() if value is not None]
        if parts:
            lines.append("财务：" + "，".join(parts))
    news = (intelligence or {}).get("news") or []
    if news:
        lines.append("近期新闻：")
        for item in news[:8]:
            title = str(item.get("title") or "").strip()
            visible, when = usable(item, ("published_at", "time"))
            if title and visible:
                lines.append(f"- {when} {title}")
    announcements = (intelligence or {}).get("announcements") or []
    if announcements:
        lines.append("近期公告：")
        for item in announcements[:6]:
            title = str(item.get("title") or "").strip()
            visible, when = usable(item, ("date", "published_at"))
            if title and visible:
                lines.append(f"- {when} {title}")
    if len(lines) <= 3:
        lines.append("材料不足：未取到可用的新闻或公告。")
    return "\n".join(lines)


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("判定结果不是 JSON")
    return json.loads(cleaned[start : end + 1])


def classify(client: ChatClient, report: str) -> dict:
    """第二次调用：只喂报告，输出三分类。"""
    raw = client.complete(VERDICT_SYSTEM, report[:6000], max_tokens=200, temperature=0.0)
    try:
        parsed = _extract_json(raw)
    except Exception:  # noqa: BLE001
        lowered = raw.lower()
        verdict = next((item for item in VERDICTS if item in lowered), "neutral")
        return {"verdict": verdict, "confidence": 0.0, "reason": "解析失败", "raw": raw}
    verdict = str(parsed.get("verdict") or "").strip().lower()
    if verdict not in VERDICTS:
        verdict = "neutral"
    try:
        confidence = float(parsed.get("confidence") or 0.0)
    except (TypeError, ValueError):
        confidence = 0.0
    return {
        "verdict": verdict,
        "confidence": max(0.0, min(1.0, confidence)),
        "reason": str(parsed.get("reason") or "")[:120],
        "raw": raw,
    }


def collect_one(
    client: ChatClient,
    symbol: str,
    name: str,
    as_of: str,
    facts: str,
    model: str | None = None,
) -> SentimentRecord:
    """单只股票：第一次调用写报告，第二次调用做二元/三分类判定。"""
    errors: list[str] = []
    report = ""
    try:
        report = client.complete(REPORT_SYSTEM, facts, max_tokens=700, temperature=0.0)
    except Exception as exc:  # noqa: BLE001
        errors.append(f"report:{exc}")
    verdict = {"verdict": "neutral", "confidence": 0.0, "reason": "", "raw": ""}
    if report:
        try:
            verdict = classify(client, report)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"verdict:{exc}")
    label = verdict["verdict"]
    return SentimentRecord(
        as_of=str(pd.Timestamp(as_of).date()),
        symbol=str(symbol).zfill(6),
        name=str(name),
        verdict=label,
        indicator=int(INDICATOR[label]) if verdict["confidence"] >= MIN_CONFIDENCE else 0,
        confidence=round(float(verdict["confidence"]), 3),
        reason=str(verdict.get("reason") or ""),
        report=report,
        facts_digest=_digest(facts),
        model=str(model or client.model),
        generated_at=datetime.now().isoformat(timespec="seconds"),
        report_tokens=len(report),
        verdict_raw=str(verdict.get("raw") or "")[:400],
        errors=errors,
    )


def save(records: list[SentimentRecord], run_id: str, derived_dir: Path | None = None) -> Path:
    """按 (as_of, symbol) 去重合并后落盘。"""
    path = sentiment_path(run_id, derived_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = pd.DataFrame([record.as_dict() for record in records])
    if new.empty:
        return path
    new["as_of"] = pd.to_datetime(new["as_of"], errors="coerce")
    old = pd.DataFrame()
    if path.exists():
        try:
            old = pd.read_parquet(path)
            old["as_of"] = pd.to_datetime(old["as_of"], errors="coerce")
        except Exception:  # noqa: BLE001
            old = pd.DataFrame()
    merged = pd.concat([old, new], ignore_index=True) if not old.empty else new
    merged = merged.drop_duplicates(subset=["as_of", "symbol"], keep="last")
    merged = merged.sort_values(["as_of", "symbol"])
    merged.to_parquet(path, index=False)
    return path


def collect_batch(
    run_id: str,
    rows: list[dict],
    as_of,
    client: ChatClient | None = None,
    workers: int = 4,
    derived_dir: Path | None = None,
    progress=None,
) -> pd.DataFrame:
    """并发收集：rows 需包含 symbol/name/facts。"""
    client = client or ChatClient()
    if not client.available:
        raise RuntimeError("未配置 DEEPSEEK_API_KEY，无法调用大模型")
    records: list[SentimentRecord] = []
    lock = threading.Lock()
    total = max(1, len(rows))
    with ThreadPoolExecutor(max_workers=max(1, int(workers))) as pool:
        futures = {
            pool.submit(
                collect_one,
                client,
                row["symbol"],
                row.get("name") or row["symbol"],
                as_of,
                row["facts"],
            ): row["symbol"]
            for row in rows
        }
        for done, future in enumerate(as_completed(futures), start=1):
            symbol = futures[future]
            try:
                record = future.result()
            except Exception as exc:  # noqa: BLE001
                record = SentimentRecord(
                    as_of=str(pd.Timestamp(as_of).date()),
                    symbol=str(symbol).zfill(6),
                    name=str(symbol),
                    verdict="neutral",
                    indicator=0,
                    confidence=0.0,
                    reason="collect_failed",
                    report="",
                    facts_digest="",
                    model=client.model,
                    generated_at=datetime.now().isoformat(timespec="seconds"),
                    errors=[str(exc)],
                )
            with lock:
                records.append(record)
            if progress is not None:
                try:
                    progress(done, total, record)
                except Exception:  # noqa: BLE001
                    pass
    save(records, run_id, derived_dir)
    return pd.DataFrame([record.as_dict() for record in records])
