"""
============================================================
WEB DASHBOARD - GIÁM SÁT THỜI GIAN THỰC (v3 - HLS + MJPEG)
============================================================
Dashboard web sử dụng Flask + Server-Sent Events (SSE) + HLS Stream
để hiển thị video trực tiếp và thông tin giám sát giao thông thời gian thực.

Video được encode H.264 qua ffmpeg → HLS segments → trình duyệt GPU decode.
Fallback về MJPEG nếu ffmpeg không khả dụng.

Truy cập: http://localhost:5000
"""

import json
import time
import threading
import subprocess
import queue
import os
import glob
import cv2
from datetime import datetime
from flask import Flask, Response, render_template, jsonify, send_file
import config

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static",
)

# ─── Dữ liệu chia sẻ giữa main process và web server ───
dashboard_data = {
    "total_count": 0,
    "count_down": 0,
    "count_up": 0,
    "active_tracking": 0,
    "by_class": {},
    "by_class_down": {},
    "by_class_up": {},
    "recent_events": [],
    "speed_history": [],
    "fps": 0.0,
    "frame_count": 0,
    "start_time": time.time(),
    "violations": 0,
    "avg_speed": 0.0,
    "max_speed": 0.0,
    "last_updated": datetime.now().isoformat(),
}

# Lock để đồng bộ
data_lock = threading.Lock()

# ─── Buffer khung hình cho MJPEG fallback ────────────────
# Dùng Event thay vì lock để giảm contention và tránh giựt
_current_frame_bytes = None       # JPEG bytes sẵn sàng gửi (immutable, an toàn đọc không lock)
_frame_event = threading.Event()  # Báo hiệu có frame mới → generator thức dậy ngay


# ═══════════════════════════════════════════════════════════
# HLS STREAMER - H.264 Encoding via ffmpeg subprocess
# ═══════════════════════════════════════════════════════════

class HLSStreamer:
    """
    Quản lý ffmpeg subprocess để encode H.264 và output HLS segments.

    Flow: Main loop gửi raw BGR frames → ffmpeg encode H.264 → output .ts + .m3u8
    Browser load .m3u8 → GPU hardware decode → video mượt mà.
    """

    def __init__(self, width, height, fps, output_dir):
        self.width = width
        self.height = height
        self.fps = fps
        self.output_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), output_dir
        )
        self.process = None
        self.active = False
        self._frame_queue = queue.Queue(maxsize=3)
        self._writer_thread = None

        # Tạo thư mục output
        os.makedirs(self.output_dir, exist_ok=True)

        # Cleanup segments cũ từ lần chạy trước
        self._cleanup_segments()

        # Khởi động ffmpeg
        self._start_ffmpeg()

    def _start_ffmpeg(self):
        """Khởi động ffmpeg subprocess cho HLS encoding."""
        playlist_path = os.path.join(self.output_dir, 'stream.m3u8')
        segment_path = os.path.join(self.output_dir, 'seg_%05d.ts')

        cmd = [
            'ffmpeg',
            '-y',                          # Ghi đè output
            '-f', 'rawvideo',              # Input format: raw video
            '-vcodec', 'rawvideo',
            '-pix_fmt', 'bgr24',           # OpenCV BGR format
            '-s', f'{self.width}x{self.height}',
            '-r', str(self.fps),           # Input FPS
            '-i', '-',                     # Đọc từ stdin
            # ── H.264 Encoding ──
            '-c:v', 'libx264',
            '-preset', 'ultrafast',        # Nhanh nhất (real-time)
            '-tune', 'zerolatency',        # Tối ưu cho streaming
            '-profile:v', 'baseline',      # Tương thích tối đa
            '-level', '3.1',
            '-g', str(int(self.fps * 1)),  # Keyframe mỗi 1 giây
            '-sc_threshold', '0',          # Tắt scene change detection
            '-b:v', '2500k',              # Target bitrate
            '-maxrate', '3000k',
            '-bufsize', '6000k',
            '-pix_fmt', 'yuv420p',         # Pixel format chuẩn
            # ── HLS Output ──
            '-f', 'hls',
            '-hls_time', str(config.HLS_SEGMENT_DURATION),
            '-hls_list_size', str(config.HLS_LIST_SIZE),
            '-hls_flags', 'delete_segments+append_list+omit_endlist+temp_file',
            '-hls_segment_type', 'mpegts',
            '-hls_segment_filename', segment_path,
            playlist_path,
        ]

        try:
            # bufsize = 2 frames raw data để tránh blocking
            buf = self.width * self.height * 3 * 2
            self.process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                bufsize=buf,
            )
            self.active = True
            # Khởi động writer thread cho non-blocking write
            self._writer_thread = threading.Thread(
                target=self._writer_loop, daemon=True
            )
            self._writer_thread.start()
            print(f"[HLS] ✓ ffmpeg started: {self.width}x{self.height} "
                  f"@ {self.fps}fps")
            print(f"[HLS]   Output: {playlist_path}")
        except FileNotFoundError:
            print("[HLS] ⚠ ffmpeg không tìm thấy! Sử dụng MJPEG fallback.")
            print("[HLS]   Cài ffmpeg: winget install ffmpeg "
                  "hoặc https://ffmpeg.org")
            self.active = False
        except Exception as e:
            print(f"[HLS] ⚠ Lỗi khởi động ffmpeg: {e}. "
                  f"Sử dụng MJPEG fallback.")
            self.active = False

    def write_frame(self, frame):
        """Đưa frame vào queue (non-blocking). Drop frame cũ nếu queue đầy."""
        if not self.active or self.process is None:
            return False
        try:
            data = frame.tobytes()
            try:
                self._frame_queue.put_nowait(data)
            except queue.Full:
                # Drop frame cũ nhất, thêm frame mới
                try:
                    self._frame_queue.get_nowait()
                except queue.Empty:
                    pass
                try:
                    self._frame_queue.put_nowait(data)
                except queue.Full:
                    pass
            return True
        except Exception:
            return False

    def _writer_loop(self):
        """Background thread: ghi data từ queue vào ffmpeg stdin pipe."""
        while self.active:
            try:
                data = self._frame_queue.get(timeout=1.0)
                if self.process and self.process.stdin:
                    self.process.stdin.write(data)
            except queue.Empty:
                continue
            except (BrokenPipeError, OSError):
                print("[HLS] ⚠ ffmpeg pipe broken trong writer thread.")
                self.active = False
                break
            except Exception:
                break

    def stop(self):
        """Dừng ffmpeg subprocess."""
        self.active = False  # Signal writer thread to stop
        if self._writer_thread and self._writer_thread.is_alive():
            self._writer_thread.join(timeout=3)
        if self.process:
            try:
                self.process.stdin.close()
                self.process.wait(timeout=5)
            except Exception:
                self.process.kill()
            self.process = None

    def cleanup(self):
        """Dừng ffmpeg và xóa segment files."""
        self.stop()
        self._cleanup_segments()

    def _cleanup_segments(self):
        """Xóa các file HLS segment cũ."""
        for pattern in ('*.ts', '*.m3u8', '*.tmp'):
            for f in glob.glob(os.path.join(self.output_dir, pattern)):
                try:
                    os.remove(f)
                except OSError:
                    pass


# ─── HLS Streamer instance (global) ──────────────────────
_hls_streamer = None


def init_hls_streamer(width, height, fps):
    """
    Khởi tạo HLS streamer. Gọi từ main.py sau khi mở video.

    Args:
        width: Chiều rộng video gốc
        height: Chiều cao video gốc
        fps: FPS video gốc
    """
    global _hls_streamer

    if not config.HLS_ENABLED:
        print("[HLS] HLS bị tắt trong config. Sử dụng MJPEG.")
        return

    # Giới hạn kích thước stream
    max_w = 1280
    if width > max_w:
        scale = max_w / width
        stream_w = max_w
        stream_h = int(height * scale)
    else:
        stream_w = width
        stream_h = height

    # H.264 yêu cầu kích thước chẵn
    stream_w = stream_w - (stream_w % 2)
    stream_h = stream_h - (stream_h % 2)

    _hls_streamer = HLSStreamer(stream_w, stream_h, fps, config.HLS_OUTPUT_DIR)


def stop_hls_streamer():
    """Dừng HLS streamer và cleanup. Gọi khi kết thúc chương trình."""
    global _hls_streamer
    if _hls_streamer:
        _hls_streamer.cleanup()
        _hls_streamer = None
        print("[HLS] ✓ Đã dừng và cleanup.")


def update_frame(frame):
    """
    Cập nhật khung hình mới nhất để stream lên web.
    Được gọi từ main loop mỗi frame.

    Hỗ trợ 2 mode song song:
      - HLS: Ghi raw frame vào ffmpeg stdin → H.264 encode → HLS segments
      - MJPEG (fallback): Encode JPEG → gửi qua multipart HTTP

    Args:
        frame (np.ndarray): Khung hình BGR đã được vẽ overlay.
    """
    global _current_frame_bytes

    h, w = frame.shape[:2]

    # ── HLS: Ghi frame vào ffmpeg pipe ──
    if _hls_streamer and _hls_streamer.active:
        stream_w = _hls_streamer.width
        stream_h = _hls_streamer.height
        if w != stream_w or h != stream_h:
            hls_frame = cv2.resize(frame, (stream_w, stream_h),
                                   interpolation=cv2.INTER_AREA)
        else:
            hls_frame = frame
        _hls_streamer.write_frame(hls_frame)

    # ── MJPEG fallback: Encode JPEG ──
    max_stream_width = 1280
    if w > max_stream_width:
        scale = max_stream_width / w
        new_w = max_stream_width
        new_h = int(h * scale)
        frame = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)

    _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    _current_frame_bytes = buffer.tobytes()

    # Báo hiệu có frame mới → MJPEG generator thức dậy ngay
    _frame_event.set()


def update_dashboard(stats, num_tracking, fps, frame_count,
                     new_events=None, violation_count=0):
    """
    Cập nhật dữ liệu cho dashboard (được gọi từ main loop).
    """
    with data_lock:
        dashboard_data["total_count"] = stats["total"]
        dashboard_data["count_down"] = stats["count_down"]
        dashboard_data["count_up"] = stats["count_up"]
        dashboard_data["active_tracking"] = num_tracking
        dashboard_data["by_class"] = stats["by_class"]
        dashboard_data["by_class_down"] = stats.get("by_class_down", {})
        dashboard_data["by_class_up"] = stats.get("by_class_up", {})
        dashboard_data["fps"] = round(fps, 1)
        dashboard_data["frame_count"] = frame_count
        dashboard_data["violations"] = violation_count
        dashboard_data["last_updated"] = datetime.now().isoformat()

        if new_events:
            for event in new_events:
                event_display = {
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "track_id": event["track_id"],
                    "class": event["class"],
                    "direction": "↓ Xuống" if event["direction"] == "down" else "↑ Lên",
                    "speed": event["speed_kmh"],
                    "line": event["line"],
                }
                dashboard_data["recent_events"].insert(0, event_display)

                if event["speed_kmh"] > 0:
                    dashboard_data["speed_history"].append(event["speed_kmh"])

            dashboard_data["recent_events"] = dashboard_data["recent_events"][:50]
            dashboard_data["speed_history"] = dashboard_data["speed_history"][-200:]

            if dashboard_data["speed_history"]:
                dashboard_data["avg_speed"] = round(
                    sum(dashboard_data["speed_history"]) / len(dashboard_data["speed_history"]), 1
                )
                dashboard_data["max_speed"] = max(dashboard_data["speed_history"])


# ─── Flask Routes ────────────────────────────────────────

@app.route("/")
def index():
    """Trang chủ Dashboard."""
    return render_template("index.html")


@app.route("/api/data")
def get_data():
    """API trả về dữ liệu JSON."""
    with data_lock:
        return jsonify(dashboard_data)


@app.route("/api/stream")
def stream():
    """Server-Sent Events stream để cập nhật dữ liệu real-time."""
    def event_stream():
        while True:
            with data_lock:
                data = json.dumps(dashboard_data, ensure_ascii=False)
            yield f"data: {data}\n\n"
            time.sleep(1)

    return Response(
        event_stream(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@app.route("/video_file")
def video_file():
    """Phát video gốc qua HTML5 <video> tag.

    Trình duyệt decode H.264 bằng hardware → mượt hơn MJPEG rất nhiều.
    Hỗ trợ Range requests để seek/stream progressive.
    """
    video_path = config.VIDEO_SOURCE
    if isinstance(video_path, int):
        return "Webcam - không có file video để phát", 404

    # Resolve đường dẫn tương đối
    if not os.path.isabs(video_path):
        video_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), video_path)

    if not os.path.isfile(video_path):
        return f"Không tìm thấy file: {video_path}", 404

    return send_file(os.path.abspath(video_path), conditional=True)


@app.route("/video_feed")
def video_feed():
    """MJPEG video stream – fallback khi HLS không khả dụng.

    Tối ưu hiệu suất:
      - Dùng Event.wait() thay vì sleep cố định → phản hồi ngay khi có frame mới
      - Không dùng lock khi đọc frame (immutable bytes, single-writer pattern)
      - Nếu main loop nhanh hơn web stream, tự động skip đến frame mới nhất
    """
    def generate_frames():
        while True:
            # Chờ frame mới (tối đa 200ms để tránh treo vĩnh viễn)
            _frame_event.wait(timeout=0.2)
            _frame_event.clear()

            # Đọc frame mới nhất (không cần lock – immutable bytes)
            frame_bytes = _current_frame_bytes

            if frame_bytes is not None:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

    return Response(
        generate_frames(),
        mimetype='multipart/x-mixed-replace; boundary=frame',
    )


@app.route("/hls/<path:filename>")
def hls_stream(filename):
    """Serve HLS playlist (.m3u8) và segment (.ts) files.

    Browser request → Flask serve → hls.js decode → GPU H.264 playback.
    """
    hls_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), config.HLS_OUTPUT_DIR
    )

    if filename.endswith('.m3u8'):
        mimetype = 'application/vnd.apple.mpegurl'
        cache = 'no-cache, no-store, must-revalidate'
    elif filename.endswith('.ts'):
        mimetype = 'video/mp2t'
        cache = 'max-age=3600'
    else:
        return "Not found", 404

    filepath = os.path.join(hls_dir, os.path.basename(filename))
    if not os.path.isfile(filepath):
        return "", 404

    response = send_file(os.path.abspath(filepath), mimetype=mimetype)
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Cache-Control'] = cache
    return response


@app.route("/api/hls_status")
def hls_status():
    """Kiểm tra trạng thái HLS streaming."""
    available = _hls_streamer is not None and _hls_streamer.active
    playlist_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        config.HLS_OUTPUT_DIR, 'stream.m3u8'
    )
    playlist_exists = os.path.isfile(playlist_path)
    return jsonify({
        "hls_available": available and playlist_exists,
    })


def start_dashboard():
    """Khởi chạy web dashboard trong background thread."""
    print(f"[Dashboard] Khởi động tại http://localhost:{config.DASHBOARD_PORT}")
    app.run(
        host=config.DASHBOARD_HOST,
        port=config.DASHBOARD_PORT,
        debug=False,
        threaded=True,
        use_reloader=False,
    )
