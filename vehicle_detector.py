"""
============================================================
MODULE NHẬN DIỆN PHƯƠNG TIỆN (Vehicle Detector)
============================================================
Sử dụng mô hình YOLOv8 (Ultralytics) để nhận diện các loại
phương tiện giao thông trong khung hình video.
"""

import numpy as np
from ultralytics import YOLO
import torch
import config


class VehicleDetector:
    """
    Lớp bọc (Wrapper) cho mô hình YOLOv8.
    Chịu trách nhiệm:
      - Tải và khởi tạo mô hình YOLO
      - Thực hiện nhận diện (detection)
      - Thực hiện theo dõi (tracking) với ID duy nhất cho mỗi phương tiện
      - Lọc kết quả theo lớp phương tiện và ngưỡng tin cậy
    """

    def __init__(self):
        """Khởi tạo và tải mô hình YOLOv8."""
        # Auto-detect GPU
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        print(f"[Detector] Device: {self.device.upper()}"
              f"{' (GPU acceleration)' if self.device == 'cuda' else ' (no GPU)'}")

        print(f"[Detector] Đang tải mô hình {config.YOLO_MODEL}...")
        self.model = YOLO(config.YOLO_MODEL)
        if self.device == 'cuda':
            self.model.to('cuda')
        self.class_names = self.model.model.names
        print(f"[Detector] Tải mô hình thành công. Các lớp: {self.class_names}")

    def detect_and_track(self, frame):
        """
        Nhận diện và theo dõi phương tiện trong một khung hình.

        Args:
            frame (np.ndarray): Khung hình BGR từ OpenCV.

        Returns:
            list[Detection]: Danh sách các đối tượng Detection được nhận diện.
        """
        # Chạy YOLOv8 tracking (kết hợp detection + tracking trong 1 bước)
        results = self.model.track(
            source=frame,
            persist=True,                          # Giữ track ID xuyên suốt các frame
            classes=config.VEHICLE_CLASSES,         # Chỉ nhận diện phương tiện
            conf=config.CONFIDENCE_THRESHOLD,
            iou=config.IOU_THRESHOLD,
            imgsz=config.INPUT_SIZE,
            tracker=f"{config.TRACKER_TYPE}.yaml",  # botsort.yaml hoặc bytetrack.yaml
            verbose=False,
            show=False,
        )

        detections = []

        if results and len(results) > 0:
            result = results[0]  # Chỉ xử lý 1 ảnh tại 1 thời điểm

            if result.boxes is not None and len(result.boxes) > 0:
                boxes = result.boxes

                for i in range(len(boxes)):
                    # Lấy tọa độ bounding box [x1, y1, x2, y2]
                    bbox = boxes.xyxy[i].cpu().numpy().astype(int)
                    x1, y1, x2, y2 = bbox

                    # Lấy độ tin cậy
                    confidence = float(boxes.conf[i].cpu().numpy())

                    # Lấy lớp đối tượng
                    class_id = int(boxes.cls[i].cpu().numpy())

                    # Lấy Track ID (nếu có)
                    track_id = None
                    if boxes.id is not None:
                        track_id = int(boxes.id[i].cpu().numpy())

                    # Tính tâm (centroid) của bounding box
                    cx = (x1 + x2) // 2
                    cy = (y1 + y2) // 2

                    detection = Detection(
                        bbox=(x1, y1, x2, y2),
                        centroid=(cx, cy),
                        confidence=confidence,
                        class_id=class_id,
                        class_name=self.class_names.get(class_id, "Unknown"),
                        class_name_vi=config.VEHICLE_NAMES_VI.get(class_id, "Không xác định"),
                        track_id=track_id,
                    )
                    detections.append(detection)

        return detections


class Detection:
    """
    Lớp lưu trữ thông tin một đối tượng được nhận diện.

    Attributes:
        bbox (tuple):       Tọa độ bounding box (x1, y1, x2, y2).
        centroid (tuple):   Tọa độ tâm (cx, cy).
        confidence (float): Độ tin cậy của nhận diện (0-1).
        class_id (int):     Mã lớp đối tượng (theo COCO).
        class_name (str):   Tên lớp tiếng Anh.
        class_name_vi (str): Tên lớp tiếng Việt.
        track_id (int):     ID theo dõi duy nhất xuyên suốt video.
    """

    def __init__(self, bbox, centroid, confidence, class_id,
                 class_name, class_name_vi, track_id):
        self.bbox = bbox
        self.centroid = centroid
        self.confidence = confidence
        self.class_id = class_id
        self.class_name = class_name
        self.class_name_vi = class_name_vi
        self.track_id = track_id

    def __repr__(self):
        return (f"Detection(id={self.track_id}, class={self.class_name_vi}, "
                f"conf={self.confidence:.2f}, center={self.centroid})")
