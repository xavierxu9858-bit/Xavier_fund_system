import pandas as pd

def calculate_redemption_performance_fee(nav_df, fee_rate=0.20):
    """
    单人单笔高水位法：在赎回日对比初始本金进行计提
    """
    if nav_df.empty:
        return pd.DataFrame(), 0.0

    # 1. 获取数据副本并排序
    df = nav_df.copy().sort_values('日期').reset_index(drop=True)
    
    # 2. 确定该笔交易的初始高水位（申购本金）
    initial_high_water_mark = df.iloc[0]['本金']
    
    # 3. 获取赎回前资产（已扣除管理费等规费后的净值资产）
    final_assets_pre_fee = df.iloc[-1]['净市值']
    
    # 4. 计算业绩报酬：仅当期末资产 > 初始高水位时，对增值部分计提
    performance_fee = 0.0
    if final_assets_pre_fee > initial_high_water_mark:
        performance_fee = (final_assets_pre_fee - initial_high_water_mark) * fee_rate
    
    # 5. 构造展示序列
    df['计提前资产'] = df['净市值']
    df['计提后资产'] = df['净市值'].copy()
    
    # 仅在赎回日执行计提扣除
    df.at[df.index[-1], '计提后资产'] = final_assets_pre_fee - performance_fee
    
    return df, performance_fee