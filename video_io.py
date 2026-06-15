"""
============================================================
THREADED VIDEO I/O - ĐỌC/GHI VIDEO KHÔNG CHẶN
============================================================
Sử dụng threading để đọc và ghi video song song với main loop.
  - ThreadedVideoCapture: Đọc frame trong background thread
  - ThreadedVideoWriter:  Ghi frame trong background thread

Giúp main loop không bị block bởi video decode/encode.
"""

import threading
import queue
import cv2


class ThreadedVideoCapture:
    """
    Đọc video trong background thread.

    Thay vì main loop chờ cv2.VideoCapture.read() (có thể mất 5-15ms),
    thread riêng liên tục đọc và buffer frame mới nhất.
    Main loop chỉ cần lấy frame từ queue → gần như instant.
    """

    def __init__(self, source):
        """
        Args:
            source: Đường dẫn video hoặc camera index (0, 1, ...).
        """
        self.cap = cv2.VideoCapture(source)
        if not self.cap.isOpened():
            raise ValueError(f"Không thể mở video: {source}")

        self._queue = queue.Queue(maxsize=4)
        self._stopped = False

        # Khởi động reader thread
        self._thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._thread.start()

    def _reader_loop(self):
        """Liên tục đọc frame và đưa vào queue."""
        while not self._stopped:
            ret, frame = self.cap.read()
            if not ret:
                self._stopped = True
                break
            # Block nếu queue đầy (đảm bảo không bỏ sót frame)
            # Reader thread sẽ chờ cho đến khi main loop lấy frame
            try:
                self._queue.put((ret, frame), timeout=10.0)
            except queue.Full:
                # Timeout → video processing quá chậm
                continue

    def read(self):
        """
        Đọc frame tiếp theo (non-blocking nếu có frame sẵn trong buffer).

        Returns:
            tuple: (success: bool, frame: np.ndarray hoặc None)
        """
        if self._stopped and self._queue.empty():
            return False, None
        try:
            return self._queue.get(timeout=5.0)
        except queue.Empty:
            return False, None

    def isOpened(self):
        """Kiểm tra video còn mở không."""
        return self.cap.isOpened() and not (self._stopped and self._queue.empty())

    def get(self, prop):
        """Lấy thuộc tính video (FPS, width, height, ...)."""
        return self.cap.get(prop)

    def release(self):
        """Giải phóng tài nguyên."""
        self._stopped = True
        if self._thread.is_alive():
            self._thread.join(timeout=3)
        self.cap.release()


class ThreadedVideoWriter:
    """
    Ghi video trong background thread.

    Main loop chỉ cần đưa frame vào queue (non-blocking),
    thread riêng sẽ ghi xuống file.
    Nếu queue đầy → drop frame (ưu tiên real-time).
    """

    def __init__(self, output_path, fourcc, fps, frame_size):
        """
        Args:
            output_path (str): Đường dẫn file output.
            fourcc: FourCC codec code.
            fps (float): FPS output.
            frame_size (tuple): (width, height).
        """
        self._writer = cv2.VideoWriter(output_path, fourcc, fps, frame_size)
        self._queue = queue.Queue(maxsize=30)
        self._stopped = False

        # Khởi động writer thread
        self._thread = threading.Thread(target=self._writer_loop, daemon=True)
        self._thread.start()

    def _writer_loop(self):
        """Liên tục lấy frame từ queue và ghi xuống file."""
        while not self._stopped or not self._queue.empty():
            try:
                frame = self._queue.get(timeout=1.0)
                self._writer.write(frame)
            except queue.Empty:
                continue

    def write(self, frame):
        """
        Đưa frame vào queue để ghi (non-blocking).
        Drop frame nếu queue đầy.

        Args:
            frame (np.ndarray): Frame cần ghi.
        """
        try:
            self._queue.put_nowait(frame)
        except queue.Full:
            pass  # Drop frame — ưu tiên real-time

    def release(self):
        """Đợi ghi hết queue rồi giải phóng."""
        self._stopped = True
        if self._thread.is_alive():
            self._thread.join(timeout=10)
        self._writer.release()
