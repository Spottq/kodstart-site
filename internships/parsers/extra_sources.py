"""Дополнительные источники из списка пользователя и метаданные каталога источников."""

from __future__ import annotations

KNOWN_SOURCES = [
    {
        'key': 'habr',
        'name': 'Хабр Карьера',
        'url': 'https://career.habr.com/',
        'enabled': True,
        'note': 'Публичное API стажировок в IT',
    },
    {
        'key': 'hh',
        'name': 'hh.ru',
        'url': 'https://hh.ru/stazhirovki',
        'enabled': True,
        'note': 'Поиск стажировок для студентов СПО без опыта',
    },
    {
        'key': 'trudvsem',
        'name': 'Работа России',
        'url': 'https://trudvsem.ru/',
        'enabled': True,
        'note': 'Официальное OpenData API',
    },
    {
        'key': 'fut',
        'name': 'FutureToday',
        'url': 'https://fut.ru/internship',
        'enabled': True,
        'note': 'Стажировки для студентов и выпускников',
    },
    {
        'key': 'changellenge',
        'name': 'Changellenge',
        'url': 'https://changellenge.com/vacancy/',
        'enabled': True,
        'note': 'Стажировки в банках, консалтинге и IT',
    },
    {
        'key': 'stadika',
        'name': 'Стадика',
        'url': 'https://russia.stadika.ru/internships',
        'enabled': True,
        'note': 'Программы стажировок крупных компаний (Сбер, Яндекс, Т-Банк и др.)',
    },
    {
        'key': 'talent_mos',
        'name': 'Правительство Москвы',
        'url': 'https://talent.mos.ru/internships/',
        'enabled': True,
        'note': 'Молодёжные карьерные проекты Москвы',
    },
    {
        'key': 'rsv',
        'name': 'Россия — страна возможностей',
        'url': 'https://rsv.ru/internships/',
        'enabled': False,
        'note': 'SPA-портал (требует браузерного рендера)',
    },
    {
        'key': 'facultetus',
        'name': 'Факультетус',
        'url': 'https://facultetus.ru/',
        'enabled': False,
        'note': 'Закрытая выдача для авторизованных студентов',
    },
    {
        'key': 'superjob',
        'name': 'SuperJob',
        'url': 'https://students.superjob.ru/stazhirovki/',
        'enabled': True,
        'note': 'Официальный REST API SuperJob',
    },
    {
        'key': 'finder',
        'name': 'Finder.work',
        'url': 'https://finder.work/',
        'enabled': False,
        'note': 'HTTP 403 для серверных запросов',
    },
    {
        'key': 'gossluzhba',
        'name': 'Госслужба',
        'url': 'https://gossluzhba.gov.ru/',
        'enabled': False,
        'note': 'SPA-портал без открытого списка стажировок',
    },
    {
        'key': 'mosmolodezh',
        'name': 'Молодёжь Москвы',
        'url': 'https://www.mosmolodezh.ru/',
        'enabled': False,
        'note': 'Событийный портал без единого API вакансий',
    },
    {
        'key': 'fkc_opk',
        'name': 'ФКЦ ОПК',
        'url': 'https://fkc-opk.ru/',
        'enabled': False,
        'note': 'Требует ручного добавления партнёрских программ',
    },
]
