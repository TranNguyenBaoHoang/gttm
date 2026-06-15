"""
============================================================
MODULE ƯỚC TÍNH VẬN TỐC (Speed Estimator)
============================================================
Tính toán vận tốc của phương tiện dựa trên:
  - Độ dịch chuyển pixel giữa các khung hình liên tiếp
  - Hệ số quy đổi pixel → mét thực tế
  - FPS (Frames Per Second) của video
  - Làm mượt (smoothing) bằng trung bình trượt

Công thức:
  pixel_displacement = sqrt((x2-x1)² + (y2-y1)²)
  real_distance_m    = pixel_displacement × METERS_PER_PIXEL
  speed_m_per_s      = real_distance_m × FPS
  speed_km_per_h     = speed_m_per_s × 3.6
"""

import math
import numpy as np
import config


class SpeedEstimator:
    """
    Ước tính vận tốc phương tiện từ quỹ đạo di chuyển.
    """

    def __init__(self, fps):
        """
        Khởi tạo bộ ước tính vận tốc.

        Args:
            fps (float): Tốc độ khung hình của video (frames per second).
        """
        self.fps = fps if fps > 0 else 30.0
        self.meters_per_pixel = config.METERS_PER_PIXEL
        # Cache numpy weights để không tạo lại mỗi frame
        self._weight_cache = {}
        print(f"[Speed] FPS={self.fps:.1f}, "
              f"Meters/Pixel={self.meters_per_pixel}")

    def estimate(self, tracked_vehicles):
        """
        Tính vận tốc cho tất cả các phương tiện đang được theo dõi.

        Args:
            tracked_vehicles (dict): Dictionary track_id -> TrackedVehicle.
        """
        for tid, vehicle in tracked_vehicles.items():
            positions = vehicle.positions

            if len(positions) < 2:
                vehicle.current_speed = 0.0
                continue

            # Tính vận tốc tức thời từ 2 vị trí gần nhất
            x1, y1, t1 = positions[-2]
            x2, y2, t2 = positions[-1]

            # Khoảng cách pixel
            pixel_dist = math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)

            # Khoảng cách thực tế (mét)
            real_dist = pixel_dist * self.meters_per_pixel

            # Thời gian giữa 2 frame (giây)
            dt = t2 - t1
            if dt <= 0:
                dt = 1.0 / self.fps  # Fallback: sử dụng 1/FPS

            # Vận tốc (m/s → km/h)
            speed_mps = real_dist / dt
            speed_kmh = speed_mps * 3.6

            # Lọc nhiễu: bỏ các giá trị bất thường
            if speed_kmh > config.MAX_SPEED_KMH:
                speed_kmh = vehicle.current_speed  # Giữ giá trị cũ
            elif speed_kmh < config.MIN_SPEED_KMH:
                speed_kmh = 0.0

            # Thêm vào bộ đệm làm mượt
            vehicle.speeds.append(speed_kmh)

            # Tính trung bình trượt (Moving Average) để làm mượt
            if len(vehicle.speeds) > 0:
                # Sử dụng trung bình có trọng số (gần nhất = quan trọng nhất)
                n = len(vehicle.speeds)
                if n not in self._weight_cache:
                    self._weight_cache[n] = np.arange(1, n + 1, dtype=float)
                weighted_avg = np.average(list(vehicle.speeds), weights=self._weight_cache[n])
                vehicle.current_speed = round(weighted_avg, 1)
            else:
                vehicle.current_speed = 0.0

    def estimate_from_multiple_frames(self, positions, n_frames=None):
        """
        Ước tính vận tốc từ nhiều frame (chính xác hơn cho khoảng cách dài).

        Args:
            positions (list): Danh sách [(x, y, t), ...].
            n_frames (int):   Số frame để tính (mặc định: SPEED_SMOOTHING_FRAMES).

        Returns:
            float: Vận tốc ước tính (km/h).
        """
        if n_frames is None:
            n_frames = config.SPEED_SMOOTHING_FRAMES

        if len(positions) < n_frames + 1:
            n_frames = len(positions) - 1

        if n_frames < 1:
            return 0.0

        # Lấy vị trí đầu và cuối trong khoảng n_frames
        x1, y1, t1 = positions[-(n_frames + 1)]
        x2, y2, t2 = positions[-1]

        pixel_dist = math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
        real_dist = pixel_dist * self.meters_per_pixel

        dt = t2 - t1
        if dt <= 0:
            return 0.0

        speed_mps = real_dist / dt
        speed_kmh = speed_mps * 3.6

        if speed_kmh > config.MAX_SPEED_KMH:
            return 0.0

        return round(speed_kmh, 1)
