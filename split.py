import sys
import time
import numpy as np
import dxcam
import win32gui
import screeninfo
from PyQt5 import QtWidgets, QtGui, QtCore


class SplitViewer(QtWidgets.QLabel):
    def __init__(self, hwnd, monitor_idx, monitor):
        super().__init__()
        self.setWindowTitle("Split Viewer")
        self.setWindowFlag(QtCore.Qt.FramelessWindowHint)
        self.setWindowFlag(QtCore.Qt.WindowStaysOnTopHint)
        self.setScaledContents(True)

        self.hwnd = hwnd
        self.monitor_idx = monitor_idx
        self.monitor = monitor
        self.camera = dxcam.create(output_idx=monitor_idx)

        # Default crop
        self.crop_x = 16
        self.crop_y = 32
        self.crop_w = 512
        self.crop_h = 334
        self.fps = 60
        self.last_frame_time = 0

        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.update_frame)
        self.timer.start(int(1000 / self.fps))

    def set_crop(self, x, y, w, h):
        self.crop_x, self.crop_y, self.crop_w, self.crop_h = x, y, w, h
        self.resize(w, h)

    def update_frame(self):
        now = time.time()
        if now - self.last_frame_time < 1 / self.fps:
            return
        self.last_frame_time = now

        # Track window
        try:
            rect = win32gui.GetWindowRect(self.hwnd)
        except:
            return
        win_x, win_y, win_right, win_bottom = rect

        # Adjust for monitor offset
        region = (
            win_x - self.monitor.x + self.crop_x,
            win_y - self.monitor.y + self.crop_y,
            win_x - self.monitor.x + self.crop_x + self.crop_w,
            win_y - self.monitor.y + self.crop_y + self.crop_h
        )

        frame = self.camera.grab(region=region)
        if frame is not None:
            frame = np.asarray(frame)
            h, w, ch = frame.shape
            bytes_per_line = ch * w
            qimg = QtGui.QImage(frame.tobytes(), w, h, bytes_per_line, QtGui.QImage.Format_RGB888)
            self.setPixmap(QtGui.QPixmap.fromImage(qimg))


class ControlPanel(QtWidgets.QWidget):
    def __init__(self, viewer):
        super().__init__()
        self.viewer = viewer
        self.setWindowTitle("Crop Controls")
        layout = QtWidgets.QGridLayout()

        self.x_spin = QtWidgets.QSpinBox(); self.x_spin.setRange(0, 2000); self.x_spin.setValue(viewer.crop_x)
        self.y_spin = QtWidgets.QSpinBox(); self.y_spin.setRange(0, 2000); self.y_spin.setValue(viewer.crop_y)
        self.w_spin = QtWidgets.QSpinBox(); self.w_spin.setRange(50, 3000); self.w_spin.setValue(viewer.crop_w)
        self.h_spin = QtWidgets.QSpinBox(); self.h_spin.setRange(50, 3000); self.h_spin.setValue(viewer.crop_h)

        layout.addWidget(QtWidgets.QLabel("Crop X:"), 0, 0); layout.addWidget(self.x_spin, 0, 1)
        layout.addWidget(QtWidgets.QLabel("Crop Y:"), 1, 0); layout.addWidget(self.y_spin, 1, 1)
        layout.addWidget(QtWidgets.QLabel("Width:"), 2, 0); layout.addWidget(self.w_spin, 2, 1)
        layout.addWidget(QtWidgets.QLabel("Height:"), 3, 0); layout.addWidget(self.h_spin, 3, 1)

        apply_btn = QtWidgets.QPushButton("Apply")
        apply_btn.clicked.connect(self.apply_changes)
        layout.addWidget(apply_btn, 4, 0, 1, 2)

        self.setLayout(layout)
        self.resize(200, 150)

    def apply_changes(self):
        x = self.x_spin.value()
        y = self.y_spin.value()
        w = self.w_spin.value()
        h = self.h_spin.value()
        self.viewer.set_crop(x, y, w, h)


def find_window_by_title(partial_title):
    def enum_callback(hwnd, result):
        title = win32gui.GetWindowText(hwnd)
        if partial_title.lower() in title.lower():
            result.append(hwnd)

    results = []
    win32gui.EnumWindows(enum_callback, results)
    return results


def get_monitor_for_window(rect):
    monitors = screeninfo.get_monitors()
    for i, m in enumerate(monitors):
        if rect[0] >= m.x and rect[0] < m.x + m.width:
            return i, m
    return 0, monitors[0]


def main():
    app = QtWidgets.QApplication(sys.argv)
    windows = find_window_by_title("RuneLite")
    if not windows:
        print("No window found.")
        return

    hwnd = windows[0]
    rect = win32gui.GetWindowRect(hwnd)
    monitor_idx, monitor = get_monitor_for_window(rect)
    print(f"Using monitor {monitor_idx}: {monitor.width}x{monitor.height} @ {monitor.x},{monitor.y}")

    viewer = SplitViewer(hwnd, monitor_idx, monitor)
    viewer.show()

    controls = ControlPanel(viewer)
    controls.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
