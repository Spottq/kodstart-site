"""Базовые типы и утилиты для парсеров стажировок."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import html
import re

import requests

DEFAULT_HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/131.0.0.0 Safari/537.36'
    ),
    'Accept-Language': 'ru-RU,ru;q=0.9,en;q=0.8',
}

_KNOWN_CITIES = (
    'Москва',
    'Санкт-Петербург',
    'Новосибирск',
    'Екатеринбург',
    'Казань',
    'Красноярск',
    'Нижний Новгород',
    'Челябинск',
    'Уфа',
    'Краснодар',
    'Самара',
    'Ростов-на-Дону',
    'Омск',
    'Воронеж',
    'Пермь',
)


@dataclass
class ParsedInternship:
    external_id: str
    source_key: str
    source_name: str
    source_url: str
    title: str
    company_name: str
    city: str = ''
    work_format: str = ''
    schedule: str = ''
    duration: str = ''
    salary: int | None = None
    salary_to: int | None = None
    salary_text: str = ''
    requirements: str = ''
    conditions: str = ''
    skills: list[str] = field(default_factory=list)
    raw_category: str = ''
    education: str = ''
    published_at: datetime | None = None
    is_internship_source: bool = False


def clean_text(raw: str | None) -> str:
    """Очищает HTML-теги и лишние пробелы."""
    if not raw:
        return ''
    text = html.unescape(str(raw))
    text = re.sub(r'<br\s*/?>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'[ \t\r\f\v]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def normalize_city(raw: str | None) -> str:
    """Приводит название города к единому формату каталога."""
    text = clean_text(raw)
    if not text:
        return ''
    lowered = text.lower()
    if 'санкт-петербург' in lowered or 'петербург' in lowered or 'спб' in lowered:
        return 'Санкт-Петербург'
    if 'москва' in lowered or 'московская область' in lowered or 'зеленоград' in lowered:
        return 'Москва'
    for city in _KNOWN_CITIES:
        if city.lower() in lowered:
            return city
    # Убираем префикс "г. " и метро после запятой
    text = re.sub(r'^(?:г\.|город)\s*', '', text, flags=re.IGNORECASE)
    text = text.split(',')[0].strip()
    return text[:100]


def _coerce_text(raw) -> str:
    if isinstance(raw, dict):
        raw = raw.get('name') or raw.get('title') or raw.get('value') or ''
    return str(raw or '')


def normalize_work_format(raw: str | dict | None, is_remote: bool = False) -> str:
    if is_remote:
        return 'remote'
    text = _coerce_text(raw).lower()
    if 'гибрид' in text or 'hybrid' in text:
        return 'hybrid'
    if 'удал' in text or 'remote' in text or 'дистанц' in text:
        return 'remote'
    if 'офис' in text or 'на месте' in text or 'office' in text or 'очн' in text:
        return 'office'
    return ''


def normalize_schedule(raw: str | dict | None) -> str:
    text = _coerce_text(raw).lower()
    if 'гибк' in text or 'свобод' in text or 'flexible' in text:
        return 'flexible'
    if 'неполн' in text or 'частич' in text or 'part' in text or 'совмещ' in text:
        return 'part_time'
    if 'полн' in text or 'full' in text or '5/2' in text:
        return 'full_time'
    return ''


def parse_iso_datetime(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(str(raw).replace('Z', '+00:00'))
    except ValueError:
        return None


_SALARY_INLINE_RE = re.compile(
    r'(?:[\s,|/—–(-]*)'
    r'(?:от\s+|до\s+)?'
    r'\d[\d\s\u00a0\u202f]{2,}'
    r'(?:\s*(?:[-–—]|до)\s*\d[\d\s\u00a0\u202f]{2,})?'
    r'\s*(?:₽|руб\.?)'
    r'(?:\s*(?:/\s*(?:мес\.?|месяц|час|смену)|в\s+(?:месяц|час)|за\s+смену))?'
    r'\)?',
    re.IGNORECASE,
)


def parse_salary_text(raw: str | None) -> tuple[int | None, int | None, str]:
    """Разбирает строку зарплаты в (salary_from, salary_to, salary_text)."""
    cleaned = clean_text(raw)
    if not cleaned:
        return None, None, ''

    lowered = re.sub(r'\s*/\s*', '/', cleaned.lower())
    foreign_tokens = ('$', '€', 'usd', 'eur', 'kzt', 'byn', '₸')
    hourly_tokens = ('в час', '/час', 'за смену', '/смену', 'в день', '/день')
    if any(tok in lowered for tok in foreign_tokens) or any(tok in lowered for tok in hourly_tokens):
        return None, None, cleaned[:120]

    has_rub = ('₽' in cleaned) or ('руб' in lowered)
    raw_nums = re.findall(r'\d[\d\s\u00a0\u202f]*', cleaned)
    nums = []
    for token in raw_nums:
        digits = re.sub(r'[\s\u00a0\u202f]+', '', token)
        if not digits:
            continue
        val = int(digits)
        if val >= 1000:
            nums.append(val)

    if not nums or (not has_rub and max(nums) < 5000):
        return None, None, ''

    if len(nums) >= 2:
        lo, hi = min(nums[0], nums[1]), max(nums[0], nums[1])
        return lo, hi, ''

    val = nums[0]
    if 'до' in lowered and 'от' not in lowered:
        return None, val, ''
    if 'от' in lowered:
        return val, None, ''
    return val, val, ''


def sanitize_title_and_salary(
    title: str,
    salary: int | None,
    salary_to: int | None,
    salary_text: str = '',
) -> tuple[str, int | None, int | None, str]:
    """Очищает заголовок от переносов и «утекшей» зарплаты, нормализует суммы."""
    cleaned_title = re.sub(r'\s+', ' ', clean_text(title)).strip()

    def _extract_from_title(match: re.Match[str]) -> str:
        nonlocal salary, salary_to, salary_text
        chunk = match.group(0)
        if salary is None and salary_to is None:
            p_from, p_to, p_text = parse_salary_text(chunk)
            if p_from is not None or p_to is not None:
                salary, salary_to = p_from, p_to
            elif p_text and not salary_text:
                salary_text = p_text
        return ' '

    cleaned_title = _SALARY_INLINE_RE.sub(_extract_from_title, cleaned_title)
    cleaned_title = re.sub(r'\s+', ' ', cleaned_title).strip(' \t\n\r-–—|/,')

    if salary is not None and salary < 0:
        salary = None
    if salary_to is not None and salary_to <= 0:
        salary_to = None
    if salary == 0 and salary_to:
        salary = None
    if salary and salary_to and salary_to < salary:
        salary, salary_to = salary_to, salary

    return cleaned_title, salary, salary_to, clean_text(salary_text)[:120]


class BaseParser:
    source_key: str = ''
    source_name: str = ''
    timeout: int = 12

    def __init__(self, session: requests.Session | None = None):
        self.session = session or requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)

    def get(self, url: str, **kwargs) -> requests.Response:
        kwargs.setdefault('timeout', self.timeout)
        response = self.session.get(url, **kwargs)
        response.raise_for_status()
        return response

    def fetch(self) -> list[ParsedInternship]:
        raise NotImplementedError
