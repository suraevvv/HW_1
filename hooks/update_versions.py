# -*- coding: utf-8 -*-
"""Сверка журнала версий с историей git.

Вызывается хуками post-commit и post-merge. Читает ВЕСЬ git log (включая
коммиты, пришедшие с удалённого репозитория через pull) и дописывает в
reports/versions.md записи обо всех коммитах, которых там ещё нет.
Дедупликация — по короткому хешу. Не падает при отсутствии файла или
таблицы — в таком случае создаёт журнал заново и выходит с кодом 0.
Номер версии — следующий по порядку (0.1, 0.2, ...) в хронологическом
порядке коммитов.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / 'reports' / 'versions.md'
HEADER = (
    '# Журнал версий\n'
    '\n'
    'Файл заполняется автоматически хуками `post-commit` и `post-merge`\n'
    '(скрипт `hooks/update_versions.py`): журнал сверяется с `git log` и\n'
    'дописывает все отсутствующие коммиты, включая пришедшие с pull.\n'
    'Строка попадает в файл уже после коммита и уедет в историю следующим\n'
    'коммитом.\n'
    '\n'
    '| Версия | Дата коммита | Тема коммита | Хеш |\n'
    '|--------|--------------|--------------|-----|\n'
)


def git(*args):
    return subprocess.check_output(['git'] + list(args), cwd=str(ROOT))


def main():
    try:
        # %x1f (unit separator) как разделитель полей — не встречается в темах
        raw = git('log', '--reverse', '--pretty=%h%x1f%cd%x1f%s', '--date=short')
    except subprocess.CalledProcessError:
        return 0  # git недоступен или не репозиторий — молча выходим с кодом 0

    commits = []
    for line in raw.decode('utf-8').splitlines():
        parts = line.split('\x1f')
        if len(parts) == 3:
            commits.append(parts)  # [хеш, дата, тема]

    if not LOG.exists():
        LOG.parent.mkdir(parents=True, exist_ok=True)
        LOG.write_text(HEADER, encoding='utf-8')

    text = LOG.read_text(encoding='utf-8')
    # Нормализуем переводы строк (файл мог быть дописан хуком в Windows с CRLF)
    if '\r\n' in text:
        text = text.replace('\r\n', '\n')
        LOG.write_text(text, encoding='utf-8')

    known = set(re.findall(r'^\|\s*\d+\.\d+\s*\|[^|]*\|[^|]*\|\s*([0-9a-f]+)\s*\|',
                           text, flags=re.MULTILINE))
    versions = re.findall(r'^\|\s*(\d+)\.(\d+)\s*\|', text, flags=re.MULTILINE)
    major, minor = (int(versions[-1][0]), int(versions[-1][1])) if versions else (0, 0)

    added = 0
    with LOG.open('a', encoding='utf-8') as f:
        for short, date, subject in commits:
            if short in known:
                continue
            minor += 1
            if minor >= 10:
                major, minor = major + 1, 0
            f.write(f'| {major}.{minor} | {date} | {subject} | {short} |\n')
            known.add(short)
            added += 1
    return 0


if __name__ == '__main__':
    sys.exit(main())