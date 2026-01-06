from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# 数据库文件路径
DB_PATH = BASE_DIR / "fund.db"
DB_URL = f"sqlite:///{DB_PATH}"

# Excel 文件路径 
# 注意：在字符串前加 r 可以防止 Windows 路径中的反斜杠被转义
FUND_INFO_PATH = r"C:\\Users\\许泽雄\\Desktop\\2025年终\\产品要素.xlsx"
FUND_NAV_PATH = r"C:\\Users\\许泽雄\\Desktop\\2025年终\\产品净值.xlsx"
