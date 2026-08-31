# Ръководство за билдване на Deadlock Overlay (.EXE за Windows и Binary за Linux)

Това ръководство съдържа пълни инструкции как да компилирате приложението в самостоятелен изпълним файл (**`.exe` за Windows** или **binary за Linux**) с вградена **икона на приложението**, така че крайният потребител да може да го стартира с двойно кликване, без да е необходимо да инсталира Python или да отваря терминал.

---

## 1. Подготовка и инсталиране на PyInstaller

За компилирането ще използваме **PyInstaller**:

```bash
pip install pyinstaller
```

---

## 2. Билдване за Windows (създаване на `.exe` с икона)

Отворете терминал в главната папка на проекта (`d:\Coding\Other\umreltachev`) и изпълнете:

### Вариант A: Единичен файл с икона (`DeadlockOverlay.exe`) - Препоръчително
Този вариант пакетира всичко в един готов `.exe` файл със собствена икона:

```bash
pyinstaller --noconsole --onefile --name "DeadlockOverlay" --icon="assets/icon.ico" --add-data "assets;assets" --add-data "counters.json;." main.py
```

### Вариант B: Папка с изпълним файл и икона (По-бързо зареждане)
Този вариант стартира по-бързо и позволява лесно редактиране на `counters.json` от крайния потребител:

```bash
pyinstaller --noconsole --onedir --name "DeadlockOverlay" --icon="assets/icon.ico" --add-data "assets;assets" --add-data "counters.json;." main.py
```

### Резултат:
Готовият `.exe` файл с икона ще се намира в новосъздадената папка **`dist/DeadlockOverlay.exe`** (или `dist/DeadlockOverlay/`).

> [!TIP]
> **Как да го изпратите на приятел / краен потребител:**
> Просто изпратете готовия файл `dist/DeadlockOverlay.exe`. Потребителят трябва само да кликне два пъти върху него и той тръгва веднага!

---

## 3. Билдване за Linux (Standalone Binary с икона)

Ако компилирате на Linux (Ubuntu, Debian, Arch, Fedora и т.н.):

1. Инсталирайте необходимите пакети:
   ```bash
   pip install -r requirements.txt
   pip install pyinstaller
   ```

2. Изпълнете командата за билд с икона:
   ```bash
   pyinstaller --noconsole --onefile --name "DeadlockOverlay" --icon="assets/infernus.png" --add-data "assets:assets" --add-data "counters.json:." main.py
   ```
   *(Забележка: В Linux се използва двоеточие `:` вместо точка и запетая `;` в аргумента `--add-data`)*

3. Дайте права за изпълнение на готовия файл:
   ```bash
   chmod +x dist/DeadlockOverlay
   ```

4. Потребителят на Linux може да го стартира с двойно кликване или чрез `./dist/DeadlockOverlay`.

---

## 4. Обяснение на флаговете

| Флаг | Описание |
|---|---|
| `--icon="assets/icon.ico"` | Задава официалната икона на изпълнимия `.exe` файл и прозореца. |
| `--noconsole` (или `-w`) | Скрива черния терминален прозорец за чист прозрачен овърлей. |
| `--onefile` (или `-F`) | Събира всички библиотеки, скриптове и данни в един единствен `.exe` файл. |
| `--name "DeadlockOverlay"` | Задава името на готовия `.exe` / binary файл. |
| `--add-data "assets;assets"` | Вгражда снимките на всички герои вътре в програмата. |
| `--add-data "counters.json;."` | Вгражда пълната база данни с предмети и съвети вътре в програмата. |
