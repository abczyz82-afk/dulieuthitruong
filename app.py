"""
app.py
Ứng dụng Streamlit: Theo dõi dòng tiền Tạo lập / Quỹ / Nhỏ lẻ trên thị trường
chứng khoán Việt Nam, dựa trên dữ liệu khớp lệnh trong ngày (intraday) từ
thư viện vnstock.

Chạy thử cục bộ:      streamlit run app.py
Triển khai GitHub + Streamlit Community Cloud: xem README.md
"""

import pandas as pd
import streamlit as st

from charts import render_flow_trend, render_share_donut
from data_engine import (
    DEFAULT_PAGE_SIZE,
    DEFAULT_SOURCE,
    THRESHOLD_QUY,
    THRESHOLD_TAO_LAP,
    build_flow_trend,
    build_market_overview,
    dominance_label,
    fetch_intraday,
    get_watchlist,
    summarize_by_group,
)

st.set_page_config(page_title="Dòng tiền Tạo lập / Quỹ / Nhỏ lẻ", layout="wide", page_icon="📊")


# ----------------------------------------------------------------------------
# Cache: đặt ở app.py (không phải data_engine.py) để module xử lý dữ liệu
# không bị phụ thuộc cứng vào streamlit, dễ tái sử dụng/kiểm thử độc lập.
# ----------------------------------------------------------------------------
@st.cache_data(ttl=60, show_spinner=False)
def cached_watchlist(group: str, source: str):
    return get_watchlist(group, source)


@st.cache_data(ttl=60, show_spinner=False)
def cached_market_overview(symbols_tuple: tuple, source: str, page_size: int):
    return build_market_overview(list(symbols_tuple), source=source, page_size=page_size)


@st.cache_data(ttl=60, show_spinner=False)
def cached_single(symbol: str, source: str, page_size: int):
    return fetch_intraday(symbol, source=source, page_size=page_size)


# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
st.sidebar.header("⚙️ Cấu hình")

source = st.sidebar.selectbox(
    "Nguồn dữ liệu (vnstock)", ["vci", "kbs"], index=0,
    help="Đổi sang 'kbs' nếu nguồn 'vci' báo lỗi hoặc quá tải.",
)
page_size = st.sidebar.slider(
    "Số lệnh khớp lấy về mỗi mã", min_value=500, max_value=20000,
    value=DEFAULT_PAGE_SIZE, step=500,
    help="Lấy nhiều hơn cho mẫu chính xác hơn, nhưng tải chậm hơn.",
)
watchlist_mode = st.sidebar.radio("Danh sách mã theo dõi", ["Rổ VN30", "Tự nhập"])

if watchlist_mode == "Rổ VN30":
    symbols = cached_watchlist("VN30", source)
else:
    raw = st.sidebar.text_area("Nhập mã, phân tách bằng dấu phẩy", "FPT, HPG, VCB, SSI, VIC")
    symbols = [s.strip().upper() for s in raw.split(",") if s.strip()]

st.sidebar.caption(
    f"**Ngưỡng phân loại mỗi lệnh khớp:**\n\n"
    f"- Tạo lập: > {THRESHOLD_TAO_LAP / 1e9:.0f} tỷ đ\n"
    f"- Quỹ: {THRESHOLD_QUY / 1e6:.0f} triệu – {THRESHOLD_TAO_LAP / 1e9:.0f} tỷ đ\n"
    f"- Nhỏ lẻ: < {THRESHOLD_QUY / 1e6:.0f} triệu đ"
)
st.sidebar.warning(
    "⚠️ Đây là chỉ báo **ước lượng** dựa trên quy mô giá trị lệnh khớp, "
    "không phải phân loại chính thức từ Sở GDCK. Chỉ mang tính tham khảo."
)

if st.sidebar.button("🔄 Làm mới dữ liệu"):
    st.cache_data.clear()
    st.rerun()

st.title("📊 Dòng tiền Tạo lập / Quỹ / Nhỏ lẻ")
st.caption("Ước lượng theo quy mô giá trị lệnh khớp trong ngày · Dữ liệu: vnstock")

if not symbols:
    st.warning("Vui lòng nhập ít nhất một mã cổ phiếu ở thanh bên trái.")
    st.stop()


def render_group_metrics(summaries) -> None:
    cols = st.columns(3)
    for col, s in zip(cols, summaries):
        with col:
            st.metric(
                label=f"{s.group} — {dominance_label(s.share_pct)}",
                value=f"{s.share_pct:.1f}%",
                delta=f"Ròng {s.net_volume:+,} cp",
            )
            st.caption(f"Mua {s.buy_volume:,} · Bán {s.sell_volume:,} (đơn vị: cổ phiếu)")


tab1, tab2 = st.tabs(["🌐 Toàn thị trường", "🔎 Theo mã cổ phiếu"])

# ----------------------------------------------------------------------------
# TAB 1: Toàn thị trường
# ----------------------------------------------------------------------------
with tab1:
    with st.spinner(f"Đang tải dữ liệu khớp lệnh cho {len(symbols)} mã..."):
        raw_df, errors = cached_market_overview(tuple(symbols), source, page_size)

    if errors:
        with st.expander(f"⚠️ {len(errors)}/{len(symbols)} mã không tải được dữ liệu"):
            for sym, err in errors.items():
                st.text(f"{sym}: {err}")

    if raw_df.empty:
        st.error(
            "Không lấy được dữ liệu khớp lệnh cho danh sách mã này. Có thể đang "
            "ngoài giờ giao dịch (9:00–15:00, T2–T6) hoặc nguồn dữ liệu đang "
            "gián đoạn — thử đổi nguồn 'vci' ⇄ 'kbs' ở thanh bên trái."
        )
    else:
        summaries = summarize_by_group(raw_df)
        render_group_metrics(summaries)

        col_trend, col_donut = st.columns([2, 1])
        with col_trend:
            trend = build_flow_trend(raw_df, freq="5min")
            st.plotly_chart(render_flow_trend(trend), use_container_width=True)
        with col_donut:
            st.plotly_chart(render_share_donut(summaries), use_container_width=True)

        st.subheader("Chi tiết theo từng mã")
        detail_rows = []
        for sym, sdf in raw_df.groupby("symbol"):
            row = {"Mã": sym}
            for s in summarize_by_group(sdf):
                row[s.group] = f"{s.share_pct:.1f}%"
            detail_rows.append(row)
        st.dataframe(
            pd.DataFrame(detail_rows).sort_values("Mã").reset_index(drop=True),
            use_container_width=True, hide_index=True,
        )

# ----------------------------------------------------------------------------
# TAB 2: Theo mã cổ phiếu
# ----------------------------------------------------------------------------
with tab2:
    symbol = st.selectbox("Chọn mã cổ phiếu", symbols)

    with st.spinner(f"Đang tải dữ liệu khớp lệnh {symbol}..."):
        sdf = cached_single(symbol, source, page_size)

    if sdf is None or sdf.empty:
        err = sdf.attrs.get("error") if sdf is not None else None
        st.error(f"Không lấy được dữ liệu cho {symbol}." + (f" Chi tiết: {err}" if err else ""))
    else:
        summaries = summarize_by_group(sdf)
        render_group_metrics(summaries)

        col_trend, col_donut = st.columns([2, 1])
        with col_trend:
            trend = build_flow_trend(sdf, freq="5min")
            st.plotly_chart(
                render_flow_trend(trend, title=f"Diễn biến dòng tiền {symbol} trong phiên"),
                use_container_width=True,
            )
        with col_donut:
            st.plotly_chart(render_share_donut(summaries, title=f"Tỷ trọng {symbol}"), use_container_width=True)
