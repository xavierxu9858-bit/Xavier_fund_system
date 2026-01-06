import streamlit as st
import pandas as pd
import uuid
from sqlalchemy import create_engine
import plotly.express as px
from config import DB_URL
from engine.fee_engine import compute_detailed_transaction
from engine.performance import calculate_fund_performance, calculate_monthly_returns
from engine.performance_fee_engine import calculate_redemption_performance_fee

# --- 1. 基础配置 ---
st.set_page_config(page_title="Xavier 运营管理系统", layout="wide")

# --- CSS 注入：全局绿色按钮样式 (含登录和结算) ---
st.markdown("""
    <style>
    .stTextInput input {text-align: center;}
    
    /* 1. 针对 type="primary" 的按钮 (如批量结算) */
    div.stButton > button[kind="primary"], 
    /* 2. 针对表单提交按钮 (如登录) */
    div.stFormSubmitButton > button {
        background-color: #28a745 !important;
        border-color: #28a745 !important;
        color: white !important;
    }
    
    /* 鼠标悬停效果 */
    div.stButton > button[kind="primary"]:hover,
    div.stFormSubmitButton > button:hover {
        background-color: #218838 !important;
        border-color: #1e7e34 !important;
        color: white !important;
    }
    </style>
""", unsafe_allow_html=True)

# --- 2. 登录验证模块 ---
def check_login():
    """简单的硬编码登录验证"""
    SECRETS = {
        "admin": "123456",
        "xavier": "888888"
    }
    
    if 'logged_in' not in st.session_state:
        st.session_state.logged_in = False
    
    if not st.session_state.logged_in:
        c1, c2, c3 = st.columns([1, 1, 1])
        with c2:
            st.title("🔒 系统登录")
            st.markdown("### Xavier 运营管理系统")
            
            with st.form("login_form"):
                username = st.text_input("账号", placeholder="请输入用户名")
                password = st.text_input("密码", type="password", placeholder="请输入密码")
                # 这个按钮现在会通过上面的 CSS 变成绿色
                submit = st.form_submit_button("🚀 登录")
                
                if submit:
                    if username in SECRETS and SECRETS[username] == password:
                        st.session_state.logged_in = True
                        st.rerun()
                    else:
                        st.error("❌ 账号或密码错误")
        return False
    return True

# ⛔ 如果未登录，停止执行后续代码
if not check_login():
    st.stop()

# ==========================================
# 🟢 登录成功后，执行以下主程序
# ==========================================

engine = create_engine(DB_URL)

if 'tx_queue' not in st.session_state: st.session_state.tx_queue = []
if 'last_result' not in st.session_state: st.session_state.last_result = None

@st.cache_data
def load_all_data():
    try:
        f = pd.read_sql("SELECT * FROM funds", engine)
        n = pd.read_sql("SELECT * FROM fund_navs ORDER BY nav_date", engine)
        n['nav_date'] = pd.to_datetime(n['nav_date'])
        r = pd.read_sql("SELECT * FROM fund_fee_rules", engine)
        return f, n, r
    except: return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

funds_df, nav_all_df, rules_df = load_all_data()

# 侧边栏
with st.sidebar:
    st.title("🚀 Xavier 系统后台")
    if st.button("🔒 退出登录"):
        st.session_state.logged_in = False
        st.rerun()

mode = st.sidebar.radio("模块切换", ["📊 1. 产品总览", "💰 2. 客户模拟持仓"])

# ==========================================
# 模块 A：产品总览
# ==========================================
if mode == "📊 1. 产品总览":
    st.title("📈 产品核心绩效看板")
    if not funds_df.empty:
        fund_map = {row['fund_short_name_cn']: row['fund_id'] for _, row in funds_df.iterrows()}
        target_f = st.selectbox("选择基金产品", list(fund_map.keys()))
        fid = fund_map[target_f]
        f_navs = nav_all_df[nav_all_df['fund_id'] == fid].sort_values('nav_date')
        
        with st.expander("🛠️ 分析参数配置", expanded=True):
            c1, c2, c3, c4 = st.columns(4)
            with c1: nav_col = st.radio("净值类型", ["acc_nav", "unit_nav"], format_func=lambda x: "累计净值" if x=="acc_nav" else "单位净值")
            with c2: freq_choice = st.selectbox("计算频率", ["日频", "周频", "月频"])
            with c3: rf_rate = st.number_input("无风险利率 (%)", value=1.5) / 100
            with c4:
                min_d, max_d = f_navs['nav_date'].min().date(), f_navs['nav_date'].max().date()
                d_range = st.date_input("日期筛选范围", [min_d, max_d])

        if len(d_range) == 2:
            this_nav = f_navs[(f_navs['nav_date'].dt.date >= d_range[0]) & (f_navs['nav_date'].dt.date <= d_range[1])]
            perf, dd_df = calculate_fund_performance(this_nav, rf_rate, freq_choice, nav_col)
            if perf:
                m_cols = st.columns(len(perf))
                for i, (k, v) in enumerate(perf.items()): m_cols[i].metric(k, v)
                cl, cr = st.columns(2)
                with cl: st.plotly_chart(px.line(this_nav, x='nav_date', y=nav_col, title="基金收益走势图"), use_container_width=True)
                with cr: 
                    # 保持红色回撤图
                    st.plotly_chart(px.area(dd_df, x='日期', y='回撤', title="动态回撤分布图", color_discrete_sequence=['#EF553B']), use_container_width=True)
                st.divider()
                m_table = calculate_monthly_returns(this_nav, nav_col)
                if m_table is not None:
                    st.plotly_chart(px.imshow(m_table, text_auto=".2%", color_continuous_scale=[[0, "green"], [0.5, "white"], [1, "red"]], color_continuous_midpoint=0), use_container_width=True)

# ==========================================
# 模块 B：客户模拟持仓
# ==========================================
else:
    st.title("💰 客户模拟结算中心")
    with st.sidebar:
        st.subheader("➕ 添加交易记录")
        u_name = st.text_input("客户姓名", "新投资者")
        u_f = st.selectbox("基金产品", list(funds_df['fund_short_name_cn'].unique()))
        u_amt = st.number_input("申购本金 (元)", value=1000000)
        fid = funds_df[funds_df['fund_short_name_cn'] == u_f]['fund_id'].iloc[0]
        f_dates = nav_all_df[nav_all_df['fund_id'] == fid]['nav_date']
        u_s, u_e = st.date_input("申购日期", f_dates.min()), st.date_input("赎回日期", f_dates.max())
        
        if st.button("💾 加入待处理清单", use_container_width=True):
            st.session_state.tx_queue.append({
                "tx_id": str(uuid.uuid4())[:8], "investor": u_name, "fund_name": u_f, 
                "fund_id": fid, "amount": u_amt, "date": u_s, "end_date": u_e
            })
            st.rerun()

    if st.session_state.tx_queue:
        st.subheader("📋 待处理申赎清单")
        q_df = pd.DataFrame(st.session_state.tx_queue)
        st.dataframe(q_df.rename(columns={'tx_id': '交易ID', 'investor': '客户姓名', 'fund_name': '基金名称', 'amount': '本金', 'date': '申购日期', 'end_date': '赎回日'}), use_container_width=True, hide_index=True)
        
        c1, c2 = st.columns(2)
        with c1:
            # 这个按钮也是绿色 (primary)
            if st.button("🚀 开始批量结算", type="primary", use_container_width=True):
                all_res = []
                for tx in st.session_state.tx_queue:
                    rule = rules_df[rules_df['fund_id'] == tx['fund_id']].iloc[0].to_dict() if not rules_df[rules_df['fund_id'] == tx['fund_id']].empty else {}
                    all_res.append(compute_detailed_transaction(tx, nav_all_df, rule))
                st.session_state.last_result = pd.concat(all_res)
        with c2:
            if st.button("🗑️ 清空所有记录", use_container_width=True):
                st.session_state.tx_queue = []; st.session_state.last_result = None; st.rerun()

    if st.session_state.last_result is not None:
        full_df = st.session_state.last_result
        st.divider()
        
        st.subheader("⚙️ 业绩报酬试算")
        enable_perf_fee = st.checkbox("开启业绩报酬试算 (基于单笔高水位赎回计提法)", value=False)
        p_rate = st.slider("设置业绩报酬提取比例 (%)", 0, 100, 20) / 100 if enable_perf_fee else 0
        
        detailed_summary = []
        for tid in full_df['交易ID'].unique():
            tx_raw = full_df[full_df['交易ID'] == tid].copy()
            pf_df, actual_perf_fee = calculate_redemption_performance_fee(tx_raw, fee_rate=p_rate)
            
            last_row = pf_df.iloc[-1]
            detailed_summary.append({
                "客户姓名": tx_raw.iloc[0]['投资者'],
                "交易ID": tid,
                "申购日期": tx_raw.iloc[0]['日期'].date(),
                "赎回日期": last_row['日期'].date(),
                "投入本金": tx_raw.iloc[0]['本金'],
                "期间总规费": last_row['总规费'],
                "业绩报酬": actual_perf_fee,
                "赎回日到手资产": last_row['计提后资产']
            })
            
            with st.expander(f"📈 交易详情走势 (ID: {tid})", expanded=True):
                m_df = pf_df.melt(id_vars=['日期'], value_vars=['计提前资产', '计提后资产'], var_name='类型', value_name='资产值')
                st.plotly_chart(px.line(m_df, x='日期', y='资产值', color='类型', title=f"交易ID: {tid} - 资产变动曲线"), use_container_width=True)

        st.divider()
        st.subheader("📑 客户总结算明细")
        summary_df = pd.DataFrame(detailed_summary)
        
        total_report = summary_df.groupby("客户姓名").agg({
            "投入本金": "sum",
            "期间总规费": "sum",
            "业绩报酬": "sum",
            "赎回日到手资产": "sum"
        }).reset_index()
        
        display_df = total_report.copy()
        for col in ["投入本金", "期间总规费", "业绩报酬", "赎回日到手资产"]:
            display_df[col] = display_df[col].apply(lambda x: f"¥{x:,.2f}")
        
        st.table(display_df)
        
        with st.expander("🔍 查看各笔交易独立试算明细"):
            st.dataframe(summary_df, use_container_width=True, hide_index=True)