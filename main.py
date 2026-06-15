"""
============================================================
CHƯƠNG TRÌNH CHÍNH - HỆ THỐNG GIÁM SÁT GIAO THÔNG
============================================================
File khởi chạy chính, kết nối tất cả các module:
  1. VehicleDetector  → Nhận diện phương tiện (YOLOv8)
  2. VehicleTracker   → Theo dõi & quản lý quỹ đạo
  3. VehicleCounter   → Đếm xe qua vạch
  4. SpeedEstimator   → Ước tính vận tốc
  5. Visualizer       → Hiển thị trực quan
  6. DataLogger       → Ghi log dữ liệu
  7. Dashboard        → Web dashboard thời gian thực

Cách chạy:
  python main.py                      → Xử lý video mặc định
  python main.py --source video.mp4   → Chỉ định video
  python main.py --source 0           → Dùng webcam
  python main.py --no-dashboard       → Không bật web dashboard
  python main.py --no-display         → Không hiển thị cửa sổ video
"""

import sys
import os
import time
import argparse
import threading
import cv2

import config
from vehicle_detector import VehicleDetector
from vehicle_tracker import VehicleTrackerManager
from vehicle_counter import VehicleCounter
from speed_estimator import SpeedEstimator
from visualizer import Visualizer
from data_logger import DataLogger
from video_io import ThreadedVideoCapture, ThreadedVideoWriter
import dashboard


def choose_video_file():
    """
    Mở hộp thoại chọn file video.
    Trả về đường dẫn file đã chọn, hoặc None nếu hủy.
    """
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()  # Ẩn cửa sổ chính
        root.attributes('-topmost', True)  # Đưa dialog lên trên cùng

        # Thư mục mặc định: thư mục videos/ trong project
        default_dir = os.path.join(os.path.dirname(__file__), "videos")
        if not os.path.exists(default_dir):
            default_dir = os.path.dirname(__file__)

        file_path = filedialog.askopenfilename(
            title="Chọn video để phân tích",
            initialdir=default_dir,
            filetypes=[
                ("Video files", "*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.webm"),
                ("MP4", "*.mp4"),
                ("AVI", "*.avi"),
                ("Tất cả", "*.*"),
            ],
        )
        root.destroy()
        return file_path if file_path else None

    except Exception as e:
        print(f"[Cảnh báo] Không thể mở hộp thoại chọn file: {e}")
        return None


def parse_arguments():
    """Phân tích tham số dòng lệnh."""
    parser = argparse.ArgumentParser(
        description="Hệ thống Giám sát Đếm số lượng xe và Vận tốc phương tiện"
    )
    parser.add_argument(
        "--source", type=str, default=None,
        help="Đường dẫn video hoặc '0' cho webcam (mặc định: mở hộp thoại chọn file)"
    )
    parser.add_argument(
        "--model", type=str, default=None,
        help="Model YOLOv8 (vd: yolov8n.pt, yolov8s.pt, yolov8m.pt)"
    )
    parser.add_argument(
        "--no-dashboard", action="store_true",
        help="Không khởi chạy web dashboard"
    )
    parser.add_argument(
        "--no-display", action="store_true",
        help="Không hiển thị cửa sổ video (chỉ xử lý nền)"
    )
    parser.add_argument(
        "--output", type=str, default=None,
        help="Đường dẫn lưu video kết quả"
    )
    return parser.parse_args()


def main():
    """Hàm chính điều phối toàn bộ hệ thống."""
    args = parse_arguments()

    # Xác định nguồn video
    if args.source:
        # Ưu tiên tham số dòng lệnh
        config.VIDEO_SOURCE = int(args.source) if args.source.isdigit() else args.source
    else:
        # Mở hộp thoại chọn file
        print("[Main] Đang mở hộp thoại chọn video...")
        chosen = choose_video_file()
        if chosen:
            config.VIDEO_SOURCE = chosen
        else:
            print("[Main] Không chọn file nào. Sử dụng video mặc định:", config.VIDEO_SOURCE)

    if args.model:
        config.YOLO_MODEL = args.model
    if args.no_display:
        config.SHOW_VIDEO = False
    if args.output:
        config.OUTPUT_VIDEO = args.output

    print("=" * 60)
    print("  HỆ THỐNG GIÁM SÁT GIAO THÔNG")
    print("  Đếm số lượng xe & Ước tính vận tốc phương tiện")
    print("=" * 60)
    print(f"  Video nguồn:  {config.VIDEO_SOURCE}")
    print(f"  Model YOLO:   {config.YOLO_MODEL}")
    print(f"  Hiển thị:     {'Có' if config.SHOW_VIDEO else 'Không'}")
    print("=" * 60)

    # ── 1. Khởi tạo Video Capture ──
    print("\n[Main] Đang mở video nguồn...")
    if config.THREADED_VIDEO_READ:
        try:
            cap = ThreadedVideoCapture(config.VIDEO_SOURCE)
            print("[Main] ✓ Sử dụng Threaded Video Capture")
        except ValueError as e:
            print(f"[LỖI] {e}")
            sys.exit(1)
    else:
        cap = cv2.VideoCapture(config.VIDEO_SOURCE)
        if not cap.isOpened():
            print(f"[LỖI] Không thể mở video: {config.VIDEO_SOURCE}")
            sys.exit(1)

    # Lấy thông tin video
    frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    if fps <= 0:
        fps = 30.0  # Mặc định cho webcam

    print(f"[Main] Video: {frame_width}x{frame_height} @ {fps:.1f} FPS")
    if total_frames > 0:
        duration = total_frames / fps
        print(f"[Main] Tổng: {total_frames} frame ({duration:.1f} giây)")
    print(f"[Main] Frame skip: xử lý mỗi {config.PROCESS_EVERY_N_FRAMES} frame")

    # ── 2. Khởi tạo VideoWriter (lưu kết quả) ──
    if config.THREADED_VIDEO_WRITE:
        video_writer = ThreadedVideoWriter(
            config.OUTPUT_VIDEO,
            cv2.VideoWriter_fourcc(*'XVID'),
            fps,
            (frame_width, frame_height),
        )
        print("[Main] ✓ Sử dụng Threaded Video Writer")
    else:
        video_writer = cv2.VideoWriter(
            config.OUTPUT_VIDEO,
            cv2.VideoWriter_fourcc(*'XVID'),
            fps,
            (frame_width, frame_height),
        )

    # ── 3. Khởi tạo các Module ──
    print("\n[Main] Khởi tạo các module...")
    detector = VehicleDetector()
    tracker_manager = VehicleTrackerManager()
    counter = VehicleCounter(frame_height, frame_width)
    speed_estimator = SpeedEstimator(fps)
    visualizer = Visualizer(frame_width, frame_height)
    data_logger = DataLogger()

    print(f"[Main] Vạch đếm 1 tại y={counter.line_y} (ratio={config.COUNTING_LINE_RATIO})")
    if config.DUAL_LINE_COUNTING:
        print(f"[Main] Vạch đếm 2 tại y={counter.line_y_2} (ratio={config.COUNTING_LINE_RATIO_2})")

    # ── 4. Khởi chạy Web Dashboard ──
    if not args.no_dashboard:
        dashboard_thread = threading.Thread(target=dashboard.start_dashboard, daemon=True)
        dashboard_thread.start()
        dashboard.init_hls_streamer(frame_width, frame_height, fps)
        print(f"\n[Main] Dashboard: http://localhost:{config.DASHBOARD_PORT}")

    # ── 5. Vòng lặp xử lý chính ──
    print("\n[Main] ▶ Bắt đầu xử lý video...")
    print("[Main]   Nhấn 'Q' để dừng | 'P' để tạm dừng\n")

    frame_count = 0
    start_time = time.time()
    fps_display = 0.0
    fps_timer = time.time()
    fps_frame_counter = 0
    paused = False
    last_detections = []  # Cache kết quả detection cho frame skipping

    try:
        while cap.isOpened():
            # Kiểm tra tạm dừng
            if paused:
                key = cv2.waitKey(100) & 0xFF
                if key == ord('p') or key == ord('P'):
                    paused = False
                    print("[Main] ▶ Tiếp tục...")
                elif key == ord('q') or key == ord('Q'):
                    break
                continue

            # Đọc frame
            success, frame = cap.read()
            if not success:
                print("[Main] ■ Đã đọc hết video.")
                break

            frame_count += 1
            current_time = frame_count / fps

            # ── Bước 1: Nhận diện & Theo dõi (chỉ mỗi N frame) ──
            if frame_count % config.PROCESS_EVERY_N_FRAMES == 0:
                detections = detector.detect_and_track(frame)
                last_detections = detections
            else:
                detections = last_detections  # Dùng kết quả cũ

            # ── Bước 2: Cập nhật Tracker Manager ──
            tracked_vehicles = tracker_manager.update(detections, current_time)

            # ── Bước 3: Ước tính Vận tốc ──
            speed_estimator.estimate(tracked_vehicles)

            # ── Bước 4: Đếm xe qua vạch ──
            new_events = counter.update(tracked_vehicles, frame_count, current_time)

            # ── Bước 5: Ghi log sự kiện ──
            for event in new_events:
                data_logger.log_crossing_event(event)
                print(f"  🚗 #{event['track_id']} | {event['class']} | "
                      f"{event['direction']} | {event['speed_kmh']} km/h")

                # Kiểm tra vi phạm tốc độ
                if event['speed_kmh'] >= config.SPEED_DANGER_THRESHOLD:
                    data_logger.save_violation_image(
                        frame, event['track_id'],
                        event['speed_kmh'], event['class']
                    )

            # ── Bước 6: Tính FPS xử lý ──
            fps_frame_counter += 1
            if current_time - fps_timer >= 1.0:
                fps_display = fps_frame_counter / (current_time - fps_timer)
                fps_frame_counter = 0
                fps_timer = current_time

                # Ghi log thống kê định kỳ (mỗi giây)
                stats = counter.get_statistics()
                data_logger.log_summary(stats, len(tracked_vehicles))

            # ── Bước 7: Vẽ hiển thị ──
            display_frame = visualizer.draw_frame(
                frame, detections, tracked_vehicles, counter, fps_display
            )

            # Vẽ cảnh báo vi phạm tốc độ
            for det in detections:
                if det.track_id and det.track_id in tracked_vehicles:
                    v = tracked_vehicles[det.track_id]
                    if v.current_speed >= config.SPEED_DANGER_THRESHOLD:
                        display_frame = visualizer.draw_speed_violation_alert(
                            display_frame, det, v.current_speed
                        )

            # Thanh tiến trình
            if total_frames > 0:
                progress = frame_count / total_frames
                bar_y = frame_height - 6
                bar_width = int(frame_width * progress)
                cv2.rectangle(display_frame, (0, bar_y),
                              (bar_width, frame_height), (0, 200, 255), -1)

            # Lưu video
            video_writer.write(display_frame)

            # ── Bước 7b: Gửi frame lên Web Dashboard ──
            if not args.no_dashboard:
                dashboard.update_frame(display_frame)

            # Hiển thị
            if config.SHOW_VIDEO:
                if config.DISPLAY_SIZE:
                    show_frame = cv2.resize(display_frame, config.DISPLAY_SIZE)
                else:
                    show_frame = display_frame
                cv2.imshow("He thong Giam sat Giao thong", show_frame)

                key = cv2.waitKey(1) & 0xFF
                if key == ord('q') or key == ord('Q'):
                    print("[Main] ■ Dừng bởi người dùng.")
                    break
                elif key == ord('p') or key == ord('P'):
                    paused = True
                    print("[Main] ⏸ Tạm dừng... Nhấn P để tiếp tục.")

            # ── Bước 8: Cập nhật Dashboard ──
            if not args.no_dashboard and frame_count % config.DASHBOARD_UPDATE_INTERVAL == 0:
                stats = counter.get_statistics()
                dashboard.update_dashboard(
                    stats=stats,
                    num_tracking=len(tracked_vehicles),
                    fps=fps_display,
                    frame_count=frame_count,
                    new_events=new_events,
                    violation_count=data_logger.violation_count if data_logger.enabled else 0,
                )

    except KeyboardInterrupt:
        print("\n[Main] ■ Dừng bởi Ctrl+C.")

    # ── 6. Kết thúc ──
    dashboard.stop_hls_streamer()
    elapsed = time.time() - start_time
    cap.release()
    video_writer.release()
    cv2.destroyAllWindows()

    # In báo cáo tổng kết
    stats = counter.get_statistics()
    print("\n" + "=" * 60)
    print("  BÁO CÁO TỔNG KẾT")
    print("=" * 60)
    print(f"  Thời gian xử lý:    {elapsed:.1f} giây")
    print(f"  Tổng frame:          {frame_count}")
    print(f"  FPS trung bình:      {frame_count / elapsed:.1f}" if elapsed > 0 else "")
    print(f"  Tổng xe đã đếm:     {stats['total']}")
    print(f"    ↓ Hướng xuống:     {stats['count_down']}")
    print(f"    ↑ Hướng lên:       {stats['count_up']}")
    print(f"  Phân loại:")
    for cls_name, count in stats['by_class'].items():
        print(f"    {cls_name}:  {count}")
    if data_logger.enabled:
        print(f"  Vi phạm tốc độ:     {data_logger.violation_count}")
        print(f"  File log sự kiện:    {data_logger.crossing_log_path}")
        print(f"  File log thống kê:   {data_logger.summary_log_path}")
    print(f"  Video kết quả:       {config.OUTPUT_VIDEO}")
    print("=" * 60)


if __name__ == "__main__":
    main()
