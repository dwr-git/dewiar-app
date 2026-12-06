---
name: vision
description: Посмотреть на изображение: понять, что на нём, или прочитать текст.
---
_Навык мастерской: в разговоре — запусти start_task с целью пользователя; ниже — как делать внутри задачи._

_Здесь вместо browser и web_fetch — web_search и read_webpage, вместо requests — httpx, ffmpeg — путь os.environ["FFMPEG"]; screenshot, export_pdf, see_image, rag_search нет — результат проверяй file_read или кодом, по базе знаний — search_documents._

# Скил: зрение

У тебя есть НАСТОЯЩЕЕ зрение через мультимодальную модель. Чтобы разглядеть
картинку — используй инструмент see_image, он покажет изображение тебе и вернёт
описание:

use_skill не нужен для самого взгляда — просто вызови:
{"thought":"посмотрю на картинку","tool":"see_image","args":{"path":"uploads/photo.png","question":"Что изображено? Если есть текст — приведи его."}}

Когда что использовать:
- ПОНЯТЬ смысл, описать сцену, узнать объекты, прочитать вывеску/текст «по смыслу»
  → see_image (твои глаза). Это основной способ.
- Нужен ТОЧНЫЙ машинный текст со скана/документа (например, чтобы потом обработать
  программно) → OCR: pytesseract (lang='rus+eng') — см. ниже.
- Точные размеры/цвета/пиксельный анализ → PIL/numpy.

OCR (точный текст):
```python
import pytesseract
from PIL import Image
print(pytesseract.image_to_string(Image.open('uploads/scan.png'), lang='rus+eng'))
```

Свойства изображения:
```python
from PIL import Image
im = Image.open('uploads/photo.png'); print(im.size, im.mode)
```

Если задача — «повтори/перерисуй изображение» (например в SVG):
1. Сначала see_image — понять, что на картинке.
2. При необходимости измерь размеры/цвета кодом (PIL/numpy), найди фигуры.
3. Сгенерируй результат и сохрани его в outputs/ (только итог увидит пользователь).
