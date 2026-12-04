"""风格中性化：把预测分数对 Beta / 对数市值 / 行业做截面回归，取残差。

模型输出的分数常混着风格暴露：高 Beta、小市值、某一行业扎堆都能在
短样本里制造高 IC，却在下一次风格切换时集体回撤。这里在"模型之后、
选股之前"做一次截面剥离，只保留风格解释不了的那部分排序。

纪律：
- 只用当日收盘可见的 Beta 与市值，不使用未来数据；
- 观测太少或不含行业哑变量时自动降级，避免把回归噪声当成 alpha；
- 残差重新缩放到与原分数同均值、同标准差，保持后续优化器的量纲假设。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MIN_STYLE_OBS = 30
WINSORIZE = 3.0


def _clean_style(row: pd.Series | None, index: pd.Index) -> np.ndarray | None:
    if row is None:
        return None
    values = pd.Series(row).reindex(index).astype(float)
    if values.notna().sum() < max(3, int(0.5 * len(index))):
        return None
    fill = float(values.median()) if values.notna().any() else 0.0
    values = values.fillna(fill)
    std = float(values.std(ddof=0))
    if not np.isfinite(std) or std <= 0:
        return None
    return ((values - float(values.mean())) / std).to_numpy(dtype=float)


def residualize(
    values: pd.Series,
    beta: pd.Series | None = None,
    size: pd.Series | None = None,
    industry: pd.Series | None = None,
    min_obs: int = MIN_STYLE_OBS,
    winsorize: float = WINSORIZE,
) -> pd.Series:
    """对单个截面做风格回归，返回与原分数同量纲的残差。"""
    series = pd.Series(values, dtype=float)
    valid = series.dropna()
    threshold = max(8, int(min_obs))
    if len(valid) < threshold:
        return series

    index = valid.index
    columns = [np.ones(len(index))]
    names = ["const"]
    beta_vector = _clean_style(beta, index)
    if beta_vector is not None:
        columns.append(beta_vector)
        names.append("beta")
    size_vector = _clean_style(size, index)
    if size_vector is not None:
        columns.append(size_vector)
        names.append("size")

    industry_columns = None
    if industry is not None:
        groups = pd.Series(industry).reindex(index).astype(str).fillna("未分类")
        dummies = pd.get_dummies(groups)
        if dummies.shape[1] > 1 and dummies.shape[1] + len(columns) < len(index):
            industry_columns = dummies.iloc[:, 1:].to_numpy(dtype=float)

    if industry_columns is not None:
        design = np.column_stack([*columns, industry_columns])
    else:
        design = np.column_stack(columns)
    if design.shape[1] >= len(index):
        return series

    target = valid.to_numpy(dtype=float)
    try:
        coef, *_ = np.linalg.lstsq(design, target, rcond=None)
    except np.linalg.LinAlgError:
        return series
    residual = pd.Series(target - design @ coef, index=index)

    mean = float(valid.mean())
    std = float(valid.std(ddof=0))
    if not np.isfinite(std) or std <= 0:
        return series
    r_mean = float(residual.mean())
    r_std = float(residual.std(ddof=0))
    if not np.isfinite(r_std) or r_std <= 0:
        return pd.Series(mean, index=series.index)
    clipped = residual.clip(r_mean - winsorize * r_std, r_mean + winsorize * r_std)
    scaled = (clipped - r_mean) / r_std * std + mean
    return scaled.reindex(series.index)


def neutralize_predictions(
    frame: pd.DataFrame,
    beta: pd.DataFrame | None = None,
    size: pd.DataFrame | None = None,
    industry: pd.Series | None = None,
    column: str = "P50",
    min_obs: int = MIN_STYLE_OBS,
) -> pd.DataFrame:
    """逐日对预测分数做风格中性化，返回新表（不修改入参）。"""
    if frame.empty or column not in frame.columns:
        return frame.copy()
    if beta is None and size is None and industry is None:
        return frame.copy()

    output = frame.copy()
    adjusted = output[column].astype(float).copy()
    for date, group in output.groupby("date", sort=True):
        index = group.index
        series = pd.Series(
            group[column].to_numpy(dtype=float),
            index=group["symbol"].astype(str).to_numpy(),
        )
        beta_row = None
        if beta is not None:
            stamp = pd.Timestamp(date)
            if stamp in beta.index:
                beta_row = beta.loc[stamp]
        size_row = None
        if size is not None:
            stamp = pd.Timestamp(date)
            if stamp in size.index:
                size_row = size.loc[stamp]
        residual = residualize(
            series, beta=beta_row, size=size_row, industry=industry, min_obs=min_obs
        )
        adjusted.loc[index] = residual.reindex(series.index).to_numpy()
    output[column] = adjusted
    return output


def style_exposure(
    weights: pd.Series,
    beta: pd.Series | None,
    size: pd.Series | None,
    universe_beta: pd.Series | None = None,
    universe_size: pd.Series | None = None,
) -> dict:
    """组合与全池的风格对比，用于回答"收益是不是靠风格暴露赚的"。"""
    output: dict = {}
    if beta is not None and len(weights):
        aligned = pd.Series(beta).reindex(weights.index).astype(float)
        mask = aligned.notna()
        if mask.any():
            output["beta_weighted"] = round(
                float((weights[mask] * aligned[mask]).sum() / weights[mask].sum()), 3
            )
            output["beta_max"] = round(float(aligned.max()), 3)
        if universe_beta is not None:
            pool = pd.Series(universe_beta).dropna()
            if len(pool):
                output["beta_universe_median"] = round(float(pool.median()), 3)
    if size is not None and len(weights):
        aligned = pd.Series(size).reindex(weights.index).astype(float)
        mask = aligned.notna()
        if mask.any():
            output["ln_size_weighted"] = round(
                float((weights[mask] * aligned[mask]).sum() / weights[mask].sum()), 3
            )
        if universe_size is not None:
            pool = pd.Series(universe_size).dropna()
            if len(pool):
                output["ln_size_universe_median"] = round(float(pool.median()), 3)
    return output
