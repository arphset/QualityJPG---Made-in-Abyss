import os
import cv2
import numpy as np

def validate_image(file):
    MAX_SIZE = 10 * 1024 * 1024
    if file.size > MAX_SIZE:
        return False, "Файл слишком большой (" + str(round(file.size / 1024 / 1024, 1)) + " МБ). Максимум 10 МБ."
    allowed = ['.jpg', '.jpeg', '.png']
    if os.path.splitext(file.name)[1].lower() not in allowed:
        return False, "Неподдерживаемый формат. Допустимые: JPG, PNG."
    try:
        data = file.getvalue()
        signature = b"\x89PNG\r\n\x1a\n" if file.name.lower().endswith(".png") else b"\xff\xd8"
        if not data.startswith(signature):
            return False, "Содержимое файла не соответствует формату."
        file_bytes = np.frombuffer(data, dtype=np.uint8)
        img = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError
        return True, img
    except (ValueError, cv2.error):
        return False, "Файл повреждён или не является изображением."
