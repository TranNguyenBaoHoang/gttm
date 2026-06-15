# 🚦 Hệ thống Giám sát Đếm số lượng xe và Vận tốc phương tiện

## Giới thiệu

Hệ thống **Giám sát Giao thông Thông minh** sử dụng trí tuệ nhân tạo (AI) để tự động nhận diện, theo dõi, đếm số lượng và ước tính vận tốc của các phương tiện giao thông từ camera giám sát hoặc video thu sẵn.

### Công nghệ sử dụng
| Thành phần | Công nghệ |
|---|---|
| Nhận diện đối tượng | YOLOv8 (Ultralytics) |
| Theo dõi đối tượng | BoTSORT / ByteTrack |
| Xử lý ảnh | OpenCV |
| Tính toán | NumPy |
| Web Dashboard | Flask + SSE |

### Tính năng chính
- ✅ **Nhận diện phương tiện** (ô tô, xe máy, xe buýt, xe tải) bằng YOLOv8
- ✅ **Theo dõi liên tục** (tracking) với ID duy nhất cho từng phương tiện
- ✅ **Đếm xe 2 chiều** (lên/xuống) qua các vạch đếm
- ✅ **Ước tính vận tốc** dựa trên quỹ đạo di chuyển
- ✅ **Cảnh báo vi phạm tốc độ** + chụp ảnh vi phạm tự động
- ✅ **Dashboard web thời gian thực** (biểu đồ, bảng thống kê)
- ✅ **Ghi log CSV** chi tiết từng sự kiện
- ✅ **Hiển thị quỹ đạo** di chuyển (trajectory)
- ✅ **Phân loại phương tiện** theo từng loại xe
- ✅ **Báo cáo tổng kết** cuối phiên xử lý

---

## Cấu trúc dự án

```
f:\gttm\
│
├── main.py                 # Chương trình chính - điều phối toàn bộ hệ thống
├── config.py               # Cấu hình tập trung (tất cả tham số)
├── vehicle_detector.py     # Module nhận diện phương tiện (YOLOv8)
├── vehicle_tracker.py      # Module theo dõi & quản lý quỹ đạo
├── vehicle_counter.py      # Module đếm xe qua vạch
├── speed_estimator.py      # Module ước tính vận tốc
├── visualizer.py           # Module hiển thị trực quan
├── data_logger.py          # Module ghi log dữ liệu
├── dashboard.py            # Module web dashboard (Flask)
│
├── templates/
│   └── index.html          # Giao diện web dashboard
├── static/
│   ├── css/style.css       # Stylesheet
│   └── js/app.js           # JavaScript real-time updates
│
├── logs/                   # Thư mục lưu file log (tự động tạo)
├── violations/             # Thư mục lưu ảnh vi phạm tốc độ (tự động tạo)
│
├── requirements.txt        # Thư viện Python cần cài đặt
└── README.md               # Tài liệu hướng dẫn (file này)
```

---

## Kiến trúc hệ thống

```
┌─────────────┐    ┌───────────────┐    ┌───────────────┐
│  Video/     │───▶│  Vehicle      │───▶│  Vehicle      │
│  Camera     │    │  Detector     │    │  Tracker      │
│  Input      │    │  (YOLOv8)     │    │  Manager      │
└─────────────┘    └───────────────┘    └───────┬───────┘
                                                │
                          ┌─────────────────────┼─────────────────────┐
                          ▼                     ▼                     ▼
                   ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
                   │   Speed      │    │   Vehicle    │    │  Visualizer  │
                   │   Estimator  │    │   Counter    │    │  (OpenCV)    │
                   └──────┬───────┘    └──────┬───────┘    └──────┬───────┘
                          │                   │                   │
                          ▼                   ▼                   ▼
                   ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
                   │  Data Logger │    │  Web         │    │  Video       │
                   │  (CSV/JSON)  │    │  Dashboard   │    │  Output      │
                   └──────────────┘    └──────────────┘    └──────────────┘
```

---

## Cài đặt & Chạy

### 1. Yêu cầu hệ thống
- Python 3.8 trở lên
- GPU (khuyến nghị) hoặc CPU

### 2. Cài đặt thư viện
```bash
cd f:\gttm
pip install -r requirements.txt
```

### 3. Chạy chương trình
```bash
# Mặc định (xử lý video_test.mp4)
python main.py

# Chỉ định video khác
python main.py --source duong_pho.mp4

# Dùng webcam
python main.py --source 0

# Không hiển thị cửa sổ (chạy nền)
python main.py --no-display

# Không bật web dashboard
python main.py --no-dashboard

# Kết hợp nhiều tùy chọn
python main.py --source video.mp4 --model yolov8m.pt --output ket_qua.avi
```

### 4. Truy cập Dashboard
Sau khi chạy, mở trình duyệt web:
```
http://localhost:5000
```

### 5. Phím tắt
| Phím | Chức năng |
|------|-----------|
| `Q`  | Dừng chương trình |
| `P`  | Tạm dừng / Tiếp tục |

---

## Cấu hình

Tất cả tham số cấu hình được tập trung trong file **`config.py`**. Các tham số quan trọng:

| Tham số | Mô tả | Mặc định |
|---------|--------|----------|
| `VIDEO_SOURCE` | Đường dẫn video đầu vào | `"video_test.mp4"` |
| `YOLO_MODEL` | Model YOLOv8 | `"yolov8s.pt"` |
| `CONFIDENCE_THRESHOLD` | Ngưỡng tin cậy | `0.35` |
| `COUNTING_LINE_RATIO` | Vị trí vạch đếm (%) | `0.6` |
| `METERS_PER_PIXEL` | Hệ số quy đổi pixel→mét | `0.05` |
| `SPEED_DANGER_THRESHOLD` | Ngưỡng cảnh báo tốc độ | `80 km/h` |

### Hiệu chỉnh vận tốc
Để ước tính vận tốc chính xác, cần hiệu chỉnh `METERS_PER_PIXEL`:
1. Chọn 2 điểm trên mặt đường mà bạn biết khoảng cách thực tế (ví dụ: 2 vạch kẻ cách nhau 5m)
2. Đếm số pixel giữa 2 điểm đó trên video (ví dụ: 100 pixel)
3. Tính: `METERS_PER_PIXEL = 5 / 100 = 0.05`

---

## Dữ liệu đầu ra

### File CSV sự kiện (`logs/crossing_log_*.csv`)
Ghi lại từng sự kiện xe qua vạch:
```csv
Thoi_gian,Frame,Track_ID,Loai_xe,Huong,Van_toc_kmh,Vach_dem
2026-06-12 21:00:01.234,150,5,Ô tô,down,45.2,1
```

### File CSV thống kê (`logs/summary_log_*.csv`)
Thống kê tổng hợp theo chu kỳ 1 giây.

### Ảnh vi phạm (`violations/`)
Tự động chụp ảnh kèm thông tin khi phương tiện vượt ngưỡng tốc độ.

---

## Lựa chọn Model YOLOv8

| Model | Kích thước | Tốc độ | Độ chính xác | Khuyến nghị |
|-------|-----------|--------|-------------|-------------|
| `yolov8n.pt` | 6.2 MB | ⚡ Rất nhanh | ★★★☆☆ | Máy yếu / webcam |
| `yolov8s.pt` | 21.5 MB | ⚡ Nhanh | ★★★★☆ | **Mặc định** |
| `yolov8m.pt` | 49.7 MB | 🔄 Trung bình | ★★★★☆ | Cân bằng |
| `yolov8l.pt` | 83.7 MB | 🐢 Chậm | ★★★★★ | Có GPU |
| `yolov8x.pt` | 130.5 MB | 🐢 Rất chậm | ★★★★★ | Có GPU mạnh |

---

## Thuật toán chi tiết

### 1. Nhận diện phương tiện
- Sử dụng mô hình **YOLOv8** (You Only Look Once v8) để phát hiện phương tiện trong từng khung hình
- Chỉ lọc các lớp: Ô tô (2), Xe máy (3), Xe buýt (5), Xe tải (7) theo COCO dataset

### 2. Theo dõi đối tượng (Object Tracking)
- Sử dụng thuật toán **BoTSORT** (hoặc ByteTrack) tích hợp trong YOLOv8
- Mỗi phương tiện được gán một ID duy nhất xuyên suốt video
- Lưu trữ quỹ đạo (trajectory) gồm các vị trí tâm qua các frame

### 3. Đếm xe (Vehicle Counting)
- Đặt vạch đếm ngang qua đường (tại vị trí `COUNTING_LINE_RATIO` × chiều cao khung hình)
- Khi tâm (centroid) của phương tiện cắt qua vạch → đếm
- Hỗ trợ 2 vạch đếm cho 2 hướng (lên/xuống)
- Xác định hướng dựa vào thay đổi tọa độ y giữa 2 frame liên tiếp

### 4. Ước tính vận tốc (Speed Estimation)
```
Công thức:
  pixel_displacement = √((x₂-x₁)² + (y₂-y₁)²)
  real_distance      = pixel_displacement × METERS_PER_PIXEL
  speed (m/s)        = real_distance / Δt
  speed (km/h)       = speed (m/s) × 3.6
```
- Sử dụng **Weighted Moving Average** (trung bình trượt có trọng số) để làm mượt
- Lọc nhiễu: bỏ các giá trị > MAX_SPEED_KMH hoặc < MIN_SPEED_KMH

---

## Giấy phép
Dự án nghiên cứu. Sử dụng cho mục đích học tập và nghiên cứu.
