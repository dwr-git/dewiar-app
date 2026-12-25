---
name: xlsx
description: Создать или ТОЧНО отредактировать таблицу Excel (.xlsx): значения, формулы, стили, числовые форматы, ширины, закрепление строк. Для анализа данных и отчётов — см. data-report.
---
_Прочитать такой файл в разговоре — read_file (или files op read) с именем или путём, длинный — part 2, 3…; скрипты для этого не пиши. Создать или переделать — start_task с целью пользователя; ниже — как делать внутри задачи._

# Навык: таблицы Excel (.xlsx) — точное создание и правка

> Создать или ТОЧНО отредактировать таблицу Excel (.xlsx): значения, формулы, стили, числовые форматы, ширины, закрепление строк. Для анализа данных и отчётов — см. data-report.

Инструмент — **openpyxl** (стили сохраняются). Для тяжёлого анализа больших
таблиц бери pandas, но для правки С СОХРАНЕНИЕМ ОФОРМЛЕНИЯ — только openpyxl.

## Прочитать
```python
import openpyxl
wb = openpyxl.load_workbook('uploads/файл.xlsx')      # со стилями
ws = wb.active                                         # или wb['Лист1']
for row in ws.iter_rows(values_only=True):
    print(row)
```
Нужны ВЫЧИСЛЕННЫЕ значения формул? `load_workbook(path, data_only=True)` —
но кэш есть, только если файл сохраняла настоящая программа (Excel/LibreOffice).
openpyxl формулы САМ НЕ СЧИТАЕТ: `data_only` по свежесозданной формуле вернёт None.
Если значение нужно в пайплайне — посчитай в Python и запиши число, либо
прогони файл через LibreOffice (`soffice --convert-to xlsx`, он пересчитает).

## Править С СОХРАНЕНИЕМ формата
Меняй ЗНАЧЕНИЕ ячейки — её стиль остаётся. Не пересобирай лист заново.
```python
ws['B2'] = 3000            # стиль, шрифт, формат B2 сохраняются
wb.save('outputs/готово.xlsx')
```

## Создать с оформлением
```python
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Отчёт'
ws['A1'] = 'Показатель'; ws['B1'] = 'Значение'
ws['A1'].font = Font(bold=True, size=12)
ws['A1'].fill = PatternFill('solid', fgColor='DDDDDD')
ws['A1'].alignment = Alignment(horizontal='center')
ws['B2'] = 2500; ws['B2'].number_format = '#,##0.00'   # 2 500,00
ws['B4'] = '=B2-B3'                                     # формула-строкой
ws.column_dimensions['A'].width = 24
ws.freeze_panes = 'A2'                                  # шапка закреплена
ws.auto_filter.ref = 'A1:B4'
wb.save('outputs/отчёт.xlsx')
```
Полезное: `Border(left=Side(style='thin'))`; объединение `ws.merge_cells('A1:C1')`;
несколько листов `wb.create_sheet('Имя')`; для .xlsm — `load_workbook(path, keep_vba=True)`.

## Ограничения / проверка
- Диаграммы, картинки и сводные таблицы при round-trip могут не сохраниться —
  если они важны, правь минимально и проверь результат.
- Итог всегда **перечитай** (`load_workbook` заново) и убедись, что значения,
  формулы и ключевые стили на месте.
- Показать таблицу «как на экране» / выгрузить PDF — через скилл **libreoffice**.
