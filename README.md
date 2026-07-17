# Dòng tiền Tạo lập / Quỹ / Nhỏ lẻ

Ứng dụng Streamlit theo dõi khối lượng mua/bán trong ngày của 3 nhóm dòng tiền —
**Tạo lập**, **Quỹ**, **Nhỏ lẻ** — cho toàn thị trường và từng mã cổ phiếu, dựa
trên dữ liệu khớp lệnh (intraday) từ thư viện [vnstock](https://vnstocks.com/).

## ⚠️ Lưu ý quan trọng về cách tính

vnstock **không** cung cấp sẵn nhãn "Tạo lập / Quỹ / Nhỏ lẻ" cho từng lệnh khớp.
Chỉ số này được **tự tính** trong `data_engine.py` bằng cách phân loại từng lệnh
khớp theo **giá trị lệnh** (giá × khối lượng), phỏng theo ngưỡng "Cá mập / Sói
già / Cừu non" mà TCBS công bố công khai:

| Nhóm trong app | Giá trị lệnh khớp | Tương ứng |
|---|---|---|
| Tạo lập | > 1 tỷ đồng | "Cá mập" |
| Quỹ | 200 triệu – 1 tỷ đồng | "Sói già" |
| Nhỏ lẻ | < 200 triệu đồng | "Cừu non" |

Đây là **chỉ báo ước lượng mang tính tham khảo**, không phải số liệu phân loại
chính thức từ Sở Giao dịch Chứng khoán. Đổi ngưỡng tại đầu file `data_engine.py`
(`THRESHOLD_TAO_LAP`, `THRESHOLD_QUY`) nếu muốn dùng mốc khác.

Dữ liệu khớp lệnh trong ngày chỉ khả dụng trong giờ giao dịch (9:00–15:00, T2–T6,
giờ Việt Nam). Ngoài khung giờ này, app sẽ báo lỗi/không có dữ liệu thay vì sập.

## Biểu đồ xu hướng dòng tiền

Biểu đồ đường trong mỗi tab thể hiện **tỷ trọng lũy kế (%)** của từng nhóm tính
từ đầu phiên đến từng thời điểm — càng về cuối phiên, mẫu dữ liệu càng lớn nên
đường càng ổn định/hội tụ, và giá trị hiện tại được gắn nhãn ngay cuối mỗi đường.

## Cài đặt & chạy thử cục bộ

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Triển khai lên Streamlit Community Cloud

1. Tạo repo GitHub mới, đẩy toàn bộ file trong thư mục này lên (bao gồm cả
   thư mục `.streamlit/`).
2. Vào https://share.streamlit.io → **New app** → chọn repo vừa tạo.
3. Main file path: `app.py`.
4. Deploy. Lần chạy đầu có thể mất 1–2 phút để cài dependencies.

## Cấu trúc file

```
app.py                 giao diện Streamlit (2 tab: Toàn thị trường / Theo mã)
data_engine.py          lấy dữ liệu vnstock + logic phân loại/tổng hợp
charts.py                các hàm vẽ biểu đồ Plotly
requirements.txt         thư viện cần cài
.streamlit/config.toml   theme tối mặc định
```

## Đã kiểm tra với vnstock 4.0.4 (07/2026)

Trước khi viết, mình đã cài trực tiếp vnstock 4.0.4 và đọc source code để xác
nhận cấu trúc `Quote(symbol=..., source="vci").intraday()` cùng tên cột dữ liệu
trả về (`time`, `price`, `volume`, `match_type`), thay vì đoán tên hàm. Cũng đã
xác nhận `Trading.order_stats` / `side_stats` — nghe có vẻ đúng ý nhưng thực ra
**chưa được triển khai** ở bản 4.0.4, nên không dùng.

Tuy nhiên, môi trường viết code bị giới hạn mạng nên **chưa test được lệnh gọi
dữ liệu thật end-to-end** (API của VCI/KBS bị chặn ngoài sandbox). Cần chạy thử
sau khi tải lên (local hoặc Streamlit Cloud) để xác nhận hoạt động đúng — nếu
nguồn `vci` lỗi, đổi `source` sang `kbs` ở thanh bên trái ứng dụng.

Nếu vnstock ra bản mới làm đổi tên hàm/cột, kiểm tra lại bằng:

```bash
pip show vnstock
python -c "from vnstock import Quote; help(Quote.intraday)"
```
