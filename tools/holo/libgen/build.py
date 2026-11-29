# Коллекция образов Morph для «Лира показывает» (авторы — Fable: a1–a8; a8_lira — погода, новости, строения, 29.11).
# Сборка: cd tools/holo/libgen && python3 build.py  → data/holo/library.json, затем python3 tools/holo_lib.py
# Новые элементы добавляются в файлы a*.py (или в новый файл — допишите его в import ниже).
import a1_nature, a2_animals, a3_world, a4_things, a5_more_life, a6_more_things, a7_science, a8_lira
from lib_helpers import save
import os
save(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'data', 'holo', 'library.json'))
