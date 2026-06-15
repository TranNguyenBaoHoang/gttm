"""
============================================================
MODULE ĐẾM PHƯƠNG TIỆN (Vehicle Counter)
============================================================
Đếm số lượng phương tiện đi qua các vạch đếm trên đường.
Hỗ trợ:
  - Đếm 2 chiều (lên/xuống)
  - Đếm theo từng loại phương tiện
  - Phát hiện thời điểm phương tiện cắt qua vạch
"""

from collections import defaultdict
import config


class VehicleCounter:
    """
    Đếm phương tiện khi chúng đi qua các đường đếm (counting lines).

    Thuật toán:
    1. Xác định vị trí vạch đếm dựa trên tỷ lệ % chiều cao khung hình.
    2. Với mỗi phương tiện có track_id, kiểm tra xem tâm (centroid) có
       nằm trong vùng lân cận của vạch đếm không (± tolerance).
    3. Nếu phương tiện chưa được đếm và tâm nằm trong vùng → đếm.
    4. Xác định hướng di chuyển dựa vào vị trí trước/sau.
    """

    def __init__(self, frame_height, frame_width):
        """
        Khởi tạo bộ đếm.

        Args:
            frame_height (int): Chiều cao khung hình (pixel).
            frame_width (int):  Chiều rộng khung hình (pixel).
        """
        self.frame_height = frame_height
        self.frame_width = frame_width

        # Vị trí vạch đếm chính (y pixel)
        self.line_y = int(frame_height * config.COUNTING_LINE_RATIO)

        # Vị trí vạch đếm phụ (cho chiều ngược lại)
        self.line_y_2 = int(frame_height * config.COUNTING_LINE_RATIO_2)

        # Đếm theo hướng
        self.count_down = 0      # Số xe đi xuống (qua vạch 1)
        self.count_up = 0        # Số xe đi lên (qua vạch 2)

        # Đếm theo loại phương tiện
        self.count_by_class = defaultdict(int)       # Tổng
        self.count_by_class_down = defaultdict(int)  # Hướng xuống
        self.count_by_class_up = defaultdict(int)    # Hướng lên

        # Danh sách sự kiện qua vạch (để ghi log)
        self.crossing_events = []

        # Tổng số xe đã đếm
        self.total_count = 0

    def update(self, tracked_vehicles, frame_number, frame_time):
        """
        Kiểm tra và đếm các phương tiện đi qua vạch.

        Args:
            tracked_vehicles (dict): Dictionary track_id -> TrackedVehicle.
            frame_number (int):      Số thứ tự khung hình hiện tại.
            frame_time (float):      Timestamp hiện tại.

        Returns:
            list[dict]: Danh sách các sự kiện qua vạch mới trong frame này.
        """
        new_events = []

        for tid, vehicle in tracked_vehicles.items():
            if len(vehicle.positions) < 2:
                continue

            # Lấy vị trí hiện tại và trước đó
            curr_y = vehicle.positions[-1][1]
            prev_y = vehicle.positions[-2][1]

            # ── Kiểm tra vạch đếm 1 (hướng đi xuống) ──
            if not vehicle.counted:
                if self._crossed_line(prev_y, curr_y, self.line_y):
                    vehicle.counted = True
                    vehicle.crossing_speed = vehicle.current_speed

                    if vehicle.direction == "down":
                        self.count_down += 1
                        self.count_by_class_down[vehicle.class_name_vi] += 1
                    else:
                        self.count_up += 1
                        self.count_by_class_up[vehicle.class_name_vi] += 1

                    self.count_by_class[vehicle.class_name_vi] += 1
                    self.total_count += 1

                    event = {
                        "frame": frame_number,
                        "time": frame_time,
                        "track_id": tid,
                        "class": vehicle.class_name_vi,
                        "direction": vehicle.direction,
                        "speed_kmh": round(vehicle.current_speed, 1),
                        "line": 1,
                    }
                    new_events.append(event)
                    self.crossing_events.append(event)

            # ── Kiểm tra vạch đếm 2 (hướng đi lên) ──
            if config.DUAL_LINE_COUNTING and not vehicle.counted_line2:
                if self._crossed_line(prev_y, curr_y, self.line_y_2):
                    vehicle.counted_line2 = True

                    if not vehicle.counted:
                        # Chỉ đếm nếu chưa đếm ở vạch 1
                        vehicle.crossing_speed = vehicle.current_speed

                        if vehicle.direction == "up":
                            self.count_up += 1
                            self.count_by_class_up[vehicle.class_name_vi] += 1
                        else:
                            self.count_down += 1
                            self.count_by_class_down[vehicle.class_name_vi] += 1

                        self.count_by_class[vehicle.class_name_vi] += 1
                        self.total_count += 1

                        event = {
                            "frame": frame_number,
                            "time": frame_time,
                            "track_id": tid,
                            "class": vehicle.class_name_vi,
                            "direction": vehicle.direction,
                            "speed_kmh": round(vehicle.current_speed, 1),
                            "line": 2,
                        }
                        new_events.append(event)
                        self.crossing_events.append(event)

        return new_events

    def _crossed_line(self, prev_y, curr_y, line_y):
        """
        Kiểm tra xem một điểm đã cắt qua vạch đếm giữa 2 frame liên tiếp.

        Thuật toán: Nếu prev_y và curr_y nằm ở 2 bên khác nhau của line_y
        (hoặc nằm trong vùng tolerance), thì coi là đã cắt qua.
        """
        tolerance = config.COUNTING_TOLERANCE
        # Kiểm tra nếu điểm hiện tại nằm trong vùng lân cận vạch
        if abs(curr_y - line_y) <= tolerance:
            # Và điểm trước đó ở bên kia vạch hoặc xa hơn
            if (prev_y < line_y - tolerance // 2 and curr_y >= line_y - tolerance) or \
               (prev_y > line_y + tolerance // 2 and curr_y <= line_y + tolerance):
                return True
        return False

    def get_statistics(self):
        """
        Trả về thống kê tổng hợp.

        Returns:
            dict: Thống kê đếm xe.
        """
        return {
            "total": self.total_count,
            "count_down": self.count_down,
            "count_up": self.count_up,
            "by_class": dict(self.count_by_class),
            "by_class_down": dict(self.count_by_class_down),
            "by_class_up": dict(self.count_by_class_up),
            "line_y": self.line_y,
            "line_y_2": self.line_y_2,
        }

    def get_line_coordinates(self):
        """Trả về tọa độ các vạch đếm để vẽ lên khung hình."""
        lines = [
            ((0, self.line_y), (self.frame_width, self.line_y)),
        ]
        if config.DUAL_LINE_COUNTING:
            lines.append(
                ((0, self.line_y_2), (self.frame_width, self.line_y_2)),
            )
        return lines
