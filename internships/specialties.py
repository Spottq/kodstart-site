"""Справочник специальностей КМПО РАНХиГС и классификатор-фильтр стажировок."""

from __future__ import annotations

import re

DEPARTMENT_CHOICES = [
    ('it', 'Информационные технологии'),
    ('economics', 'Экономика, финансы и логистика'),
    ('law_docs', 'Право и документоведение'),
    ('service_land', 'Сервис, туризм и землеустройство'),
]

SPECIALTIES = [
    # Информационные технологии
    ('09.02.06', '09.02.06 · Сетевое и системное администрирование', 'it'),
    ('09.02.07', '09.02.07 · Информационные системы и программирование', 'it'),
    ('09.02.11', '09.02.11 · Разработка и управление программным обеспечением', 'it'),
    ('09.02.12', '09.02.12 · Техническая эксплуатация и сопровождение информационных систем', 'it'),
    ('09.02.13', '09.02.13 · Интеграция решений с применением технологий искусственного интеллекта', 'it'),
    # Экономика, финансы и логистика
    ('38.02.01', '38.02.01 · Экономика и бухгалтерский учет', 'economics'),
    ('38.02.02', '38.02.02 · Страховое дело', 'economics'),
    ('38.02.03', '38.02.03 · Операционная деятельность в логистике', 'economics'),
    ('38.02.06', '38.02.06 · Финансы', 'economics'),
    ('38.02.07', '38.02.07 · Банковское дело', 'economics'),
    # Право и документоведение
    ('40.02.04', '40.02.04 · Юриспруденция', 'law_docs'),
    ('46.02.01', '46.02.01 · Документационное обеспечение управления и архивоведение', 'law_docs'),
    ('46.02.02', '46.02.02 · Цифровая трансформация документированных сфер', 'law_docs'),
    # Сервис, туризм и землеустройство
    ('43.02.16', '43.02.16 · Туризм и гостеприимство', 'service_land'),
    ('21.02.19', '21.02.19 · Землеустройство и земельно-имущественные отношения', 'service_land'),
]

SPECIALTY_CHOICES = [(code, label) for code, label, _ in SPECIALTIES]
SPECIALTY_TO_DEPARTMENT = {code: dept for code, _, dept in SPECIALTIES}
SPECIALTY_LABELS = dict(SPECIALTY_CHOICES)
DEPARTMENT_LABELS = dict(DEPARTMENT_CHOICES)

SPECIALTY_GROUPS = [
    (
        dept_label,
        [(code, label) for code, label, dept in SPECIALTIES if dept == dept_code],
    )
    for dept_code, dept_label in DEPARTMENT_CHOICES
]


def get_department_for_specialty(code: str) -> str:
    """Возвращает код отделения КМПО для кода специальности."""
    return SPECIALTY_TO_DEPARTMENT.get(code, '')


def get_specialty_label(code: str) -> str:
    """Возвращает человекочитаемое название специальности КМПО."""
    return SPECIALTY_LABELS.get(code, code)


_INTERN_MARKERS = (
    'стажер',
    'стажёр',
    'стажировк',
    'практикант',
    'практик',
    'intern',
    'trainee',
    'младш',
    'помощник',
    'ассистент',
    'начинающ',
    'junior',
    'без опыта',
)

_SENIOR_MARKERS = (
    'senior',
    'lead',
    'руководитель отдела',
    'директор',
    'главный бухгалтер',
    'начальник',
    'head of',
    'principal',
    'архитектор',
    'team lead',
    'тимлид',
    'старший',
    'ведущий',
)

_BLACKLIST_MARKERS = (
    # Медицина
    'врач',
    'медицин',
    'фармацевт',
    'стоматолог',
    'медсестр',
    'ветеринар',
    'medical',
    'pharma',
    'клиник',
    'терапевт',
    'педиатр',
    'хирург',
    # Недвижимость / массовые продажи / сервис-оффлайн
    'риелтор',
    'риэлтор',
    'агент по недвижимости',
    'продавец',
    'кассир',
    'курьер',
    'водител',
    'грузчик',
    'кладовщик-грузчик',
    'официант',
    'бариста',
    'повар',
    'пекарь',
    'парикмахер',
    'маникюр',
    'охранник',
    'лоцман',
    'матрос',
    'моряк',
    'уборщ',
    'мерчендайзер',
    'промоутер',
    'колл-центр',
    'оператор call-центра',
    # Рабочие / строительные профессии
    'слесарь',
    'сварщик',
    'токарь',
    'электрик',
    'электромонтажник',
    'автомеханик',
    'строител',
    'прораб',
    'маляр',
    'штукатур',
    'ремонтировщик',
    'комбайн',
    'машинист',
    'разнорабоч',
    'комплектовщик',
    'монтажник',
    'упаковщик',
    'арматурщик',
    'рабочий персонал',
    # Педагогика / творчество / HR / SMM
    'учитель',
    'преподаватель',
    'воспитатель',
    'smm',
    'таргетолог',
    'копирайтер',
    'дизайнер интерьеров',
    'графический дизайнер',
    'видеомонтажер',
    'рекрутер',
    'hr-менеджер',
    'менеджер по персоналу',
    'pr-менеджер',
)

# Корни/фразы для взвешенного скоринга по 15 специальностям КМПО
_SPECIALTY_KEYWORDS: dict[str, tuple[str, ...]] = {
    '09.02.06': (
        'системный администратор',
        'сисадмин',
        'сетевой инженер',
        'devops',
        'linux',
        'сетевое администрирование',
        'администрирование сетей',
        'инфраструктур',
        'network engineer',
        'sysadmin',
        'cisco',
        'mikrotik',
        'vmware',
        'active directory',
    ),
    '09.02.07': (
        'программист',
        'frontend',
        'фронтенд',
        'backend',
        'бэкенд',
        'fullstack',
        'фуллстек',
        'веб-разработчик',
        'web-разработчик',
        'python',
        'javascript',
        'typescript',
        'react',
        'vue',
        'angular',
        'django',
        'fastapi',
        'php',
        '1с-программист',
        'разработчик 1с',
        'программист 1с',
        'информационные системы',
        'базы данных',
        'sql',
        'postgresql',
    ),
    '09.02.11': (
        'разработка по',
        'разработчик по',
        'software engineer',
        'software developer',
        'тестировщик',
        'автотест',
        'qa',
        'java',
        'c#',
        'c++',
        'golang',
        'go-разработчик',
        'kotlin',
        'swift',
        'mobile',
        'android',
        'ios',
        'управление по',
        'разработчик',
    ),
    '09.02.12': (
        'техническая поддержка',
        'техподдержка',
        'helpdesk',
        'help desk',
        'service desk',
        'сопровождение информационных систем',
        'инженер поддержки',
        'it-поддержка',
        'ит-поддержка',
        'внедрение 1с',
        'системный аналитик',
        'эксплуатация ис',
        'сопровождение по',
        'специалист поддержки',
    ),
    '09.02.13': (
        'искусственный интеллект',
        'машинное обучение',
        'machine learning',
        'data science',
        'data scientist',
        'нейросет',
        'computer vision',
        'аналитик данных',
        'data analyst',
        'big data',
        'deep learning',
        'nlp',
        'llm',
        'ml-инженер',
        'ai-инженер',
        'ии-',
    ),
    '38.02.01': (
        'бухгалтер',
        'бухгалтери',
        'бухучет',
        'бухучёт',
        'экономист',
        'экономик',
        'аудит',
        'налогов',
        '1с бухгалтерия',
        '1с:бухгалтерия',
        'первичная документация',
        'мсфо',
        'рсбу',
    ),
    '38.02.02': (
        'страхован',
        'страховой',
        'андеррайт',
        'актуарий',
        'урегулирование убытков',
        'осаго',
        'каско',
        'ингосстрах',
        'росгосстрах',
        'согаз',
        'ресо',
    ),
    '38.02.03': (
        'логист',
        'логистик',
        'цепочки поставок',
        'supply chain',
        'вэд',
        'таможен',
        'транспортная логистика',
        'складская логистика',
        'закупк',
        'экспедитор',
        'диспетчер логистик',
    ),
    '38.02.06': (
        'финансист',
        'финансов',
        'финансы',
        'казначейств',
        'бюджетирован',
        'инвестиц',
        'финмониторинг',
        'финансовый аналитик',
        'корпоративные финансы',
        'fintech',
        'финтех',
        'финансовый контрол',
    ),
    '38.02.07': (
        'банковск',
        'кредитный',
        'операционист',
        'ипотечн',
        'банковское дело',
        'клиентский менеджер банка',
        'риск-менеджмент',
        'комплаенс',
        'расчетно-кассовое',
        'лизинг',
        'эквайринг',
    ),
    '40.02.04': (
        'юрист',
        'юрисконсульт',
        'юридическ',
        'правовой',
        'правовед',
        'договорная работа',
        'судебн',
        'нотариус',
        'адвокат',
        'комплаенс-юрист',
        'legal',
        'претензионно-исков',
    ),
    '46.02.01': (
        'делопроизводител',
        'делопроизводств',
        'документооборот',
        'документовед',
        'архивариус',
        'архивоведен',
        'секретарь-делопроизводитель',
        'специалист по документообороту',
        'канцеляри',
        'документационное обеспечение',
    ),
    '46.02.02': (
        'электронный документооборот',
        'эдо',
        'сэд',
        'цифровая трансформация',
        'цифровизация документооборота',
        'directum',
        'docsvision',
        '1с документооборот',
        '1с:документооборот',
        'архивирование данных',
    ),
    '43.02.16': (
        'туризм',
        'туроператор',
        'турагент',
        'гостиничн',
        'отель',
        'гостеприимств',
        'бронирован',
        'портье',
        'администратор гостиницы',
        'ресепшн',
        'hospitality',
        'экскурсовод',
    ),
    '21.02.19': (
        'землеустройств',
        'кадастр',
        'геодези',
        'земельно-имуществен',
        'межеван',
        'картограф',
        'градостроительств',
        'росреестр',
        'бти',
        'гис',
        'gis',
    ),
}

# Короткие/латинские токены, требующие проверки границ слова
_WORD_BOUNDARY_KEYWORDS = {
    'qa',
    'ai',
    'ml',
    'nlp',
    'llm',
    'it',
    'gis',
    'гис',
    'эдо',
    'сэд',
    'бти',
    'вэд',
    'sql',
    'php',
    'java',
    'c#',
    'c++',
    'intern',
    'trainee',
    'junior',
    'спо',
    'пту',
}

_PREFIX_BOUNDARY_KEYWORDS = {'водител'}

_COLLEGE_SIGNALS = (
    'спо',
    'колледж',
    'техникум',
    'среднее профессиональное',
    'среднего профессионального',
    'среднее специальное',
    'ссуз',
    'пту',
)

_HIGHER_EDU_FIELD_MARKERS = (
    'высш',
    'бакалавр',
    'магистр',
    'специалитет',
    'аспирант',
)

_UNIVERSITY_ONLY_TEXT_MARKERS = (
    'высшее образование',
    'высшего образования',
    'незаконченное высшее',
    'неоконченное высшее',
    'студентов вуз',
    'студенты вуз',
    'выпускников вуз',
    'выпускники вуз',
    'обучение в вуз',
    'учишься в вуз',
    'студент вуз',
    'студентам вуз',
    'бакалавриат',
    'магистратур',
    'специалитет',
    'аспирантур',
    'bachelor',
    'master degree',
    '5 курс',
    '5-й курс',
    '6 курс',
    '6-й курс',
    '5-6 курс',
    'лидерская программа',
    'management trainee',
    'бизнес-школ',
    'бизнес школ',
)


def _contains_keyword(text: str, keyword: str) -> bool:
    if not text:
        return False
    if keyword in _PREFIX_BOUNDARY_KEYWORDS:
        pattern = rf'(?<![a-zа-яё0-9]){re.escape(keyword)}'
        return bool(re.search(pattern, text))
    if keyword in _WORD_BOUNDARY_KEYWORDS:
        pattern = rf'(?<![a-zа-яё0-9]){re.escape(keyword)}(?![a-zа-яё0-9])'
        return bool(re.search(pattern, text))
    return keyword in text


def _count_keyword_hits(text: str, keywords: tuple[str, ...]) -> int:
    return sum(1 for kw in keywords if _contains_keyword(text, kw))


def classify_internship(
    title: str,
    description: str = '',
    skills: list[str] | tuple[str, ...] | None = None,
    category: str = '',
    education: str = '',
    is_internship_source: bool = False,
) -> tuple[str, str] | None:
    """Определяет (specialty_code, department_code) для вакансии или None, если она не подходит КМПО."""
    title_norm = (title or '').strip().lower()
    if not title_norm:
        return None

    desc_norm = (description or '').lower()
    cat_norm = (category or '').lower()
    edu_norm = (education or '').lower()
    skills_norm = ' '.join(skills or ()).lower()

    # Фильтр 1: проверка стажёрского/начального уровня (с границами для латинских маркеров)
    if any(_contains_keyword(title_norm, marker) for marker in _SENIOR_MARKERS):
        return None
    if not is_internship_source:
        combined_level_text = f'{title_norm} {cat_norm}'
        if not any(_contains_keyword(combined_level_text, marker) for marker in _INTERN_MARKERS):
            return None

    # Фильтр 2: отсеивание вакансий с требованием высшего образования / только для вузов
    full_text = f'{title_norm} {desc_norm} {cat_norm}'
    has_college_mention = any(_contains_keyword(full_text, kw) for kw in _COLLEGE_SIGNALS) or any(
        _contains_keyword(edu_norm, kw) for kw in _COLLEGE_SIGNALS
    )
    if edu_norm and any(marker in edu_norm for marker in _HIGHER_EDU_FIELD_MARKERS) and not has_college_mention:
        return None
    if any(marker in full_text for marker in _UNIVERSITY_ONLY_TEXT_MARKERS) and not has_college_mention:
        return None

    # Фильтр 3: отсеивание заведомо непрофильных профессий
    if any(_contains_keyword(title_norm, bad) for bad in _BLACKLIST_MARKERS) or any(
        _contains_keyword(cat_norm, bad) for bad in _BLACKLIST_MARKERS
    ):
        return None

    # Дополнительная защита для "недвижимость": допускается только при явном кадастровом/земельном профиле
    if 'недвижимост' in title_norm and not any(
        kw in f'{title_norm} {desc_norm}'
        for kw in ('кадастр', 'землеустройств', 'земельно-имуществен', 'бти', 'росреестр')
    ):
        return None

    # Фильтр 3: взвешенный скоринг по 15 специальностям КМПО
    best_code = ''
    best_score = 0
    for code, _, _ in SPECIALTIES:
        keywords = _SPECIALTY_KEYWORDS.get(code, ())
        title_hits = _count_keyword_hits(title_norm, keywords)
        skills_hits = _count_keyword_hits(skills_norm, keywords)
        cat_hits = _count_keyword_hits(cat_norm, keywords)
        desc_hits = _count_keyword_hits(desc_norm, keywords)

        # Требуем минимум одно прямое совпадение в заголовке, навыках или категории,
        # чтобы случайное слово в длинном описании не пропускало нерелевантную вакансию
        if title_hits == 0 and skills_hits == 0 and cat_hits == 0:
            continue

        score = title_hits * 3 + skills_hits * 2 + cat_hits * 2 + min(desc_hits, 3)
        if score > best_score:
            best_score = score
            best_code = code

    if best_score < 3 or not best_code:
        return None

    return best_code, SPECIALTY_TO_DEPARTMENT[best_code]
