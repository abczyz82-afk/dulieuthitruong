"""
data_engine.py
Lấy dữ liệu khớp lệnh trong ngày từ vnstock và phân loại thành 3 nhóm dòng tiền:
Tạo lập / Quỹ / Nhỏ lẻ, dựa trên GIÁ TRỊ mỗi lệnh khớp (giá x khối lượng).

QUAN TRỌNG - ĐỌC TRƯỚC KHI CHỈNH SỬA:
vnstock KHÔNG cung cấp sẵn nhãn "Tạo lập/Quỹ/Nhỏ lẻ". Đây là chỉ báo TỰ TÍNH,
phỏng theo ngưỡng "Cá mập / Sói già / Cừu non" mà TCBS công bố công khai
(> 1 tỷ / 200tr-1 tỷ / < 200tr mỗi lệnh đặt chủ động). Đây là ước lượng mang
tính tham khảo, KHÔNG PHẢI số liệu phân loại chính thức từ Sở GDCK.

Đã xác nhận trực tiếp bằng cách cài và đọc source code vnstock 4.0.4 (07/2026):
- Quote(symbol=..., source="vci"|"kbs").intraday(page_size=...) trả về DataFrame
  chuẩn hóa với cột: time (datetime), price (VND, đã quy đổi), volume (int),
  match_type ("Buy" / "Sell" / "unknown").
- Dữ liệu chỉ khả dụng trong giờ giao dịch (9:00-15:00, T2-T6). Ngoài giờ,
  intraday() có thể raise lỗi tùy trạng thái phiên - hàm fetch_intraday() bên
  dưới sẽ bắt lỗi này và trả về DataFrame rỗng thay vì làm sập ứng dụng.
- order_stats/side_stats trong Trading class hiện CHƯA được triển khai (stub
  rỗng ở phiên bản 4.0.4) nên không dùng được - đây là lý do phải tự xây logic
  phân loại từ dữ liệu khớp lệnh thô thay vì gọi thẳng 1 hàm có sẵn.

Nếu vnstock ra bản mới và các hàm trên thay đổi, hãy kiểm tra lại bằng:
    pip show vnstock
    python -c "from vnstock import Quote; help(Quote.intraday)"
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from vnstock import Listing, Quote

# ------------------------------------------------------------------------
# Cấu hình ngưỡng phân loại - CHỈNH TẠI ĐÂY nếu muốn dùng ngưỡng khác
# ------------------------------------------------------------------------
GROUP_TAO_LAP = "Tạo lập"
GROUP_QUY = "Quỹ"
GROUP_NHO_LE = "Nhỏ lẻ"
GROUPS = [GROUP_TAO_LAP, GROUP_QUY, GROUP_NHO_LE]

THRESHOLD_TAO_LAP = 1_000_000_000  # > 1 tỷ đồng / lệnh -> Tạo lập
THRESHOLD_QUY = 200_000_000  # 200 triệu - 1 tỷ đồng / lệnh -> Quỹ
# < 200 triệu đồng / lệnh -> Nhỏ lẻ

DEFAULT_SOURCE = "vci"  # đổi sang "kbs" trong sidebar nếu vci lỗi/quá tải
DEFAULT_PAGE_SIZE = 3000  # số lệnh khớp gần nhất lấy về mỗi mã

# Rổ VN30 tĩnh - dùng làm phương án dự phòng nếu gọi Listing().symbols_by_group
# bị lỗi mạng/API. Nên cập nhật định kỳ vì rổ VN30 thay đổi mỗi 6 tháng.
FALLBACK_VN30 = [
    "ACB", "BCM", "BID", "BVH", "CTG", "FPT", "GAS", "GVR", "HDB", "HPG",
    "MBB", "MSN", "MWG", "PLX", "POW", "SAB", "SHB", "SSB", "SSI", "STB",
    "TCB", "TPB", "VCB", "VHM", "VIB", "VIC", "VJC", "VNM", "VPB", "VRE",
]


def get_watchlist(group: str = "VN30", source: str = DEFAULT_SOURCE) -> list[str]:
    """Lấy danh sách mã theo rổ chỉ số (vd VN30). Rơi về FALLBACK_VN30 nếu lỗi."""
    try:
        listing = Listing(source=source)
        result = listing.symbols_by_group(group)

        if isinstance(result, pd.DataFrame) and not result.empty:
            for col in ("symbol", "ticker", "Symbol", "Ticker"):
                if col in result.columns:
                    symbols = result[col].astype(str).str.upper().tolist()
                    if symbols:
                        return symbols
            # Không khớp tên cột chuẩn -> thử lấy cột đầu tiên
            symbols = result.iloc[:, 0].astype(str).str.upper().tolist()
            if symbols:
                return symbols
        elif isinstance(result, (list, tuple, pd.Series)) and len(result) > 0:
            return [str(s).upper() for s in result]
    except Exception:
        pass
    return list(FALLBACK_VN30)


def classify_value(value: float) -> str:
    """Phân loại 1 lệnh khớp vào 1 trong 3 nhóm dựa theo giá trị (giá x khối lượng)."""
    if value > THRESHOLD_TAO_LAP:
        return GROUP_TAO_LAP
    if value >= THRESHOLD_QUY:
        return GROUP_QUY
    return GROUP_NHO_LE


def fetch_intraday(
    symbol: str, source: str = DEFAULT_SOURCE, page_size: int = DEFAULT_PAGE_SIZE
) -> pd.DataFrame:
    """
    Lấy dữ liệu khớp lệnh trong ngày cho 1 mã, đã gắn thêm cột value/group/side.
    KHÔNG raise lỗi ra ngoài - trả về DataFrame rỗng kèm df.attrs["error"] để
    lớp giao diện tự quyết định cách hiển thị.
    """
    empty = pd.DataFrame(columns=["time", "price", "volume", "match_type"])

    try:
        quote = Quote(symbol=symbol, source=source)
        df = quote.intraday(page_size=page_size)
    except Exception as e:
        empty.attrs["error"] = str(e)
        return empty

    if df is None or df.empty:
        empty.attrs["error"] = "Không có dữ liệu (có thể ngoài giờ giao dịch)"
        return empty

    df = df.copy()
    df["symbol"] = symbol
    df["value"] = df["price"] * df["volume"]
    df["group"] = df["value"].apply(classify_value)
    df["side"] = df["match_type"].fillna("unknown") if "match_type" in df.columns else "unknown"
    return df


@dataclass
class GroupSummary:
    group: str
    buy_volume: int
    sell_volume: int
    net_volume: int
    total_volume: int
    share_pct: float


def summarize_by_group(df: pd.DataFrame) -> list[GroupSummary]:
    """Tổng hợp khối lượng mua/bán/ròng và tỷ trọng % theo từng nhóm."""
    if df is None or df.empty or "volume" not in df.columns:
        return [GroupSummary(g, 0, 0, 0, 0, 0.0) for g in GROUPS]

    total = int(df["volume"].sum())
    out = []
    for g in GROUPS:
        gdf = df[df["group"] == g]
        buy = int(gdf.loc[gdf["side"] == "Buy", "volume"].sum())
        sell = int(gdf.loc[gdf["side"] == "Sell", "volume"].sum())
        vol = int(gdf["volume"].sum())
        share = round(vol / total * 100, 1) if total else 0.0
        out.append(GroupSummary(g, buy, sell, buy - sell, vol, share))
    return out


def dominance_label(share_pct: float) -> str:
    """Nhãn mức độ chi phối, so với mốc chia đều cho 3 nhóm (~33.3%)."""
    if share_pct >= 45:
        return "Mạnh"
    if share_pct >= 30:
        return "Trung bình"
    return "Yếu"


def build_market_overview(
    symbols: list[str], source: str = DEFAULT_SOURCE, page_size: int = DEFAULT_PAGE_SIZE
) -> tuple[pd.DataFrame, dict[str, str]]:
    """
    Quét toàn bộ danh sách mã, gộp thành 1 DataFrame lớn để tổng hợp bức tranh
    toàn thị trường. Trả về (raw_df_gộp, {mã: lý do lỗi nếu có}).

    Lưu ý hiệu năng: mỗi mã là 1 lượt gọi API riêng (vnstock intraday() không
    hỗ trợ truy vấn nhiều mã cùng lúc), nên danh sách càng dài thì càng lâu.
    Với rổ VN30 (30 mã), nên cân nhắc page_size vừa phải (mặc định 3000) để
    tránh chờ quá lâu / bị nguồn dữ liệu giới hạn tần suất (rate limit).
    """
    frames = []
    errors: dict[str, str] = {}
    for sym in symbols:
        df = fetch_intraday(sym, source=source, page_size=page_size)
        if df is None or df.empty:
            errors[sym] = df.attrs.get("error", "Không có dữ liệu") if df is not None else "Không có dữ liệu"
            continue
        frames.append(df)

    if not frames:
        return pd.DataFrame(), errors
    return pd.concat(frames, ignore_index=True), errors


def build_flow_trend(df: pd.DataFrame, freq: str = "5min") -> pd.DataFrame:
    """
    Tính tỷ trọng % LŨY KẾ (cumulative) của từng nhóm theo thời gian trong phiên.

    Dùng lũy kế (thay vì khối lượng riêng từng khung giờ) vì đây là lý do đường
    xu hướng "mượt dần và hội tụ" khi phiên trôi qua - càng về cuối phiên, mẫu
    tích lũy càng lớn nên tỷ trọng càng ổn định. Đây chính là hình dạng đường
    cong hội tụ về 1 giá trị cuối trong loại biểu đồ tham khảo mà người dùng
    mô tả (mỗi đường kết thúc bằng 1 nhãn giá trị hiện tại).

    Trả về dạng long: [time_bucket, group, share_pct]
    """
    cols = ["time_bucket", "group", "share_pct"]
    if df is None or df.empty or "time" not in df.columns:
        return pd.DataFrame(columns=cols)

    d = df.copy()
    d["time_bucket"] = d["time"].dt.floor(freq)

    pivot = d.pivot_table(
        index="time_bucket", columns="group", values="volume", aggfunc="sum", fill_value=0
    )
    for g in GROUPS:
        if g not in pivot.columns:
            pivot[g] = 0
    pivot = pivot[GROUPS].cumsum()

    total = pivot.sum(axis=1).replace(0, np.nan)
    share = pivot.div(total, axis=0) * 100

    long_df = share.reset_index().melt(
        id_vars="time_bucket", var_name="group", value_name="share_pct"
    )
    return long_df.dropna(subset=["share_pct"])
