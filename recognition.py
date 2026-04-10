import face_recognition
import cv2


def get_face_encodings(frame):
    # уменьшаем изображение для ускорения
    small_frame = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)

    # перевод в RGB (face_recognition требует RGB)
    rgb_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)

    # находим лица
    face_locations = face_recognition.face_locations(rgb_frame)

    # получаем encoding
    encodings = face_recognition.face_encodings(rgb_frame, face_locations)

    return encodings