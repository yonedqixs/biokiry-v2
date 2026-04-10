"""
Overlay — анимированные уведомления поверх интерфейса.
"""

import tkinter as tk


class OverlayNotification:
    """Анимированное уведомление поверх главного окна."""

    def __init__(self, root):
        self.root = root
        self.overlay = None

    def show_success(self, message="ДОСТУП РАЗРЕШЁН"):
        """Показать зелёное уведомление об успехе."""
        self._show(message, "✅", "#3fb950", "#0d1117")

    def show_fail(self, message="ДОСТУП ЗАПРЕЩЁН"):
        """Показать красное уведомление об ошибке."""
        self._show(message, "❌", "#f85149", "#0d1117")

    def show_info(self, message="Информация"):
        """Показать голубое уведомление."""
        self._show(message, "ℹ️", "#58a6ff", "#0d1117")

    def _show(self, message, icon, accent_color, bg_color):
        """Показать overlay с анимацией."""
        if self.overlay:
            self.overlay.destroy()

        self.overlay = tk.Toplevel(self.root)
        self.overlay.overrideredirect(True)
        self.overlay.attributes("-topmost", True)

        # Полупрозрачный фон
        self.overlay.attributes("-alpha", 0.0)

        # Размер и позиция — по центру root
        w, h = 400, 180
        root_x = self.root.winfo_rootx()
        root_y = self.root.winfo_rooty()
        root_w = self.root.winfo_width()
        root_h = self.root.winfo_height()

        x = root_x + (root_w - w) // 2
        y = root_y + (root_h - h) // 2

        self.overlay.geometry(f"{w}x{h}+{x}+{y}")

        # Контейнер
        frame = tk.Frame(self.overlay, bg=bg_color, padx=3, pady=3)
        frame.pack(fill="both", expand=True)

        # Рамка акцента
        inner = tk.Frame(frame, bg=bg_color)
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        # Верхняя цветная полоса
        accent_bar = tk.Frame(inner, bg=accent_color, height=4)
        accent_bar.pack(fill="x")

        # Иконка
        tk.Label(
            inner, text=icon,
            font=("Segoe UI Emoji", 36), bg=bg_color
        ).pack(pady=(15, 5))

        # Текст
        tk.Label(
            inner, text=message,
            font=("Segoe UI", 16, "bold"), fg=accent_color, bg=bg_color
        ).pack()

        # Анимация появления
        self._fade_in(0.0)

        # Автоскрытие через 2 секунды
        self.overlay.after(2000, lambda: self._fade_out(1.0))

    def _fade_in(self, alpha):
        """Плавное появление."""
        if self.overlay is None:
            return

        if alpha < 1.0:
            try:
                self.overlay.attributes("-alpha", alpha)
                self.overlay.after(20, lambda: self._fade_in(alpha + 0.08))
            except:
                pass
        else:
            try:
                self.overlay.attributes("-alpha", 1.0)
            except:
                pass

    def _fade_out(self, alpha):
        """Плавное исчезновение."""
        if self.overlay is None:
            return

        if alpha > 0:
            try:
                self.overlay.attributes("-alpha", alpha)
                self.overlay.after(20, lambda: self._fade_out(alpha - 0.08))
            except:
                pass
        else:
            try:
                self.overlay.destroy()
                self.overlay = None
            except:
                pass