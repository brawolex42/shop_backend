#!/usr/bin/env python
import os
import sys
from pathlib import Path

# Путь до корня проекта (где лежит этот manage.py)
BASE_DIR = Path(__file__).resolve().parent

# Кладём src в начало sys.path, чтобы приоритетно импортировались пакеты из src/
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

def main():
    """Запуск административных команд Django."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)

if __name__ == "__main__":
    main()
