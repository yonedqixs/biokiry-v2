import numpy as np
import cv2

# предыдущее состояние
prev_gray = None


def is_real_face(frame, threshold=50000):
    global prev_gray

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    if prev_gray is None:
        prev_gray = gray
        return False  # первый кадр не считаем

    # считаем разницу между кадрами
    diff = cv2.absdiff(prev_gray, gray)
    movement = np.sum(diff)

    prev_gray = gray

    # если движение есть → живой
    if movement > threshold:
        return True

    return False