# -*- coding: utf-8 -*-
"""
Лабораторная работа 1. Реализация удалённого импорта собственного пакета.

Автор: Кожевников Александр Николаевич
Репозиторий: https://github.com/sacha45454-png/remote-import-lab

Скрипт реализует удалённый импорт Python-модулей и пакетов по HTTP/HTTPS:
    url_hook  — path-хук, который получает HTML-страницу по URL и находит
                ссылки на .py-файлы (модули) и каталоги (пакеты);
    URLFinder — ищет спецификацию модуля/пакета среди найденных имён;
    URLLoader — скачивает исходный код по URL и выполняет его.

Запуск:
    python activation_script.py                       # GitHub Pages (по умолчанию)
    python activation_script.py http://localhost:8000 # локальный http.server
    python -i activation_script.py                    # интерактивный режим
"""

import re
import sys
from importlib.abc import PathEntryFinder
from importlib.util import spec_from_loader

import requests


REMOTE_URL = "https://sacha45454-png.github.io/remote-import-lab/rootserver"
LOCAL_URL = "http://localhost:8000"


class URLLoader:
    """Загружает модуль/пакет по URL (через requests) и выполняет его код."""

    def create_module(self, spec):
        # Возвращаем None, чтобы Python создал обычный объект модуля сам.
        return None

    def exec_module(self, module):
        origin = module.__spec__.origin
        try:
            response = requests.get(origin, timeout=10)
            response.raise_for_status()
        except requests.RequestException as exc:
            # Обработка ситуации, когда модуль уже найден, но скачать его не удалось.
            raise ImportError(
                f"Не удалось загрузить модуль по адресу {origin}: {exc}"
            ) from exc

        # response.content — байты: compile() сам учтёт кодировку файла (PEP 263).
        source = response.content
        code = compile(source, origin, mode="exec")
        exec(code, module.__dict__)


class URLFinder(PathEntryFinder):
    """Ищет модули и пакеты по списку ссылок, полученному с HTTP-страницы."""

    def __init__(self, url, available):
        self.url = url
        self.available = available

    def find_spec(self, fullname, target=None):
        # Для подмодуля fullname имеет вид "mypackage.mymodule",
        # поэтому берём только последнюю часть имени.
        name = fullname.rpartition(".")[2]
        kind = self.available.get(name)
        if kind is None:
            return None

        if kind == "package":
            origin = f"{self.url}/{name}/__init__.py"
            # is_package=True сообщает importlib, что это пакет, а не одиночный модуль.
            spec = spec_from_loader(
                fullname, URLLoader(), origin=origin, is_package=True
            )
            if spec is not None:
                # Где искать подмодули пакета: там же, но в каталоге пакета.
                spec.submodule_search_locations = [f"{self.url}/{name}"]
            return spec

        origin = f"{self.url}/{name}.py"
        return spec_from_loader(fullname, URLLoader(), origin=origin)


def url_hook(some_str):
    """
    Path-хук для URL-путей.

    Если путь не начинается с http:// или https://, выбрасываем ImportError,
    чтобы importlib передал путь другим хукам. Если хост недоступен —
    обрабатываем исключение и возвращаем пустой URLFinder (задание *).
    """
    if not some_str.startswith(("http://", "https://")):
        raise ImportError

    url = some_str.rstrip("/")
    try:
        response = requests.get(some_str, timeout=5)
        response.raise_for_status()
    except requests.RequestException as exc:
        print(
            f"[url_hook] Хост {url} недоступен ({type(exc).__name__}): "
            "импорт модулей с него невозможен",
            file=sys.stderr,
        )
        return URLFinder(url, {})

    page = response.text
    links = re.findall(r'href\s*=\s*["\']([^"\']+)["\']', page, flags=re.IGNORECASE)

    available = {}
    for link in links:
        if (
            link.startswith(("?", "#", "/", "..", "mailto:"))
            or "://" in link
        ):
            continue
        if link.endswith(".py"):
            available[link[:-3]] = "module"
        elif link.endswith("/"):
            available[link[:-1]] = "package"
    return URLFinder(url, available)


# Регистрируем хук (без дублирования при повторном запуске скрипта в -i).
if url_hook not in sys.path_hooks:
    sys.path_hooks.append(url_hook)

# Сбрасываем кэш импортера для URL-путей, если скрипт запускали повторно.
for cached_path in list(sys.path_importer_cache):
    if isinstance(cached_path, str) and cached_path.startswith(("http://", "https://")):
        del sys.path_importer_cache[cached_path]

print("Path hooks успешно добавлены!")


def test_unavailable_host():
    """Задание *: проверяем, что недоступный хост не ломает импорт."""
    print("\n=== Проверка недоступного хоста (задание *) ===")
    dead_url = "http://127.0.0.1:9"
    sys.path.append(dead_url)
    try:
        import mypackage  # noqa: F401
    except ModuleNotFoundError as exc:
        print("Импорт с недоступного хоста корректно обработан:", exc)
    else:
        print("Неожиданно: модуль импортирован с недоступного хоста")
    finally:
        sys.path.remove(dead_url)


def run_demo(url):
    """Выполняем удалённый импорт пакета mypackage с указанного URL."""
    print(f"\n=== Удалённый импорт из {url} ===")
    sys.path.append(url)

    try:
        import mypackage
        from mypackage import mymodule, utils
    except ImportError as exc:
        print("[ОШИБКА] Не удалось выполнить удалённый импорт:", exc)
        print("Убедитесь, что сервер (локальный или GitHub Pages) доступен.")
        return False

    print("Пакет загружен из:", mypackage.__spec__.origin)
    print("Подмодуль загружен из:", mymodule.__spec__.origin)
    print("Информация о пакете:", mypackage.package_info())
    mymodule.myfoo()
    print("hello():", mypackage.hello())
    print("add(2, 3):", mymodule.add(2, 3))
    print("reverse('abc'):", utils.reverse("abc"))
    print("shout('привет'):", utils.shout("привет"))
    print("\n--- Результат ---")
    print("Удалённый импорт пакета и его подмодулей выполнен успешно.")
    return True


if __name__ == "__main__":
    args = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
    source_url = args[0] if args else REMOTE_URL
    test_unavailable_host()
    run_demo(source_url)
