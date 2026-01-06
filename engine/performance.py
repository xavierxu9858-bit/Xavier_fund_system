import pandas as pd
import numpy as np

def calculate_fund_performance(nav_df, rf_rate=0.015, freq_mode="自动", nav_col="acc_nav"):
    if nav_df.empty or len(nav_df) < 2:
        return None, None

    df_raw = nav_df.sort_values('nav_date').copy()
    
    # 频率识别
    if freq_mode == "自动":
        avg_gap = (df_raw['nav_date'].iloc[-1] - df_raw['nav_date'].iloc[0]).days / len(df_raw)
        current_freq = "日频" if avg_gap <= 2 else ("周频" if avg_gap <= 8 else "月频")
    else:
        current_freq = freq_mode

    # 重采样逻辑（处理节假日）
    if current_freq == "周频":
        df = df_raw.set_index('nav_date').resample('W').last().dropna().reset_index()
        ann_factor = 52
    elif current_freq == "月频":
        df = df_raw.set_index('nav_date').resample('M').last().dropna().reset_index()
        ann_factor = 12
    else:
        df = df_raw.copy()
        df['year_tmp'] = df['nav_date'].dt.year
        ann_factor = df.groupby('year_tmp')['nav_date'].count().mean()

    # 1. 区间总收益
    total_ret = (df[nav_col].iloc[-1] / df[nav_col].iloc[0]) - 1
    
    # 2. 科学年化 (CAGR) - 基于365.25天权重
    total_days = (df['nav_date'].iloc[-1] - df['nav_date'].iloc[0]).days
    annual_ret = (1 + total_ret) ** (365.25 / total_days) - 1 if total_days > 0 else 0
    
    # 3. 风险指标
    returns = df[nav_col].pct_change().dropna()
    annual_vol = returns.std() * np.sqrt(ann_factor) if not returns.empty else 0
    
    peak = df[nav_col].cummax()
    drawdown_series = (df[nav_col] - peak) / peak
    
    perf_metrics = {
        "分析频率": current_freq,
        "累计收益": f"{total_ret:.2%}",
        "年化收益": f"{annual_ret:.2%}",
        "最大回撤": f"{drawdown_series.min():.2%}",
        "年化波动": f"{annual_vol:.2%}",
        "夏普比率": round((annual_ret - rf_rate) / annual_vol, 2) if annual_vol != 0 else 0
    }
    
    plot_df = pd.DataFrame({'日期': df['nav_date'], '回撤': drawdown_series})
    return perf_metrics, plot_df

def calculate_monthly_returns(nav_df, nav_col="acc_nav"):
    """
    计算月度收益矩阵，修复 demo.py 中的调用报错
    """
    if nav_df.empty or len(nav_df) < 2:
        return None
    
    df = nav_df.copy().sort_values('nav_date').set_index('nav_date')
    # 取每月最后一条记录
    monthly_nav = df[nav_col].resample('M').last()
    monthly_ret = monthly_nav.pct_change()
    
    ret_df = monthly_ret.reset_index()
    ret_df['Year'] = ret_df['nav_date'].dt.year
    ret_df['Month'] = ret_df['nav_date'].dt.month
    
    # 转置为矩阵
    pivot = ret_df.pivot(index='Year', columns='Month', values=nav_col) # 注意：此处values对应pct_change后的值
    
    # 确保1-12月列齐全
    for m in range(1, 13):
        if m not in pivot.columns:
            pivot[m] = np.nan
    
    pivot = pivot.reindex(columns=range(1, 13))
    pivot.columns = [f'{i}月' for i in range(1, 13)]
    return pivot