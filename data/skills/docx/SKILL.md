---
name: docx
description: Прочитать или создать документ Word (.docx).
---
_Прочитать такой файл в разговоре — read_file (или files op read) с именем или путём, длинный — part 2, 3…; скрипты для этого не пиши. Создать или переделать — start_task с целью пользователя; ниже — как делать внутри задачи._

# Скил: работа с .docx

**Сначала проверь, не хватит ли точечной правки.** Заменить в готовом документе фамилии, даты, суммы, названия («сделай такой же на этот год», «замени Петрова на Сидорова») — не переписывай файл кодом: python-docx теряет оформление. Есть инструменты `doc_find` (где встречается) и `doc_replace` (replacements — [{find, replace}], каждый падеж — отдельной парой; save_as — новое имя, образец цел; оформление, таблицы и колонтитулы — байт в байт). В задаче подключи их: find_tool «doc_replace»; путь — полный. Код ниже — когда надо создать документ или перестроить его (добавить разделы, строки таблиц).

python-docx УЖЕ установлен — install не нужен.

Прочитать:
```python
import docx
d = docx.Document('uploads/file.docx')
text = "\n".join(p.text for p in d.paragraphs)
# таблицы тоже несут текст:
for t in d.tables:
    for row in t.rows:
        print(' | '.join(c.text for c in row.cells))
print(text[:1500])
```

Создать (итог — в outputs/):
```python
import docx, os
os.makedirs('outputs', exist_ok=True)
d = docx.Document()
d.add_heading('Заголовок', 0)
d.add_paragraph('Текст абзаца.')
t = d.add_table(rows=2, cols=3); t.style = 'Table Grid'
t.cell(0, 0).text = 'Ячейка'
d.save('outputs/result.docx')
print('saved outputs/result.docx')
```
Стили: add_heading(level=1..4); жирный/курсив — через runs:
`p = d.add_paragraph(); r = p.add_run('важно'); r.bold = True`.
Конвертация в PDF не средствами docx — собери PDF reportlab/fpdf2 или сохрани HTML.
