"""
============================================================
MODULE HIỂN THỊ (Visualizer)
============================================================
Vẽ các thành phần trực quan lên khung hình video:
  - Bounding box + nhãn cho từng phương tiện
  - Vạch đếm xe
  - Quỹ đạo di chuyển (trajectory)
  - Bảng thống kê (dashboard overlay)
  - Cảnh báo tốc độ bằng màu sắc
"""

import cv2
import numpy as np
import config


class Visualizer:
    """
    Vẽ tất cả các yếu tố trực quan lên khung hình video.
    """

    def __init__(self, frame_width, frame_height):
        """
        Khởi tạo Visualizer.

        Args:
            frame_width (int):  Chiều rộng khung hình.
            frame_height (int): Chiều cao khung hình.
        """
        self.frame_width = frame_width
        self.frame_height = frame_height

        # Font chữ
        self.font = cv2.FONT_HERSHEY_SIMPLEX
        self.font_scale = 0.6
        self.font_thickness = 2

        # Bảng màu cho từng loại phương tiện
        self.class_colors = {
            2: (0, 255, 0),      # Ô tô → Xanh lá
            3: (255, 165, 0),    # Xe máy → Cam
            5: (255, 0, 255),    # Xe buýt → Hồng
            7: (0, 165, 255),    # Xe tải → Cam đậm
        }

    def draw_frame(self, frame, detections, tracked_vehicles, counter, fps_display):
        """
        Vẽ toàn bộ các thành phần lên khung hình.

        Args:
            frame (np.ndarray):          Khung hình gốc.
            detections (list[Detection]): Danh sách phát hiện.
            tracked_vehicles (dict):     Dictionary phương tiện đang theo dõi.
            counter (VehicleCounter):    Bộ đếm xe.
            fps_display (float):         FPS xử lý hiện tại.

        Returns:
            np.ndarray: Khung hình đã được vẽ.
        """
        # Vẽ trực tiếp lên frame (tránh copy ~2.8MB mỗi frame)

        # 1. Vẽ vạch đếm xe
        self._draw_counting_lines(frame, counter)

        # 2. Vẽ bounding box + nhãn cho từng phương tiện
        for det in detections:
            self._draw_detection(frame, det, tracked_vehicles)

        # 3. Vẽ quỹ đạo di chuyển
        if config.SHOW_TRAJECTORY:
            self._draw_trajectories(frame, tracked_vehicles)

        # 4. Vẽ bảng thống kê (Dashboard Overlay)
        if config.SHOW_DASHBOARD_OVERLAY:
            self._draw_dashboard(frame, counter, tracked_vehicles, fps_display)

        return frame

    def _draw_counting_lines(self, frame, counter):
        """Vẽ các vạch đếm xe lên khung hình."""
        lines = counter.get_line_coordinates()

        # Vạch 1 (chính) — vẽ trực tiếp (tránh copy frame ~2.8MB)
        if len(lines) >= 1:
            pt1, pt2 = lines[0]
            cv2.line(frame, pt1, pt2, config.COLOR_COUNTING_LINE, 3)
            # Nhãn
            cv2.putText(frame, "VACH DEM 1 (Xuong)",
                        (10, pt1[1] - 10), self.font, 0.5,
                        config.COLOR_COUNTING_LINE, 1, cv2.LINE_AA)

        # Vạch 2 (phụ)
        if len(lines) >= 2:
            pt1, pt2 = lines[1]
            cv2.line(frame, pt1, pt2, config.COLOR_COUNTING_LINE_2, 3)
            cv2.putText(frame, "VACH DEM 2 (Len)",
                        (10, pt1[1] - 10), self.font, 0.5,
                        config.COLOR_COUNTING_LINE_2, 1, cv2.LINE_AA)

    def _draw_detection(self, frame, detection, tracked_vehicles):
        """Vẽ bounding box, nhãn và vận tốc cho một phương tiện."""
        x1, y1, x2, y2 = detection.bbox
        tid = detection.track_id
        color = self.class_colors.get(detection.class_id, (0, 255, 0))

        # Vẽ bounding box
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

        # Chuẩn bị nhãn
        label_parts = []
        if tid is not None:
            label_parts.append(f"ID:{tid}")
        label_parts.append(detection.class_name_vi)
        label_parts.append(f"{detection.confidence:.0%}")

        label = " | ".join(label_parts)

        # Lấy vận tốc
        speed_text = ""
        speed_color = config.COLOR_SPEED_NORMAL
        if tid and tid in tracked_vehicles:
            vehicle = tracked_vehicles[tid]
            speed = vehicle.current_speed
            if speed >= config.MIN_SPEED_KMH:
                speed_text = f"{speed:.0f} km/h"

                if speed >= config.SPEED_DANGER_THRESHOLD:
                    speed_color = config.COLOR_SPEED_DANGER
                    # Vẽ border đỏ đậm cho xe quá tốc độ
                    cv2.rectangle(frame, (x1 - 2, y1 - 2),
                                  (x2 + 2, y2 + 2), config.COLOR_SPEED_DANGER, 3)
                elif speed >= config.SPEED_WARNING_THRESHOLD:
                    speed_color = config.COLOR_SPEED_WARNING

        # Vẽ nền cho nhãn (phía trên bbox)
        (label_w, label_h), _ = cv2.getTextSize(label, self.font,
                                                  self.font_scale, self.font_thickness)
        cv2.rectangle(frame, (x1, y1 - label_h - 10),
                       (x1 + label_w + 10, y1), color, -1)
        cv2.putText(frame, label, (x1 + 5, y1 - 5),
                     self.font, self.font_scale,
                     (0, 0, 0), self.font_thickness, cv2.LINE_AA)

        # Vẽ nhãn vận tốc (phía dưới bbox)
        if speed_text:
            (sw, sh), _ = cv2.getTextSize(speed_text, self.font,
                                           0.7, 2)
            cv2.rectangle(frame, (x1, y2),
                           (x1 + sw + 10, y2 + sh + 10), speed_color, -1)
            cv2.putText(frame, speed_text, (x1 + 5, y2 + sh + 5),
                         self.font, 0.7, (255, 255, 255), 2, cv2.LINE_AA)

    def _draw_trajectories(self, frame, tracked_vehicles):
        """Vẽ quỹ đạo di chuyển của các phương tiện."""
        for tid, vehicle in tracked_vehicles.items():
            positions = [(p[0], p[1]) for p in vehicle.positions]
            if len(positions) < 2:
                continue

            color = self.class_colors.get(vehicle.class_id, (0, 255, 0))

            # Vẽ đường nối các vị trí, với độ đậm tăng dần (mới → đậm hơn)
            for i in range(1, len(positions)):
                alpha = int(255 * (i / len(positions)))  # Tăng dần độ sáng
                thickness = max(1, int(3 * (i / len(positions))))
                pt1 = (int(positions[i - 1][0]), int(positions[i - 1][1]))
                pt2 = (int(positions[i][0]), int(positions[i][1]))
                # Điều chỉnh màu theo alpha
                faded_color = tuple(int(c * alpha / 255) for c in color)
                cv2.line(frame, pt1, pt2, faded_color, thickness)

    def _draw_dashboard(self, frame, counter, tracked_vehicles, fps_display):
        """Vẽ bảng thống kê tổng quan lên góc trên bên trái khung hình."""
        stats = counter.get_statistics()

        # Tạo overlay bán trong suốt (chỉ copy vùng panel, tránh copy toàn bộ frame)
        panel_w = 340
        panel_h = 260
        roi = frame[10:10 + panel_h, 10:10 + panel_w].copy()
        cv2.rectangle(roi, (0, 0), (panel_w, panel_h), (0, 0, 0), -1)
        cv2.addWeighted(roi, 0.65, frame[10:10 + panel_h, 10:10 + panel_w], 0.35, 0,
                        frame[10:10 + panel_h, 10:10 + panel_w])

        # Viền panel
        cv2.rectangle(frame, (10, 10), (10 + panel_w, 10 + panel_h),
                       (0, 200, 255), 2)

        # Tiêu đề
        y_offset = 38
        cv2.putText(frame, "HE THONG GIAM SAT GIAO THONG",
                     (20, y_offset), self.font, 0.55,
                     (0, 200, 255), 2, cv2.LINE_AA)

        # Kẻ ngang
        y_offset += 12
        cv2.line(frame, (20, y_offset), (10 + panel_w - 10, y_offset),
                  (0, 200, 255), 1)

        # Thống kê
        y_offset += 25
        info_lines = [
            f"Tong xe da dem:  {stats['total']}",
            f"  Huong xuong:   {stats['count_down']}",
            f"  Huong len:     {stats['count_up']}",
            f"Dang theo doi:   {len(tracked_vehicles)}",
        ]

        for line in info_lines:
            cv2.putText(frame, line, (20, y_offset),
                         self.font, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            y_offset += 22

        # Thống kê theo loại xe
        y_offset += 5
        cv2.putText(frame, "Phan loai:", (20, y_offset),
                     self.font, 0.5, (0, 200, 255), 1, cv2.LINE_AA)
        y_offset += 22

        for cls_name, count in stats["by_class"].items():
            cv2.putText(frame, f"  {cls_name}: {count}",
                         (20, y_offset), self.font, 0.45,
                         (200, 200, 200), 1, cv2.LINE_AA)
            y_offset += 20

        # FPS
        cv2.putText(frame, f"FPS: {fps_display:.1f}",
                     (10 + panel_w - 100, 10 + panel_h - 10),
                     self.font, 0.45, (0, 255, 0), 1, cv2.LINE_AA)

    def draw_speed_violation_alert(self, frame, detection, speed):
        """
        Vẽ cảnh báo đặc biệt khi phương tiện vượt quá tốc độ cho phép.
        """
        x1, y1, x2, y2 = detection.bbox
        # Nhấp nháy viền đỏ
        cv2.rectangle(frame, (x1 - 4, y1 - 4),
                       (x2 + 4, y2 + 4), (0, 0, 255), 4)
        alert_text = f"CANH BAO! {speed:.0f} km/h"
        (tw, th), _ = cv2.getTextSize(alert_text, self.font, 0.8, 2)
        cx = (x1 + x2) // 2 - tw // 2
        cv2.rectangle(frame, (cx - 5, y1 - th - 30),
                       (cx + tw + 5, y1 - 15), (0, 0, 255), -1)
        cv2.putText(frame, alert_text, (cx, y1 - 18),
                     self.font, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        return frame
