"""
============================================================
MODULE GHI LOG DỮ LIỆU (Data Logger)
============================================================
Ghi lại toàn bộ dữ liệu hoạt động của hệ thống:
  - Log sự kiện từng xe qua vạch đếm (CSV)
  - Log thống kê tổng hợp theo thời gian
  - Lưu ảnh vi phạm tốc độ
"""

import os
import csv
import json
import time
from datetime import datetime
import cv2
import config


class DataLogger:
    """
    Ghi dữ liệu hoạt động ra file CSV và JSON.
    """

    def __init__(self):
        """Khởi tạo DataLogger, tạo các file log."""
        if not config.ENABLE_LOGGING:
            self.enabled = False
            return

        self.enabled = True
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # File CSV ghi từng sự kiện xe qua vạch
        self.crossing_log_path = os.path.join(
            config.LOG_DIR, f"crossing_log_{timestamp}.csv"
        )
        self._init_crossing_log()

        # File CSV ghi thống kê tổng hợp theo chu kỳ
        self.summary_log_path = os.path.join(
            config.LOG_DIR, f"summary_log_{timestamp}.csv"
        )
        self._init_summary_log()

        # File JSON ghi cấu hình đã sử dụng
        self.config_log_path = os.path.join(
            config.LOG_DIR, f"config_{timestamp}.json"
        )
        self._save_config()

        # Bộ đếm vi phạm
        self.violation_count = 0

        print(f"[Logger] Ghi log sự kiện tại: {self.crossing_log_path}")
        print(f"[Logger] Ghi log thống kê tại: {self.summary_log_path}")

    def _init_crossing_log(self):
        """Tạo file CSV ghi sự kiện xe qua vạch."""
        with open(self.crossing_log_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Thoi_gian",          # Timestamp
                "Frame",              # Số frame
                "Track_ID",           # ID phương tiện
                "Loai_xe",            # Loại xe (tiếng Việt)
                "Huong",              # Hướng di chuyển
                "Van_toc_kmh",        # Vận tốc (km/h)
                "Vach_dem",           # Vạch đếm (1 hoặc 2)
            ])

    def _init_summary_log(self):
        """Tạo file CSV ghi thống kê tổng hợp."""
        with open(self.summary_log_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Thoi_gian",
                "Tong_xe",
                "Xe_huong_xuong",
                "Xe_huong_len",
                "Dang_theo_doi",
                "Phan_loai_JSON",
                "Vi_pham_toc_do",
            ])

    def _save_config(self):
        """Lưu cấu hình hiện tại vào file JSON."""
        config_data = {
            "video_source": config.VIDEO_SOURCE,
            "yolo_model": config.YOLO_MODEL,
            "confidence_threshold": config.CONFIDENCE_THRESHOLD,
            "vehicle_classes": config.VEHICLE_CLASSES,
            "counting_line_ratio": config.COUNTING_LINE_RATIO,
            "meters_per_pixel": config.METERS_PER_PIXEL,
            "speed_warning_threshold": config.SPEED_WARNING_THRESHOLD,
            "speed_danger_threshold": config.SPEED_DANGER_THRESHOLD,
            "timestamp": datetime.now().isoformat(),
        }
        with open(self.config_log_path, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)

    def log_crossing_event(self, event):
        """
        Ghi một sự kiện xe qua vạch đếm.

        Args:
            event (dict): Thông tin sự kiện (từ VehicleCounter).
        """
        if not self.enabled:
            return

        with open(self.crossing_log_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                event["frame"],
                event["track_id"],
                event["class"],
                event["direction"],
                event["speed_kmh"],
                event["line"],
            ])

    def log_summary(self, stats, num_tracking):
        """
        Ghi thống kê tổng hợp (gọi định kỳ).

        Args:
            stats (dict):       Thống kê từ VehicleCounter.
            num_tracking (int): Số phương tiện đang theo dõi.
        """
        if not self.enabled:
            return

        with open(self.summary_log_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                stats["total"],
                stats["count_down"],
                stats["count_up"],
                num_tracking,
                json.dumps(stats["by_class"], ensure_ascii=False),
                self.violation_count,
            ])

    def save_violation_image(self, frame, track_id, speed, class_name):
        """
        Lưu ảnh chụp phương tiện vi phạm tốc độ.

        Args:
            frame (np.ndarray): Khung hình hiện tại.
            track_id (int):     ID phương tiện.
            speed (float):      Vận tốc vi phạm (km/h).
            class_name (str):   Loại xe.
        """
        if not self.enabled or not config.CAPTURE_SPEED_VIOLATION:
            return

        self.violation_count += 1
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        filename = f"violation_{timestamp}_ID{track_id}_{speed:.0f}kmh.jpg"
        filepath = os.path.join(config.VIOLATION_CAPTURE_DIR, filename)

        # Thêm thông tin vi phạm lên ảnh
        info_frame = frame.copy()
        text = f"VI PHAM TOC DO | ID:{track_id} | {class_name} | {speed:.0f} km/h"
        cv2.putText(info_frame, text, (10, 30),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2, cv2.LINE_AA)
        cv2.putText(info_frame, datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                     (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                     (255, 255, 255), 1, cv2.LINE_AA)

        cv2.imwrite(filepath, info_frame)
        print(f"[Logger] Lưu ảnh vi phạm: {filepath}")
