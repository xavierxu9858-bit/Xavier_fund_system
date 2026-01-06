import pandas as pd
import calendar
import re

def clean_fee_rate(rate_str):
    """
    清洗费率字符串，处理如 'A类：1.5%；B类：1%' 或 '1.5%' 等格式
    """
    if pd.isna(rate_str) or rate_str == '':
        return 0.0
    if isinstance(rate_str, (int, float)):
        return float(rate_str)
    
    # 使用正则表达式提取第一个百分数或数字
    # 匹配如 1.5% 或 1.5
    match = re.search(r"(\d+\.?\d*)%", str(rate_str))
    if match:
        return float(match.group(1)) / 100.0
    
    # 如果没有百分号，尝试直接提取数字
    match = re.search(r"(\d+\.?\d*)", str(rate_str))
    if match:
        return float(match.group(1))
    
    return 0.0

def compute_detailed_transaction(tx, nav_all_df, fee_rule):
    """
    对标托管行实务：全日历计提引擎
    """
    # 使用清洗函数获取费率
    m_rate = clean_fee_rate(fee_rule.get('management_fee'))
    c_rate = clean_fee_rate(fee_rule.get('custodian_fee'))
    o_rate = clean_fee_rate(fee_rule.get('outsourcing_fee'))

    fund_id = tx['fund_id']
    fund_navs = nav_all_df[nav_all_df['fund_id'] == fund_id].set_index('nav_date').sort_index()
    
    # 补全日期序列
    full_dates = pd.date_range(start=tx['date'], end=tx['end_date'], freq='D')
    nav_series = fund_navs['unit_nav'].reindex(full_dates).ffill()
    
    if nav_series.empty: 
        return pd.DataFrame()

    shares = tx['amount'] / nav_series.iloc[0]
    m_accum, c_accum, o_accum = 0.0, 0.0, 0.0
    records = []

    for i in range(len(nav_series)):
        curr_date = nav_series.index[i]
        curr_nav = nav_series.iloc[i]
        days_in_year = 366 if calendar.isleap(curr_date.year) else 365
        
        if i > 0:
            prev_assets = shares * nav_series.iloc[i-1]
            m_accum += (prev_assets * m_rate / days_in_year)
            c_accum += (prev_assets * c_rate / days_in_year)
            o_accum += (prev_assets * o_rate / days_in_year)
            
        records.append({
            "日期": curr_date,
            "投资者": tx['investor'],
            "本金": tx['amount'],
            "总规费": m_accum + c_accum + o_accum,
            "净市值": (shares * curr_nav) - (m_accum + c_accum + o_accum),
            "交易ID": tx['tx_id']
        })
        
    return pd.DataFrame(records)