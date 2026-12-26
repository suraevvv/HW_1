# -*- coding: utf-8 -*-
"""Хук post-commit: дописывает строку в reports/versions.md.

Вызывается git после каждого коммита. Не падает при отсутствии файла
или таблицы — в таком случае создаёт журнал заново и выходит с кодом 0.
Номер версии — следующий по порядку (0.1, 0.2, ...).
"""
import datetime
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / 'reports' / 'versions.md'
HEADER = (
    '# Журнал версий\n'
    '\n'
    'Файл заполняется автоматически git-хуком `post-commit` (скрипт `hooks/update_versions.py`).\n'
    'Строка добавляется после каждого коммита; хеш становится известен только после коммита,\n'
    'поэтому запись уедет в историю следующим коммитом.\n'
    '\n'
    '| Версия | Дата коммита | Тема коммита | Хеш |\n'
    '|--------|--------------|--------------|-----|\n'
)


def git(*args):
    return subprocess.check_output(['git'] + list(args), cwd=str(ROOT)).decode('utf-8').strip()


def main():
    try:
        short = git('rev-parse', '--short', 'HEAD')
        subject = git('log', '-1', '--pretty=%s')
        date = git('log', '-1', '--pretty=%cd', '--date=short')
    except subprocess.CalledProcessError:
        return 0  # git недоступен — молча выходим с кодом 0

    if not LOG.exists():
        LOG.parent.mkdir(parents=True, exist_ok=True)
        LOG.write_text(HEADER, encoding='utf-8')

    text = LOG.read_text(encoding='utf-8')
    versions = re.findall(r'^\|\s*(\d+)\.(\d+)\s*\|', text, flags=re.MULTILINE)
    if versions:
        major, minor = int(versions[-1][0]), int(versions[-1][1])
    else:
        major, minor = 0, 0
    minor += 1
    if minor >= 10:
        major, minor = major + 1, 0
    version = f'{major}.{minor}'

    line = f'| {version} | {date} | {subject} | {short} |\n'
    with LOG.open('a', encoding='utf-8') as f:
        f.write(line)
    return 0


if __name__ == '__main__':
    sys.exit(main())