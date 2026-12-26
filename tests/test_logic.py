# -*- coding: utf-8 -*-
"""Модульные тесты logic.py.

Запуск из корня проекта:
    python -m unittest discover -s tests -v

Ожидаемое поведение описано в Start.md / утверждённом списке проверок.
Часть тестов намеренно проверяет ПРАВИЛЬНОЕ поведение: если логика содержит
ошибку (например, summary или load_tasks), такой тест упадёт — это сигнал о баге.
"""
import json
import re
import tempfile
import unittest
from pathlib import Path

from logic import add_task, load_tasks, normalize_title, save_tasks, summary, toggle_task


def make_task(title='Дело одно', done=False):
    """Вспомогательная задача с корректной структурой."""
    return {'id': 'x' * 32, 'title': title, 'done': done}


# --- 1. normalize_title: валидация названия --------------------------------

class TestNormalizeTitle(unittest.TestCase):
    def test_обычная_строка(self):
        self.assertEqual(normalize_title('Полить цветы'), 'Полить цветы')

    def test_пробелы_по_краям_обрезаются(self):
        self.assertEqual(normalize_title('  Отчёт  '), 'Отчёт')

    def test_нижняя_граница_3_символа(self):
        self.assertEqual(normalize_title('Дел'), 'Дел')

    def test_два_символа_отклоняются(self):
        with self.assertRaises(ValueError):
            normalize_title('Де')

    def test_один_символ_отклоняется(self):
        with self.assertRaises(ValueError):
            normalize_title('Д')

    def test_верхняя_граница_60_символов(self):
        title = 'а' * 60
        self.assertEqual(normalize_title(title), title)

    def test_61_символ_отклоняется(self):
        with self.assertRaises(ValueError):
            normalize_title('а' * 61)

    def test_пустая_строка(self):
        with self.assertRaises(ValueError):
            normalize_title('')

    def test_строка_из_пробелов(self):
        with self.assertRaises(ValueError):
            normalize_title('     ')

    def test_после_обрезки_менее_3_символов(self):
        with self.assertRaises(ValueError):
            normalize_title('  Де  ')  # после strip -> 2 символа

    def test_нестроковые_значения(self):
        for value in (None, 123, 12.5, ['Дело'], {'a': 1}, b'Delo'):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_title(value)


# --- 2. summary: сводка по задачам -----------------------------------------

class TestSummary(unittest.TestCase):
    def test_пустой_список(self):
        self.assertEqual(summary([]), {'total': 0, 'active': 0, 'done': 0})

    def test_счётчики_по_признаку_done(self):
        tasks = [make_task('А', done=False), make_task('Б', done=True),
                 make_task('В', done=False), make_task('Г', done=True)]
        self.assertEqual(summary(tasks), {'total': 4, 'active': 2, 'done': 2})

    def test_все_готовы(self):
        tasks = [make_task('А', done=True), make_task('Б', done=True)]
        self.assertEqual(summary(tasks), {'total': 2, 'active': 0, 'done': 2})

    def test_все_активны(self):
        tasks = [make_task('А'), make_task('Б')]
        self.assertEqual(summary(tasks), {'total': 2, 'active': 2, 'done': 0})


# --- 3. load_tasks: чтение файла данных ------------------------------------

class TestLoadTasks(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / 'tasks.json'
        self.addCleanup(self.dir.cleanup)

    def write_raw(self, text):
        self.path.write_text(text, encoding='utf-8')

    def test_файл_не_существует(self):
        self.assertEqual(load_tasks(self.path), [])

    def test_корректный_файл_возвращает_задачи(self):
        tasks = [make_task('А', done=True)]
        self.write_raw(json.dumps({'schema': 1, 'tasks': tasks}))
        self.assertEqual(load_tasks(self.path), tasks)

    def test_корректный_файл_не_пустой_список(self):
        self.write_raw(json.dumps({'schema': 1, 'tasks': []}))
        self.assertEqual(load_tasks(self.path), [])

    def test_схема_не_1(self):
        self.write_raw(json.dumps({'schema': 2, 'tasks': []}))
        with self.assertRaises(ValueError):
            load_tasks(self.path)

    def test_схема_отсутствует(self):
        self.write_raw(json.dumps({'tasks': []}))
        with self.assertRaises(ValueError):
            load_tasks(self.path)

    def test_tasks_не_список(self):
        self.write_raw(json.dumps({'schema': 1, 'tasks': {'a': 1}}))
        with self.assertRaises(ValueError):
            load_tasks(self.path)

    def test_корень_не_словарь(self):
        self.write_raw(json.dumps([1, 2, 3]))
        with self.assertRaises(ValueError):
            load_tasks(self.path)

    def test_задача_с_лишним_полем(self):
        bad = [{'id': 'a' * 32, 'title': 'А', 'done': False, 'extra': 1}]
        self.write_raw(json.dumps({'schema': 1, 'tasks': bad}))
        with self.assertRaises(ValueError):
            load_tasks(self.path)

    def test_задача_с_пропущенным_полем(self):
        bad = [{'id': 'a' * 32, 'title': 'А'}]
        self.write_raw(json.dumps({'schema': 1, 'tasks': bad}))
        with self.assertRaises(ValueError):
            load_tasks(self.path)

    def test_неверные_типа_полей(self):
        cases = [
            [{'id': 1, 'title': 'А', 'done': False}],       # id не строка
            [{'id': 'a' * 32, 'title': 5, 'done': False}],  # title не строка
            [{'id': 'a' * 32, 'title': 'А', 'done': 'нет'}],  # done не bool
        ]
        for bad in cases:
            with self.subTest(task=bad):
                self.write_raw(json.dumps({'schema': 1, 'tasks': bad}))
                with self.assertRaises(ValueError):
                    load_tasks(self.path)

    def test_битый_json(self):
        self.write_raw('{не json')
        with self.assertRaises(json.JSONDecodeError):
            load_tasks(self.path)

    def test_кириллица_в_названиях(self):
        tasks = [make_task('Привет, мир')]
        self.write_raw(json.dumps({'schema': 1, 'tasks': tasks}, ensure_ascii=False))
        self.assertEqual(load_tasks(self.path), tasks)


# --- 4. save_tasks: запись файла -------------------------------------------

class TestSaveTasks(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / 'runtime' / 'tasks.json'
        self.addCleanup(self.dir.cleanup)

    def test_создаёт_каталог_при_необходимости(self):
        save_tasks(self.path, [])
        self.assertTrue(self.path.exists())

    def test_roundtrip_записал_прочитал(self):
        tasks = [make_task('А', done=True), make_task('Б')]
        save_tasks(self.path, tasks)
        self.assertEqual(load_tasks(self.path), tasks)

    def test_после_записи_нет_временного_файла(self):
        save_tasks(self.path, [make_task()])
        self.assertFalse(self.path.with_suffix('.tmp').exists())

    def test_перезапись_существующего_файла(self):
        save_tasks(self.path, [make_task('Старое')])
        save_tasks(self.path, [make_task('Новое')])
        self.assertEqual(load_tasks(self.path), [make_task('Новое')])

    def test_юникод_и_кириллица_сохраняются(self):
        tasks = [make_task('Ёлка — съёл ёжика')]
        save_tasks(self.path, tasks)
        raw = self.path.read_text(encoding='utf-8')
        self.assertIn('Ёлка', raw)
        self.assertEqual(load_tasks(self.path), tasks)

    def test_пустой_список(self):
        save_tasks(self.path, [])
        self.assertEqual(load_tasks(self.path), [])


# --- 5. add_task: добавление задачи ----------------------------------------

class TestAddTask(unittest.TestCase):
    def test_структура_новой_задачи(self):
        tasks = []
        task = add_task(tasks, 'Полить цветы')
        self.assertEqual(set(task), {'id', 'title', 'done'})
        self.assertFalse(task['done'])
        self.assertEqual(task['title'], 'Полить цветы')
        self.assertEqual(tasks, [task])

    def test_id_это_hex_uuid(self):
        tasks = []
        task = add_task(tasks, 'Дело')
        self.assertIsInstance(task['id'], str)
        self.assertRegex(task['id'], re.compile(r'^[0-9a-f]{32}$'))

    def test_id_уникальны(self):
        tasks = []
        a = add_task(tasks, 'Дело одно')
        b = add_task(tasks, 'Дело два')
        self.assertNotEqual(a['id'], b['id'])

    def test_название_нормализуется(self):
        tasks = []
        task = add_task(tasks, '  Отчёт  ')
        self.assertEqual(task['title'], 'Отчёт')

    def test_добавление_в_непустой_список(self):
        tasks = [make_task('Старое')]
        add_task(tasks, 'Новое')
        self.assertEqual(len(tasks), 2)

    def test_невалидное_название_список_не_изменяется(self):
        tasks = [make_task('Старое')]
        with self.assertRaises(ValueError):
            add_task(tasks, 'аб')
        self.assertEqual(len(tasks), 1)


# --- 6. toggle_task: переключение состояния --------------------------------

class TestToggleTask(unittest.TestCase):
    def setUp(self):
        self.tasks = [make_task('А', done=False), make_task('Б', done=True)]
        self.tasks[0]['id'] = 'a' * 32
        self.tasks[1]['id'] = 'b' * 32

    def test_активная_становится_готовой(self):
        task = toggle_task(self.tasks, 'a' * 32)
        self.assertTrue(task['done'])
        self.assertEqual(self.tasks[0]['done'], True)

    def test_готовая_становится_активной(self):
        task = toggle_task(self.tasks, 'b' * 32)
        self.assertFalse(task['done'])

    def test_двойное_переключение_возвращает_исходное(self):
        toggle_task(self.tasks, 'a' * 32)
        toggle_task(self.tasks, 'a' * 32)
        self.assertFalse(self.tasks[0]['done'])

    def test_другие_задачи_не_затронуты(self):
        toggle_task(self.tasks, 'a' * 32)
        self.assertTrue(self.tasks[1]['done'])

    def test_несуществующий_id(self):
        with self.assertRaises(KeyError):
            toggle_task(self.tasks, 'f' * 32)

    def test_пустой_список(self):
        with self.assertRaises(KeyError):
            toggle_task([], 'a' * 32)


# --- 7. Интеграционный сценарий: полный цикл --------------------------------

class TestFullCycle(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / 'runtime' / 'tasks.json'
        self.addCleanup(self.dir.cleanup)

    def test_загрузил_добавил_toggled_сохранил_перечитал(self):
        tasks = load_tasks(self.path)  # файла нет -> []
        self.assertEqual(tasks, [])

        first = add_task(tasks, 'Первое дело')
        second = add_task(tasks, 'Второе дело')
        toggle_task(tasks, second['id'])

        save_tasks(self.path, tasks)
        reloaded = load_tasks(self.path)

        self.assertEqual(reloaded, tasks)
        self.assertEqual(summary(reloaded), {'total': 2, 'active': 1, 'done': 1})
        by_id = {t['id']: t for t in reloaded}
        self.assertFalse(by_id[first['id']]['done'])
        self.assertTrue(by_id[second['id']]['done'])


if __name__ == '__main__':
    unittest.main()