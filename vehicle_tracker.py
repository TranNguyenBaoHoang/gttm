"""
============================================================
MODULE THEO DÕI & QUẢN LÝ PHƯƠNG TIỆN (Vehicle Tracker)
============================================================
Quản lý lịch sử di chuyển (trajectory) của từng phương tiện,
lưu trữ thông tin qua nhiều khung hình liên tiếp.
"""

import time
from collections import defaultdict, deque
import config


class TrackedVehicle:
    """
    Lưu trữ toàn bộ thông tin lịch sử của một phương tiện được theo dõi.

    Attributes:
        track_id (int):         ID duy nhất của phương tiện.
        class_id (int):         Mã lớp phương tiện.
        class_name_vi (str):    Tên loại phương tiện (tiếng Việt).
        positions (deque):      Danh sách các vị trí tâm [(cx, cy, timestamp), ...].
        speeds (deque):         Danh sách các giá trị vận tốc tức thời (km/h).
        current_speed (float):  Vận tốc hiện tại đã làm mượt (km/h).
        counted (bool):         Đã được đếm qua vạch chưa.
        counted_line2 (bool):   Đã được đếm qua vạch 2 chưa.
        direction (str):        Hướng di chuyển ("down" / "up" / "unknown").
        first_seen (float):     Thời điểm phát hiện lần đầu.
        last_seen (float):      Thời điểm phát hiện gần nhất.
        crossing_speed (float): Vận tốc tại thời điểm qua vạch đếm (km/h).
    """

    def __init__(self, track_id, class_id, class_name_vi, start_time=None):
        self.track_id = track_id
        self.class_id = class_id
        self.class_name_vi = class_name_vi
        self.positions = deque(maxlen=config.MAX_TRAJECTORY_POINTS)
        self.speeds = deque(maxlen=config.SPEED_SMOOTHING_FRAMES)
        self.current_speed = 0.0
        self.counted = False
        self.counted_line2 = False
        self.direction = "unknown"
        t = start_time if start_time is not None else time.time()
        self.first_seen = t
        self.last_seen = t
        self.crossing_speed = 0.0


class VehicleTrackerManager:
    """
    Quản lý tập hợp tất cả các phương tiện đang được theo dõi.
    Chịu trách nhiệm:
      - Cập nhật vị trí mới cho từng phương tiện
      - Tính toán hướng di chuyển
      - Lưu trữ lịch sử di chuyển (trajectory)
    """

    def __init__(self):
        # Dictionary: track_id -> TrackedVehicle
        self.vehicles = {}
        # Thống kê tổng
        self.total_vehicles_seen = 0

    def update(self, detections, frame_time):
        """
        Cập nhật trạng thái tracking từ danh sách detection mới.

        Args:
            detections (list[Detection]): Danh sách đối tượng phát hiện được.
            frame_time (float):           Thời gian hiện tại (timestamp).

        Returns:
            dict: Dictionary track_id -> TrackedVehicle (đã cập nhật).
        """
        active_ids = set()

        for det in detections:
            if det.track_id is None:
                continue

            tid = det.track_id
            active_ids.add(tid)

            if tid not in self.vehicles:
                # Phương tiện mới xuất hiện
                self.vehicles[tid] = TrackedVehicle(
                    track_id=tid,
                    class_id=det.class_id,
                    class_name_vi=det.class_name_vi,
                    start_time=frame_time
                )
                self.total_vehicles_seen += 1

            vehicle = self.vehicles[tid]
            vehicle.positions.append((det.centroid[0], det.centroid[1], frame_time))
            vehicle.last_seen = frame_time

            # Xác định hướng di chuyển (dựa vào thay đổi tọa độ y)
            if len(vehicle.positions) >= 2:
                prev_y = vehicle.positions[-2][1]
                curr_y = vehicle.positions[-1][1]
                if curr_y > prev_y:
                    vehicle.direction = "down"   # Đi xuống (xa camera)
                elif curr_y < prev_y:
                    vehicle.direction = "up"     # Đi lên (gần camera)

        # Dọn dẹp các track quá cũ (không còn xuất hiện)
        stale_ids = []
        for tid, vehicle in self.vehicles.items():
            if tid not in active_ids:
                if frame_time - vehicle.last_seen > 2.0:  # Quá 2 giây
                    stale_ids.append(tid)

        for tid in stale_ids:
            del self.vehicles[tid]

        return self.vehicles

    def get_vehicle(self, track_id):
        """Lấy thông tin một phương tiện theo track_id."""
        return self.vehicles.get(track_id)

    def get_all_active(self):
        """Lấy tất cả phương tiện đang được theo dõi."""
        return self.vehicles

    def get_trajectory(self, track_id):
        """Lấy quỹ đạo (danh sách tọa độ) của một phương tiện."""
        vehicle = self.vehicles.get(track_id)
        if vehicle:
            return [(p[0], p[1]) for p in vehicle.positions]
        return []
