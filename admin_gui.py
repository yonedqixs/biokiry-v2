import tkinter as tk
from tkinter import filedialog, messagebox
import face_recognition
import requests

SERVER_URL = "https://127.0.0.1:5000"
ADMIN_KEY = "super_secret_key"


def choose_photo():
    file_path = filedialog.askopenfilename(
        filetypes=[("Image files", "*.jpg *.png *.jpeg")]
    )
    entry_photo.delete(0, tk.END)
    entry_photo.insert(0, file_path)


def add_user():
    photo_path = entry_photo.get()
    name = entry_name.get()
    level = entry_level.get()

    if not photo_path or not name or not level:
        messagebox.showerror("Ошибка", "Заполни все поля")
        return

    try:
        image = face_recognition.load_image_file(photo_path)
        encodings = face_recognition.face_encodings(image)

        if not encodings:
            messagebox.showerror("Ошибка", "Лицо не найдено")
            return

        encoding = encodings[0]

        # ИИН из имени файла
        iin = photo_path.split("/")[-1].split("_")[0]

        response = requests.post(
            f"{SERVER_URL}/add_user",
            json={
                "key": ADMIN_KEY,
                "iin": iin,
                "name": name,
                "encoding": encoding.tolist(),
                "access_level": int(level)
            },
            verify=False
        )

        if response.status_code == 200:
            messagebox.showinfo("Успех", "Пользователь добавлен")
        else:
            messagebox.showerror("Ошибка", response.text)

    except Exception as e:
        messagebox.showerror("Ошибка", str(e))


# GUI
root = tk.Tk()
root.title("Admin Panel - Add User")
root.geometry("400x300")

tk.Label(root, text="Фото").pack()
entry_photo = tk.Entry(root, width=40)
entry_photo.pack()

tk.Button(root, text="Выбрать", command=choose_photo).pack(pady=5)

tk.Label(root, text="Имя").pack()
entry_name = tk.Entry(root)
entry_name.pack()

tk.Label(root, text="Уровень доступа").pack()
entry_level = tk.Entry(root)
entry_level.pack()

tk.Button(root, text="Добавить пользователя", command=add_user).pack(pady=20)

root.mainloop()