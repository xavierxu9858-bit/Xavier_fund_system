from engine.performance import compute_performance
from engine.fee_engine import compute_investor_fee
from sqlalchemy import create_engine
from config import DB_URL
import pandas as pd

engine = create_engine(DB_URL)

def simulate(fund_ids, investors):
    """
    fund_ids: list of 产品
    investors: list of dict -> {"name":..., "fund_id":..., "amount":..., "start_date":..., "end_date":...}
    """
    # Part1: 产品绩效
    perf_results = {}
    for fid in fund_ids:
        perf_results[fid] = compute_performance(fid)

    # Part2: 投资者费用（不含业绩报酬）
    fee_results = {}
    for inv in investors:
        nav_df = pd.read_sql(f"""
            SELECT nav_date, unit_nav
            FROM fund_navs
            WHERE fund_id='{inv['fund_id']}'
            AND nav_date BETWEEN '{inv['start_date']}' AND '{inv['end_date']}'
            ORDER BY nav_date
        """, engine)

        fee_df = pd.read_sql(f"""
            SELECT management_fee, custodian_fee, outsourcing_fee, sales_service_fee,
                   subscription_fee, purchase_fee, redemption_fee
            FROM fund_fee_rules
            WHERE fund_id='{inv['fund_id']}'
        """, engine)

        if fee_df.empty:
            raise ValueError(f"No fee rules found for fund_id={inv['fund_id']}")

        fee_rule = fee_df.iloc[0].to_dict()
        fee_results[inv['name']] = compute_investor_fee(inv, nav_df, fee_rule)

    return {"performance": perf_results, "fees": fee_results}
