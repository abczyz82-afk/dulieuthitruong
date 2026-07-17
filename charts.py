"""
charts.py
Các hàm vẽ biểu đồ Plotly cho ứng dụng:
- render_flow_trend: biểu đồ đường xu hướng tỷ trọng dòng tiền theo thời gian,
  mỗi đường kết thúc bằng 1 nhãn dạng "badge" hiển thị giá trị hiện tại - phỏng
  theo kiểu biểu đồ (nền tối, đường cong mượt, nhãn cuối đường) mà người dùng
  cung cấp làm ảnh tham khảo.
- render_share_donut: biểu đồ tròn tỷ trọng khối lượng theo 3 nhóm.
"""

import pandas as pd
import plotly.graph_objects as go

COLOR_MAP = {
    "Tạo lập": "#FF6B4A",  # cam/đỏ - dòng tiền lớn, dẫn dắt
    "Quỹ": "#8B7CFF",  # tím - dòng tiền vừa
    "Nhỏ lẻ": "#2FE6A7",  # xanh ngọc - dòng tiền nhỏ
}
GROUP_ORDER = ["Tạo lập", "Quỹ", "Nhỏ lẻ"]
DARK_BG = "#0E1117"


def render_flow_trend(trend_df: pd.DataFrame, title: str = "Diễn biến tỷ trọng dòng tiền trong phiên") -> go.Figure:
    fig = go.Figure()

    if trend_df is None or trend_df.empty:
        fig.update_layout(
            title=title,
            template="plotly_dark",
            paper_bgcolor=DARK_BG,
            plot_bgcolor=DARK_BG,
            height=380,
            annotations=[
                dict(
                    text="Chưa có dữ liệu (ngoài giờ giao dịch hoặc chưa tải được)",
                    showarrow=False,
                    font=dict(color="gray", size=13),
                )
            ],
        )
        return fig

    for group in GROUP_ORDER:
        gdf = trend_df[trend_df["group"] == group].sort_values("time_bucket")
        if gdf.empty:
            continue
        color = COLOR_MAP.get(group, "#FFFFFF")
        x = gdf["time_bucket"]
        y = gdf["share_pct"]
        last_x, last_y = x.iloc[-1], y.iloc[-1]

        # Lớp "glow" phía sau: đường mờ, dày hơn, tạo hiệu ứng phát sáng nhẹ
        fig.add_trace(
            go.Scatter(
                x=x, y=y, mode="lines",
                line=dict(color=color, width=12),
                opacity=0.12, line_shape="spline",
                hoverinfo="skip", showlegend=False,
            )
        )
        # Đường chính
        fig.add_trace(
            go.Scatter(
                x=x, y=y, mode="lines", name=group,
                line=dict(color=color, width=3), line_shape="spline",
                hovertemplate=f"{group}: %{{y:.1f}}%<extra></extra>",
            )
        )
        # Điểm cuối đường
        fig.add_trace(
            go.Scatter(
                x=[last_x], y=[last_y], mode="markers",
                marker=dict(color=color, size=9, line=dict(color="white", width=1.5)),
                showlegend=False, hoverinfo="skip",
            )
        )
        # Nhãn dạng "badge" ở cuối đường
        fig.add_annotation(
            x=last_x, y=last_y,
            text=f"<b>{group} {last_y:.1f}</b>",
            showarrow=False, xanchor="left", xshift=16,
            font=dict(color=color, size=12),
            bgcolor="rgba(15,15,20,0.9)",
            bordercolor=color, borderwidth=1, borderpad=4,
        )

    fig.update_layout(
        title=title,
        template="plotly_dark",
        paper_bgcolor=DARK_BG,
        plot_bgcolor=DARK_BG,
        height=380,
        margin=dict(l=10, r=120, t=50, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(showgrid=False, title=None),
        yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.08)", title="Tỷ trọng lũy kế (%)"),
        hovermode="x unified",
    )
    return fig


def render_share_donut(summaries, title: str = "Tỷ trọng khối lượng theo nhóm") -> go.Figure:
    labels = [s.group for s in summaries]
    values = [max(s.total_volume, 0) for s in summaries]
    colors = [COLOR_MAP.get(label, "#999999") for label in labels]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels, values=values, hole=0.55,
                marker=dict(colors=colors, line=dict(color=DARK_BG, width=2)),
                textinfo="label+percent", textfont=dict(color="white", size=12),
                sort=False,
            )
        ]
    )
    fig.update_layout(
        title=title,
        template="plotly_dark",
        paper_bgcolor=DARK_BG,
        plot_bgcolor=DARK_BG,
        height=380,
        showlegend=False,
        margin=dict(l=10, r=10, t=50, b=10),
    )
    return fig
