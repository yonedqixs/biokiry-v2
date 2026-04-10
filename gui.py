"""Minimal BioKiry GUI: camera, verification status, and user info."""

import threading
import time
import tkinter as tk

import cv2
from PIL import Image, ImageTk

from client_api import check_face


class Colors:
    BG = "#0f172a"
    CARD = "#1e293b"
    BORDER = "#334155"
    TEXT = "#e2e8f0"
    TEXT_MUTED = "#94a3b8"
    GREEN = "#22c55e"
    RED = "#ef4444"
    ORANGE = "#f59e0b"
    BLUE = "#38bdf8"


ROLE_NAMES = {
    1: "Студент",
    2: "Преподаватель",
    3: "Суперадмин",
}


class App:
    def __init__(
        self,
        checker=None,
        auto_start=False,
        close_on_success=False,
        window_title="BioKiry",
        header_title="BioKiry",
        subtitle="Система контроля доступа",
    ):
        self.root = tk.Tk()
        self.root.title(window_title)
        self.root.geometry("1080x680")
        self.root.minsize(900, 560)
        self.root.configure(bg=Colors.BG)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.checker = checker or check_face
        self.auto_start = auto_start
        self.close_on_success = close_on_success

        self.header_title = header_title
        self.subtitle = subtitle

        self.cap = None
        self.camera_running = False
        self.processing = False
        self.last_check_time = 0.0

        self.auth_success = False
        self.last_result = None

        self._build_ui()

        if self.auto_start:
            self.root.after(150, self._start_camera)

    def _build_ui(self):
        root_pad = tk.Frame(self.root, bg=Colors.BG, padx=18, pady=18)
        root_pad.pack(fill="both", expand=True)

        title = tk.Label(
            root_pad,
            text=self.header_title,
            font=("Segoe UI", 20, "bold"),
            fg=Colors.TEXT,
            bg=Colors.BG,
            anchor="w",
        )
        title.pack(fill="x", pady=(0, 12))

        subtitle = tk.Label(
            root_pad,
            text=self.subtitle,
            font=("Segoe UI", 10),
            fg=Colors.TEXT_MUTED,
            bg=Colors.BG,
            anchor="w",
        )
        subtitle.pack(fill="x", pady=(0, 16))

        body = tk.Frame(root_pad, bg=Colors.BG)
        body.pack(fill="both", expand=True)

        left = tk.Frame(body, bg=Colors.CARD, highlightthickness=1, highlightbackground=Colors.BORDER)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))

        right = tk.Frame(body, bg=Colors.CARD, highlightthickness=1, highlightbackground=Colors.BORDER, width=320)
        right.pack(side="left", fill="y")
        right.pack_propagate(False)

        tk.Label(
            left,
            text="Камера",
            font=("Segoe UI", 14, "bold"),
            fg=Colors.TEXT,
            bg=Colors.CARD,
            anchor="w",
            padx=14,
            pady=10,
        ).pack(fill="x")

        self.video_label = tk.Label(
            left,
            text="Камера выключена",
            font=("Segoe UI", 12),
            fg=Colors.TEXT_MUTED,
            bg="#020617",
            width=80,
            height=24,
        )
        self.video_label.pack(fill="both", expand=True, padx=14, pady=(0, 12))

        controls = tk.Frame(left, bg=Colors.CARD)
        controls.pack(fill="x", padx=14, pady=(0, 14))

        self.start_btn = tk.Button(
            controls,
            text="Запустить камеру",
            command=self._start_camera,
            font=("Segoe UI", 10, "bold"),
            bg=Colors.BLUE,
            fg="#0f172a",
            activebackground=Colors.BLUE,
            activeforeground="#0f172a",
            relief="flat",
            padx=12,
            pady=8,
            cursor="hand2",
        )
        self.start_btn.pack(side="left")

        self.stop_btn = tk.Button(
            controls,
            text="Остановить",
            command=self._stop_camera,
            font=("Segoe UI", 10, "bold"),
            bg="#475569",
            fg=Colors.TEXT,
            activebackground="#64748b",
            activeforeground=Colors.TEXT,
            relief="flat",
            padx=12,
            pady=8,
            cursor="hand2",
            state="disabled",
        )
        self.stop_btn.pack(side="left", padx=(8, 0))

        tk.Label(
            right,
            text="Статус проверки",
            font=("Segoe UI", 13, "bold"),
            fg=Colors.TEXT,
            bg=Colors.CARD,
            anchor="w",
            padx=14,
            pady=14,
        ).pack(fill="x")

        self.status_value = tk.Label(
            right,
            text="Камера не запущена",
            font=("Segoe UI", 12, "bold"),
            fg=Colors.TEXT_MUTED,
            bg=Colors.CARD,
            anchor="w",
            justify="left",
            wraplength=280,
            padx=14,
            pady=18,
        )
        self.status_value.pack(fill="x")

        tk.Frame(right, bg=Colors.BORDER, height=1).pack(fill="x", padx=14, pady=(0, 12))

        tk.Label(
            right,
            text="Информация о пользователе",
            font=("Segoe UI", 13, "bold"),
            fg=Colors.TEXT,
            bg=Colors.CARD,
            anchor="w",
            padx=14,
            pady=10,
        ).pack(fill="x")

        self.name_value = self._add_info_row(right, "ФИО")
        self.iin_value = self._add_info_row(right, "ИИН")
        self.role_value = self._add_info_row(right, "Роль")
        self._set_user_info()

    def _add_info_row(self, parent, label):
        row = tk.Frame(parent, bg=Colors.CARD)
        row.pack(fill="x", padx=14, pady=(0, 8))

        tk.Label(
            row,
            text=label,
            font=("Segoe UI", 10),
            fg=Colors.TEXT_MUTED,
            bg=Colors.CARD,
            width=10,
            anchor="w",
        ).pack(side="left")

        value = tk.Label(
            row,
            text="—",
            font=("Segoe UI", 11, "bold"),
            fg=Colors.TEXT,
            bg=Colors.CARD,
            anchor="w",
        )
        value.pack(side="left", fill="x", expand=True)
        return value

    def _set_status(self, text, color):
        self.status_value.config(text=text, fg=color)

    def _set_user_info(self, name="—", iin="—", role="—"):
        self.name_value.config(text=name)
        self.iin_value.config(text=iin)
        self.role_value.config(text=role)

    def _start_camera(self):
        if self.camera_running:
            return

        self.cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            self.cap = cv2.VideoCapture(0)

        if not self.cap.isOpened():
            self._set_status("Не удалось открыть камеру", Colors.RED)
            return

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.camera_running = True
        self.processing = False
        self._set_status("Камера запущена. Ожидание лица...", Colors.ORANGE)
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self._update_camera()

    def _stop_camera(self):
        self.camera_running = False
        self.processing = False
        self.last_check_time = 0.0

        if self.cap is not None:
            self.cap.release()
            self.cap = None

        self.video_label.configure(image="", text="Камера выключена")
        self.video_label.image = None
        self._set_status("Камера не запущена", Colors.TEXT_MUTED)
        self._set_user_info()
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")

    def _update_camera(self):
        if not self.camera_running or self.cap is None:
            return

        ok, frame = self.cap.read()
        if not ok:
            self._set_status("Ошибка чтения кадра с камеры", Colors.RED)
            self.root.after(120, self._update_camera)
            return

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb = cv2.resize(frame_rgb, (760, 500))
        image = Image.fromarray(frame_rgb)
        photo = ImageTk.PhotoImage(image=image)
        self.video_label.configure(image=photo, text="")
        self.video_label.image = photo

        now = time.time()
        if not self.processing and now - self.last_check_time >= 1.2:
            self.processing = True
            self.last_check_time = now
            self._set_status("Идет проверка лица...", Colors.ORANGE)
            threading.Thread(target=self._check_face_async, args=(frame.copy(),), daemon=True).start()

        self.root.after(33, self._update_camera)

    def _check_face_async(self, frame):
        try:
            from recognition import get_face_encodings

            encodings = get_face_encodings(frame)
            if not encodings:
                self.root.after(0, lambda: self._set_status("Лицо не обнаружено", Colors.RED))
                self.root.after(0, self._set_user_info)
                return

            result = self.checker(encodings[0])
            if not isinstance(result, dict):
                result = {"status": "ERROR", "message": "Invalid checker response"}

            self.root.after(0, lambda: self._apply_check_result(result))
        except Exception as exc:
            self.root.after(0, lambda: self._set_status(f"Ошибка проверки: {exc}", Colors.RED))
            self.root.after(0, self._set_user_info)
        finally:
            self.root.after(0, self._mark_processing_done)

    def _mark_processing_done(self):
        self.processing = False

    def _apply_check_result(self, result):
        self.last_result = result
        status = result.get("status")

        if status == "SUCCESS":
            level = result.get("access_level")
            role = ROLE_NAMES.get(level, f"Уровень {level}" if level is not None else "—")
            self._set_status("Доступ разрешен", Colors.GREEN)
            self._set_user_info(
                name=result.get("name", "—"),
                iin=result.get("iin", "—"),
                role=role,
            )

            self.auth_success = True
            if self.close_on_success:
                self.root.after(800, self._on_close)
            return

        if status == "DENIED":
            message = result.get("message", "Лицо не распознано")
            self._set_status(f"Доступ запрещен: {message}", Colors.RED)
            self._set_user_info()
            return

        message = result.get("message", "Неизвестная ошибка")
        self._set_status(f"Ошибка: {message}", Colors.RED)
        self._set_user_info()

    def _on_close(self):
        self._stop_camera()
        self.root.destroy()

    def run(self):
        self.root.mainloop()
        return self.last_result
