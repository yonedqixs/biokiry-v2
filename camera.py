import cv2

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)

if not cap.isOpened():
    raise Exception("Не удалось открыть камеру")

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)


def get_frame():
    ret, frame = cap.read()

    if not ret:
        return None

    return frame


def release_camera():
    cap.release()
    cv2.destroyAllWindows()