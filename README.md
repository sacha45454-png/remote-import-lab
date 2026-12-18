# Лабораторная работа 1. Реализация удалённого импорта собственного пакета

**Автор:** Кожевников Александр Николаевич  
**Дисциплина:** Программирование (5 семестр)  
**Репозиторий:** <https://github.com/sacha45454-png/remote-import-lab>  
**Корень HTTP-сервера на GitHub Pages:** <https://sacha45454-png.github.io/remote-import-lab/>  
**Методические указания:** <https://gist.github.com/nzhukov/919cd2864a4828f65625fb3f5cea7cec>

## Цель работы

Реализовать механизм удалённого импорта Python-модулей и **пакета** по HTTP/HTTPS
с использованием собственного path-хука (`url_hook`), искателя (`URLFinder`) и загрузчика
(`URLLoader`), а также протестировать его на локальном сервере и на внешнем хостинге
(GitHub Pages).

## Что сделано

- Создан учебный пакет `mypackage` (файлы `__init__.py`, `mymodule.py`, `utils.py`),
  который раздаётся по HTTP из каталога `rootserver`.
- В `activation_script.py` реализованы:
  - `url_hook` — path-хук, который получает HTML-страницу по URL, находит ссылки
    на `.py`-файлы и каталоги и возвращает `URLFinder`;
  - `URLFinder` — ищет спецификацию модуля или пакета и создаёт её через
    `importlib.util.spec_from_loader`;
  - `URLLoader` — скачивает исходный код по URL и выполняет его.
- Загрузка переписана на библиотеку **`requests`** (требование методички).
- Реализована загрузка **пакета**, а не только одиночного модуля (задание `***`):
  у спецификации пакета выставляются `is_package=True` и
  `submodule_search_locations`, поэтому работают и `import mypackage`,
  и `from mypackage import mymodule, utils`.
- Реализована обработка ситуации, когда хост недоступен (задание `*`).
- Пакет опубликован на **GitHub Pages** и импортируется оттуда по HTTPS.
- Настроен GitHub Actions workflow, который публикует каталог `rootserver`
  на GitHub Pages при каждом push в ветку `main`.

## Структура репозитория

```text
remote-import-lab/
├── .github/workflows/pages.yml   # публикация rootserver на GitHub Pages
├── .gitignore
├── .nojekyll
├── activation_script.py          # хук, загрузчик и тесты удалённого импорта
├── index.html                    # информационная страница репозитория
├── README.md                     # этот отчёт
└── rootserver/                   # корень HTTP-сервера
    ├── index.html                # список ссылок для url_hook (пакет mypackage/)
    └── mypackage/                # учебный пакет
        ├── __init__.py
        ├── index.html            # список ссылок для url_hook (модули пакета)
        ├── mymodule.py
        └── utils.py
```

## Как работает удалённый импорт

1. **`url_hook(some_str)`** вызывается для каждого пути из `sys.path`.
   Если путь не начинается с `http://` или `https://`, выбрасывается `ImportError`,
   и importlib передаёт путь другим хукам. Для URL отправляется `requests.get`,
   из HTML-страницы регулярным выражением извлекаются ссылки:
   - ссылка на каталог (`mypackage/`) — это **пакет**;
   - ссылка на файл (`mymodule.py`) — это **модуль**.
   Если хост недоступен или вернул ошибку, исключение `requests.RequestException`
   перехватывается, выводится предупреждение и возвращается пустой `URLFinder`.
2. **`URLFinder.find_spec(fullname, target=None)`** проверяет, есть ли имя модуля
   в списке доступных. Для подмодулей (`mypackage.mymodule`) берётся последняя
   часть имени (`mymodule`), так как importlib передаёт полное имя.
   - для модуля: `origin = "{url}/{name}.py"`;
   - для пакета: `origin = "{url}/{name}/__init__.py"`, а в
     `spec_from_loader(...)` передаётся `is_package=True`.
     После создания спецификации задаётся
     `spec.submodule_search_locations = ["{url}/{name}"]` — именно по этому пути
     Python ищет подмодули пакета.
3. **`URLLoader.exec_module(module)`** скачивает исходный код по
   `module.__spec__.origin` через `requests`, компилирует его (`compile`) и
   выполняет (`exec`) в пространстве имён модуля. При ошибке загрузки выбрасывается
   `ImportError` с понятным сообщением.

### Что усовершенствовано по сравнению с примером из методички

- Используется `requests` вместо `urllib.request`.
- `URLFinder` умеет загружать пакеты, а не только одиночные модули.
- `find_spec` корректно обрабатывает полные имена подмодулей (`пакет.модуль`).
- Реализована обработка недоступного хоста (задание `*`).
- В каталогах сервера лежат статические `index.html` со ссылками, поэтому
  импорт одинаково работает и на локальном `http.server`, и на GitHub Pages.

## Запуск и проверка

### 1. Локальный HTTP-сервер

В одном терминале из каталога `rootserver`:

```bash
cd rootserver
python -m http.server 8000
```

Во втором терминале из корня репозитория:

```bash
python activation_script.py http://localhost:8000
```

Фактический вывод:

```text
Path hooks успешно добавлены!

=== Проверка недоступного хоста (задание *) ===
[url_hook] Хост http://127.0.0.1:9 недоступен (ConnectionError): импорт модулей с него невозможен
Импорт с недоступного хоста корректно обработан: No module named 'mypackage'

=== Удалённый импорт из http://localhost:8000 ===
Пакет загружен из: http://localhost:8000/mypackage/__init__.py
Подмодуль загружен из: http://localhost:8000/mypackage/mymodule.py
Информация о пакете: mypackage v1.0.0 by Кожевников Александр
Кожевников Александр's module is imported
hello(): Hello from remote package!
add(2, 3): 5
reverse('abc'): cba
shout('привет'): ПРИВЕТ!

--- Результат ---
Удалённый импорт пакета и его подмодулей выполнен успешно.
```

### 2. Удалённый хостинг — GitHub Pages

Пакет опубликован на GitHub Pages: <https://sacha45454-png.github.io/remote-import-lab/>.
Запуск из корня репозитория без аргументов (используется URL GitHub Pages по умолчанию):

```bash
python activation_script.py
```

Фактический вывод:

```text
Path hooks успешно добавлены!

=== Проверка недоступного хоста (задание *) ===
[url_hook] Хост http://127.0.0.1:9 недоступен (ConnectionError): импорт модулей с него невозможен
Импорт с недоступного хоста корректно обработан: No module named 'mypackage'

=== Удалённый импорт из https://sacha45454-png.github.io/remote-import-lab ===
Пакет загружен из: https://sacha45454-png.github.io/remote-import-lab/mypackage/__init__.py
Подмодуль загружен из: https://sacha45454-png.github.io/remote-import-lab/mypackage/mymodule.py
Информация о пакете: mypackage v1.0.0 by Кожевников Александр
Кожевников Александр's module is imported
hello(): Hello from remote package!
add(2, 3): 5
reverse('abc'): cba
shout('привет'): ПРИВЕТ!

--- Результат ---
Удалённый импорт пакета и его подмодулей выполнен успешно.
```

Строки «Пакет загружен из: https://...» и «Подмодуль загружен из: https://...»
подтверждают, что модули действительно скачаны с GitHub Pages, а не взяты
из локальной файловой системы.

### 3. Интерактивный режим

```bash
python -i activation_script.py
>>> import mypackage
>>> mypackage.package_info()
'mypackage v1.0.0 by Кожевников Александр'
```

## Соответствие требованиям методички

| Требование | Реализация |
| --- | --- |
| `url_hook`, `URLFinder`, `URLLoader` | `activation_script.py` |
| Локальный сервер `python -m http.server` | каталог `rootserver`, проверено |
| Импорт с другого хостинга | GitHub Pages, проверено по HTTPS |
| Переписать на `requests` | `url_hook` и `URLLoader` используют `requests` |
| Задание `*`: недоступный хост | перехват `requests.RequestException`, предупреждение и пустой `URLFinder` |
| Задание `***`: загрузка пакета | `is_package=True`, `submodule_search_locations`, импорт подмодулей |

## Комментарии автора

В ходе работы я разобрался, как устроен механизм импорта Python: как importlib
перебирает `sys.path`, вызывает path-хуки и строит `ModuleSpec`. Самым интересным
оказалось расширение примера с одиночного модуля на пакет: нужно было понять,
зачем нужны параметр `is_package` и `submodule_search_locations`, а также то, что
`find_spec` получает полное имя подмодуля вида `mypackage.mymodule`. Дополнительно
я настроил публикацию каталога `rootserver` на GitHub Pages через GitHub Actions,
чтобы импорт выполнялся с реального внешнего хостинга.
