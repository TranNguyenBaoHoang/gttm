"""
============================================================
CẤU HÌNH HỆ THỐNG GIÁM SÁT GIAO THÔNG
============================================================
Tập trung tất cả tham số cấu hình vào một nơi duy nhất.
Người dùng chỉ cần chỉnh sửa file này để tùy biến hệ thống.
"""

import os

# ──────────────────────────────────────────────────────────
# 1. ĐƯỜNG DẪN & TÀI NGUYÊN
# ──────────────────────────────────────────────────────────
# Đường dẫn tới video đầu vào (hoặc 0 cho webcam)
VIDEO_SOURCE = "videos/video_test.mp4"

# Đường dẫn lưu video kết quả
OUTPUT_VIDEO = "output_result.avi"

# Thư mục lưu dữ liệu log
LOG_DIR = "logs"

# Model YOLOv8 (yolov8n.pt, yolov8s.pt, yolov8m.pt, yolov8l.pt, yolov8x.pt)
# n = nhanh nhất, x = chính xác nhất
YOLO_MODEL = "yolov8s.pt"

# ──────────────────────────────────────────────────────────
# 2. CẤU HÌNH NHẬN DIỆN (DETECTION)
# ──────────────────────────────────────────────────────────
# Ngưỡng tin cậy tối thiểu để nhận diện đối tượng (0.0 - 1.0)
CONFIDENCE_THRESHOLD = 0.35

# Ngưỡng IoU cho Non-Maximum Suppression
IOU_THRESHOLD = 0.5

# Các lớp đối tượng cần nhận diện (theo COCO dataset)
# 2: car, 3: motorcycle, 5: bus, 7: truck
VEHICLE_CLASSES = [2, 3, 5, 7]

# Tên tiếng Việt cho các lớp phương tiện
VEHICLE_NAMES_VI = {
    2: "Ô tô",
    3: "Xe máy",
    5: "Xe buýt",
    7: "Xe tải",
}

# Kích thước ảnh đầu vào cho YOLO (lớn hơn = chính xác hơn, chậm hơn)
INPUT_SIZE = 416

# ──────────────────────────────────────────────────────────
# 3. CẤU HÌNH THEO DÕI (TRACKING)
# ──────────────────────────────────────────────────────────
# Thuật toán tracking: "botsort" hoặc "bytetrack"
TRACKER_TYPE = "botsort"

# Số frame tối đa giữ track khi mất đối tượng
MAX_AGE = 30

# Số frame tối thiểu liên tiếp để xác nhận track
MIN_HITS = 3

# ──────────────────────────────────────────────────────────
# 4. CẤU HÌNH ĐƯỜNG ĐẾM XE (COUNTING LINE)
# ──────────────────────────────────────────────────────────
# Vị trí đường đếm xe (tỷ lệ % so với chiều cao khung hình)
# Ví dụ: 0.6 = đường kẻ ngang ở vị trí 60% từ trên xuống
COUNTING_LINE_RATIO = 0.6

# Phạm vi lân cận đường đếm (pixel) để xác nhận xe đã qua vạch
COUNTING_TOLERANCE = 40

# Hỗ trợ 2 vạch đếm cho 2 chiều khác nhau (True/False)
DUAL_LINE_COUNTING = True

# Vị trí vạch đếm thứ 2 (cho hướng ngược lại)
COUNTING_LINE_RATIO_2 = 0.4

# ──────────────────────────────────────────────────────────
# 5. CẤU HÌNH ƯỚC TÍNH VẬN TỐC (SPEED ESTIMATION)
# ──────────────────────────────────────────────────────────
# Hệ số quy đổi pixel sang mét (cần hiệu chỉnh theo camera)
# Đo bằng cách: biết khoảng cách thực tế giữa 2 điểm trên mặt đường,
# rồi đếm số pixel tương ứng trên video → METERS_PER_PIXEL = khoảng_cách / số_pixel
METERS_PER_PIXEL = 0.05

# Số frame dùng để tính trung bình vận tốc (chống nhiễu)
SPEED_SMOOTHING_FRAMES = 5

# Vận tốc tối đa hợp lý (km/h) - lọc nhiễu
MAX_SPEED_KMH = 200

# Vận tốc tối thiểu để hiển thị (km/h)
MIN_SPEED_KMH = 3

# ──────────────────────────────────────────────────────────
# 6. CẤU HÌNH HIỂN THỊ (VISUALIZATION)
# ──────────────────────────────────────────────────────────
# Hiển thị cửa sổ video kết quả
SHOW_VIDEO = True

# Kích thước cửa sổ hiển thị (width, height) hoặc None = giữ nguyên
DISPLAY_SIZE = (1280, 720)

# Hiển thị bảng thống kê trên video
SHOW_DASHBOARD_OVERLAY = True

# Hiển thị đường đi (trajectory) của phương tiện
SHOW_TRAJECTORY = True

# Số điểm tối đa trong đường đi
MAX_TRAJECTORY_POINTS = 50

# Màu sắc (BGR format)
COLOR_COUNTING_LINE = (0, 255, 255)       # Vàng
COLOR_COUNTING_LINE_2 = (255, 255, 0)     # Cyan
COLOR_BOUNDING_BOX = (0, 255, 0)          # Xanh lá
COLOR_TEXT = (255, 255, 255)              # Trắng
COLOR_SPEED_NORMAL = (0, 255, 0)          # Xanh (tốc độ bình thường)
COLOR_SPEED_WARNING = (0, 165, 255)       # Cam (tốc độ cao)
COLOR_SPEED_DANGER = (0, 0, 255)          # Đỏ (tốc độ nguy hiểm)

# Ngưỡng cảnh báo vận tốc (km/h)
SPEED_WARNING_THRESHOLD = 60
SPEED_DANGER_THRESHOLD = 80

# ──────────────────────────────────────────────────────────
# 7. CẤU HÌNH WEB DASHBOARD
# ──────────────────────────────────────────────────────────
DASHBOARD_HOST = "0.0.0.0"
DASHBOARD_PORT = 5000
# Cập nhật dashboard mỗi N frame
DASHBOARD_UPDATE_INTERVAL = 10

# ── Cấu hình HLS Streaming (H.264 qua ffmpeg) ──
HLS_ENABLED = True              # Bật HLS (False = dùng MJPEG cũ)
HLS_SEGMENT_DURATION = 1        # Độ dài mỗi segment (giây) — ngắn = ít latency
HLS_LIST_SIZE = 4               # Số segment giữ trong playlist
HLS_OUTPUT_DIR = "static/hls"   # Thư mục chứa HLS files

# ── Tối ưu hiệu năng (Performance Tuning) ──
# Chỉ chạy detection mỗi N frame (frame giữa dùng kết quả cũ)
# 1 = xử lý mọi frame, 2 = bỏ 1 frame, 3 = bỏ 2 frame
PROCESS_EVERY_N_FRAMES = 2
# Đọc/ghi video trong thread riêng (giảm blocking main loop)
THREADED_VIDEO_READ = True
THREADED_VIDEO_WRITE = True

# ──────────────────────────────────────────────────────────
# 8. CẤU HÌNH GHI LOG
# ──────────────────────────────────────────────────────────
# Bật/tắt ghi log
ENABLE_LOGGING = True

# Ghi log chi tiết từng phương tiện khi qua vạch
LOG_VEHICLE_CROSSING = True

# Ghi ảnh chụp khi phát hiện vi phạm tốc độ
CAPTURE_SPEED_VIOLATION = True
VIOLATION_CAPTURE_DIR = "violations"

# Tạo thư mục nếu chưa tồn tại
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(VIOLATION_CAPTURE_DIR, exist_ok=True)
