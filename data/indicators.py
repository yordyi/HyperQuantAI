"""
技术指标计算
包含常用技术指标的计算函数
"""

import logging
from typing import Dict, List, Tuple, Optional, Union
import pandas as pd
import numpy as np
from dataclasses import dataclass


# ==================== 数据类 ====================

@dataclass
class MACDResult:
    """MACD指标结果"""
    macd: pd.Series          # MACD线
    signal: pd.Series        # 信号线
    histogram: pd.Series     # 柱状图


@dataclass
class BollingerBandsResult:
    """布林带结果"""
    upper: pd.Series         # 上轨
    middle: pd.Series        # 中轨
    lower: pd.Series         # 下轨


@dataclass
class MovingAveragesResult:
    """移动平均线结果"""
    sma: Dict[int, pd.Series]    # 简单移动平均
    ema: Dict[int, pd.Series]    # 指数移动平均


@dataclass
class VolumeIndicatorsResult:
    """成交量指标结果"""
    obv: pd.Series           # 能量潮
    vwap: pd.Series          # 成交量加权平均价
    volume_sma: pd.Series    # 成交量移动平均


# ==================== RSI指标 ====================

def calculate_rsi(
    prices: Union[pd.Series, pd.DataFrame],
    period: int = 14,
    price_column: str = 'close'
) -> pd.Series:
    """
    计算相对强弱指标（RSI）

    Args:
        prices: 价格序列或DataFrame
        period: 计算周期（默认14）
        price_column: 价格列名（当传入DataFrame时）

    Returns:
        RSI值序列（0-100）
    """
    try:
        # 提取价格序列
        if isinstance(prices, pd.DataFrame):
            price_series = prices[price_column]
        else:
            price_series = prices

        # 计算价格变化
        delta = price_series.diff()

        # 分离涨跌
        gains = delta.where(delta > 0, 0)
        losses = -delta.where(delta < 0, 0)

        # 计算平均涨跌
        avg_gains = gains.rolling(window=period, min_periods=period).mean()
        avg_losses = losses.rolling(window=period, min_periods=period).mean()

        # 计算相对强度
        rs = avg_gains / avg_losses

        # 计算RSI
        rsi = 100 - (100 / (1 + rs))

        return rsi

    except Exception as e:
        logging.error(f"计算RSI失败: {e}")
        return pd.Series()


# ==================== MACD指标 ====================

def calculate_macd(
    prices: Union[pd.Series, pd.DataFrame],
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
    price_column: str = 'close'
) -> MACDResult:
    """
    计算MACD指标

    Args:
        prices: 价格序列或DataFrame
        fast_period: 快线周期（默认12）
        slow_period: 慢线周期（默认26）
        signal_period: 信号线周期（默认9）
        price_column: 价格列名

    Returns:
        MACDResult对象
    """
    try:
        # 提取价格序列
        if isinstance(prices, pd.DataFrame):
            price_series = prices[price_column]
        else:
            price_series = prices

        # 计算EMA
        ema_fast = price_series.ewm(span=fast_period, adjust=False).mean()
        ema_slow = price_series.ewm(span=slow_period, adjust=False).mean()

        # 计算MACD线
        macd_line = ema_fast - ema_slow

        # 计算信号线
        signal_line = macd_line.ewm(span=signal_period, adjust=False).mean()

        # 计算柱状图
        histogram = macd_line - signal_line

        return MACDResult(
            macd=macd_line,
            signal=signal_line,
            histogram=histogram
        )

    except Exception as e:
        logging.error(f"计算MACD失败: {e}")
        return MACDResult(
            macd=pd.Series(),
            signal=pd.Series(),
            histogram=pd.Series()
        )


# ==================== 布林带 ====================

def calculate_bollinger_bands(
    prices: Union[pd.Series, pd.DataFrame],
    period: int = 20,
    std_dev: float = 2.0,
    price_column: str = 'close'
) -> BollingerBandsResult:
    """
    计算布林带

    Args:
        prices: 价格序列或DataFrame
        period: 计算周期（默认20）
        std_dev: 标准差倍数（默认2.0）
        price_column: 价格列名

    Returns:
        BollingerBandsResult对象
    """
    try:
        # 提取价格序列
        if isinstance(prices, pd.DataFrame):
            price_series = prices[price_column]
        else:
            price_series = prices

        # 计算中轨（SMA）
        middle_band = price_series.rolling(window=period).mean()

        # 计算标准差
        std = price_series.rolling(window=period).std()

        # 计算上下轨
        upper_band = middle_band + (std * std_dev)
        lower_band = middle_band - (std * std_dev)

        return BollingerBandsResult(
            upper=upper_band,
            middle=middle_band,
            lower=lower_band
        )

    except Exception as e:
        logging.error(f"计算布林带失败: {e}")
        return BollingerBandsResult(
            upper=pd.Series(),
            middle=pd.Series(),
            lower=pd.Series()
        )


# ==================== 移动平均线 ====================

def calculate_moving_averages(
    prices: Union[pd.Series, pd.DataFrame],
    periods: List[int] = [20, 50, 200],
    price_column: str = 'close',
    ma_type: str = 'both'
) -> MovingAveragesResult:
    """
    计算移动平均线

    Args:
        prices: 价格序列或DataFrame
        periods: 周期列表（默认[20, 50, 200]）
        price_column: 价格列名
        ma_type: 类型 ('sma', 'ema', 'both')

    Returns:
        MovingAveragesResult对象
    """
    try:
        # 提取价格序列
        if isinstance(prices, pd.DataFrame):
            price_series = prices[price_column]
        else:
            price_series = prices

        sma_dict = {}
        ema_dict = {}

        # 计算每个周期的移动平均
        for period in periods:
            if ma_type in ['sma', 'both']:
                sma_dict[period] = price_series.rolling(window=period).mean()

            if ma_type in ['ema', 'both']:
                ema_dict[period] = price_series.ewm(span=period, adjust=False).mean()

        return MovingAveragesResult(
            sma=sma_dict,
            ema=ema_dict
        )

    except Exception as e:
        logging.error(f"计算移动平均线失败: {e}")
        return MovingAveragesResult(
            sma={},
            ema={}
        )


# ==================== 成交量指标 ====================

def calculate_volume_indicators(
    data: pd.DataFrame,
    volume_column: str = 'volume',
    price_column: str = 'close',
    high_column: str = 'high',
    low_column: str = 'low',
    period: int = 20
) -> VolumeIndicatorsResult:
    """
    计算成交量指标

    Args:
        data: 包含价格和成交量的DataFrame
        volume_column: 成交量列名
        price_column: 收盘价列名
        high_column: 最高价列名
        low_column: 最低价列名
        period: 计算周期

    Returns:
        VolumeIndicatorsResult对象
    """
    try:
        # 1. 计算OBV（能量潮）
        obv = calculate_obv(
            data[price_column],
            data[volume_column]
        )

        # 2. 计算VWAP（成交量加权平均价）
        vwap = calculate_vwap(
            data[high_column],
            data[low_column],
            data[price_column],
            data[volume_column]
        )

        # 3. 计算成交量移动平均
        volume_sma = data[volume_column].rolling(window=period).mean()

        return VolumeIndicatorsResult(
            obv=obv,
            vwap=vwap,
            volume_sma=volume_sma
        )

    except Exception as e:
        logging.error(f"计算成交量指标失败: {e}")
        return VolumeIndicatorsResult(
            obv=pd.Series(),
            vwap=pd.Series(),
            volume_sma=pd.Series()
        )


def calculate_obv(
    prices: pd.Series,
    volumes: pd.Series
) -> pd.Series:
    """
    计算OBV（On Balance Volume，能量潮）

    Args:
        prices: 价格序列
        volumes: 成交量序列

    Returns:
        OBV序列
    """
    try:
        # 计算价格方向
        price_change = prices.diff()

        # 根据价格方向累加成交量
        obv = pd.Series(index=prices.index, dtype=float)
        obv.iloc[0] = volumes.iloc[0]

        for i in range(1, len(prices)):
            if price_change.iloc[i] > 0:
                obv.iloc[i] = obv.iloc[i-1] + volumes.iloc[i]
            elif price_change.iloc[i] < 0:
                obv.iloc[i] = obv.iloc[i-1] - volumes.iloc[i]
            else:
                obv.iloc[i] = obv.iloc[i-1]

        return obv

    except Exception as e:
        logging.error(f"计算OBV失败: {e}")
        return pd.Series()


def calculate_vwap(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    volume: pd.Series
) -> pd.Series:
    """
    计算VWAP（Volume Weighted Average Price，成交量加权平均价）

    Args:
        high: 最高价序列
        low: 最低价序列
        close: 收盘价序列
        volume: 成交量序列

    Returns:
        VWAP序列
    """
    try:
        # 计算典型价格
        typical_price = (high + low + close) / 3

        # 计算VWAP
        vwap = (typical_price * volume).cumsum() / volume.cumsum()

        return vwap

    except Exception as e:
        logging.error(f"计算VWAP失败: {e}")
        return pd.Series()


# ==================== ATR（真实波幅） ====================

def calculate_atr(
    data: pd.DataFrame,
    period: int = 14,
    high_column: str = 'high',
    low_column: str = 'low',
    close_column: str = 'close'
) -> pd.Series:
    """
    计算ATR（Average True Range，平均真实波幅）

    Args:
        data: 包含OHLC的DataFrame
        period: 计算周期（默认14）
        high_column: 最高价列名
        low_column: 最低价列名
        close_column: 收盘价列名

    Returns:
        ATR序列
    """
    try:
        high = data[high_column]
        low = data[low_column]
        close = data[close_column]

        # 计算真实波幅
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())

        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        # 计算ATR（使用EMA）
        atr = true_range.ewm(span=period, adjust=False).mean()

        return atr

    except Exception as e:
        logging.error(f"计算ATR失败: {e}")
        return pd.Series()


# ==================== ADX（平均趋向指标） ====================

def calculate_adx(
    data: pd.DataFrame,
    period: int = 14,
    high_column: str = 'high',
    low_column: str = 'low',
    close_column: str = 'close'
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """
    计算ADX（Average Directional Index，平均趋向指标）

    Args:
        data: 包含OHLC的DataFrame
        period: 计算周期（默认14）
        high_column: 最高价列名
        low_column: 最低价列名
        close_column: 收盘价列名

    Returns:
        (ADX, +DI, -DI) 三个序列的元组
    """
    try:
        high = data[high_column]
        low = data[low_column]
        close = data[close_column]

        # 计算+DM和-DM
        up_move = high.diff()
        down_move = -low.diff()

        plus_dm = pd.Series(0.0, index=data.index)
        minus_dm = pd.Series(0.0, index=data.index)

        plus_dm[(up_move > down_move) & (up_move > 0)] = up_move
        minus_dm[(down_move > up_move) & (down_move > 0)] = down_move

        # 计算ATR
        atr = calculate_atr(data, period, high_column, low_column, close_column)

        # 计算+DI和-DI
        plus_di = 100 * (plus_dm.ewm(span=period, adjust=False).mean() / atr)
        minus_di = 100 * (minus_dm.ewm(span=period, adjust=False).mean() / atr)

        # 计算DX
        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)

        # 计算ADX
        adx = dx.ewm(span=period, adjust=False).mean()

        return adx, plus_di, minus_di

    except Exception as e:
        logging.error(f"计算ADX失败: {e}")
        return pd.Series(), pd.Series(), pd.Series()


# ==================== 随机指标（KDJ） ====================

def calculate_stochastic(
    data: pd.DataFrame,
    k_period: int = 14,
    d_period: int = 3,
    high_column: str = 'high',
    low_column: str = 'low',
    close_column: str = 'close'
) -> Tuple[pd.Series, pd.Series]:
    """
    计算随机指标（Stochastic Oscillator）

    Args:
        data: 包含OHLC的DataFrame
        k_period: K值周期（默认14）
        d_period: D值周期（默认3）
        high_column: 最高价列名
        low_column: 最低价列名
        close_column: 收盘价列名

    Returns:
        (K值, D值) 元组
    """
    try:
        high = data[high_column]
        low = data[low_column]
        close = data[close_column]

        # 计算最高价和最低价
        highest_high = high.rolling(window=k_period).max()
        lowest_low = low.rolling(window=k_period).min()

        # 计算K值
        k_value = 100 * ((close - lowest_low) / (highest_high - lowest_low))

        # 计算D值（K值的移动平均）
        d_value = k_value.rolling(window=d_period).mean()

        return k_value, d_value

    except Exception as e:
        logging.error(f"计算随机指标失败: {e}")
        return pd.Series(), pd.Series()


# ==================== 威廉指标（Williams %R） ====================

def calculate_williams_r(
    data: pd.DataFrame,
    period: int = 14,
    high_column: str = 'high',
    low_column: str = 'low',
    close_column: str = 'close'
) -> pd.Series:
    """
    计算威廉指标（Williams %R）

    Args:
        data: 包含OHLC的DataFrame
        period: 计算周期（默认14）
        high_column: 最高价列名
        low_column: 最低价列名
        close_column: 收盘价列名

    Returns:
        Williams %R序列（-100 到 0）
    """
    try:
        high = data[high_column]
        low = data[low_column]
        close = data[close_column]

        # 计算最高价和最低价
        highest_high = high.rolling(window=period).max()
        lowest_low = low.rolling(window=period).min()

        # 计算Williams %R
        williams_r = -100 * ((highest_high - close) / (highest_high - lowest_low))

        return williams_r

    except Exception as e:
        logging.error(f"计算威廉指标失败: {e}")
        return pd.Series()


# ==================== CCI（顺势指标） ====================

def calculate_cci(
    data: pd.DataFrame,
    period: int = 20,
    constant: float = 0.015,
    high_column: str = 'high',
    low_column: str = 'low',
    close_column: str = 'close'
) -> pd.Series:
    """
    计算CCI（Commodity Channel Index，顺势指标）

    Args:
        data: 包含OHLC的DataFrame
        period: 计算周期（默认20）
        constant: 常数（默认0.015）
        high_column: 最高价列名
        low_column: 最低价列名
        close_column: 收盘价列名

    Returns:
        CCI序列
    """
    try:
        high = data[high_column]
        low = data[low_column]
        close = data[close_column]

        # 计算典型价格
        typical_price = (high + low + close) / 3

        # 计算典型价格的移动平均
        sma_tp = typical_price.rolling(window=period).mean()

        # 计算平均绝对偏差
        mad = typical_price.rolling(window=period).apply(
            lambda x: abs(x - x.mean()).mean()
        )

        # 计算CCI
        cci = (typical_price - sma_tp) / (constant * mad)

        return cci

    except Exception as e:
        logging.error(f"计算CCI失败: {e}")
        return pd.Series()


# ==================== 综合指标计算 ====================

def calculate_all_indicators(
    data: pd.DataFrame,
    rsi_period: int = 14,
    macd_fast: int = 12,
    macd_slow: int = 26,
    macd_signal: int = 9,
    bb_period: int = 20,
    bb_std: float = 2.0,
    ma_periods: List[int] = [20, 50, 200],
    atr_period: int = 14
) -> pd.DataFrame:
    """
    计算所有技术指标并添加到DataFrame

    Args:
        data: 包含OHLC的DataFrame
        rsi_period: RSI周期
        macd_fast: MACD快线周期
        macd_slow: MACD慢线周期
        macd_signal: MACD信号线周期
        bb_period: 布林带周期
        bb_std: 布林带标准差
        ma_periods: 移动平均周期列表
        atr_period: ATR周期

    Returns:
        添加了所有指标的DataFrame
    """
    try:
        result = data.copy()

        # RSI
        result['rsi'] = calculate_rsi(data, rsi_period)

        # MACD
        macd_result = calculate_macd(data, macd_fast, macd_slow, macd_signal)
        result['macd'] = macd_result.macd
        result['macd_signal'] = macd_result.signal
        result['macd_histogram'] = macd_result.histogram

        # 布林带
        bb_result = calculate_bollinger_bands(data, bb_period, bb_std)
        result['bb_upper'] = bb_result.upper
        result['bb_middle'] = bb_result.middle
        result['bb_lower'] = bb_result.lower

        # 移动平均线
        ma_result = calculate_moving_averages(data, ma_periods)
        for period in ma_periods:
            result[f'sma_{period}'] = ma_result.sma.get(period, pd.Series())
            result[f'ema_{period}'] = ma_result.ema.get(period, pd.Series())

        # ATR
        result['atr'] = calculate_atr(data, atr_period)

        # 成交量指标
        if 'volume' in data.columns:
            volume_result = calculate_volume_indicators(data)
            result['obv'] = volume_result.obv
            result['vwap'] = volume_result.vwap
            result['volume_sma'] = volume_result.volume_sma

        logging.info(f"计算了 {len(result.columns) - len(data.columns)} 个技术指标")

        return result

    except Exception as e:
        logging.error(f"计算所有指标失败: {e}")
        return data
