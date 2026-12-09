"""Парсер стажировок с Хабр Карьеры (career.habr.com)."""

from __future__ import annotations

from .base import (
    BaseParser,
    ParsedInternship,
    clean_text,
    normalize_city,
    normalize_schedule,
    normalize_work_format,
    parse_iso_datetime,
)


class HabrCareerParser(BaseParser):
    source_key = 'habr'
    source_name = 'Хабр Карьера'
    base_url = 'https://career.habr.com'

    ENDPOINTS = (
        'https://career.habr.com/api/frontend/vacancies?qid=1&type=all&per_page=25',
        'https://career.habr.com/api/frontend/vacancies?q=%D1%81%D1%82%D0%B0%D0%B6%D0%B5%D1%80&type=all&per_page=25',
    )

    def fetch(self) -> list[ParsedInternship]:
        items_by_id: dict[str, ParsedInternship] = {}
        for url in self.ENDPOINTS:
            response = self.get(url)
            payload = response.json()
            for raw in payload.get('list', []):
                item = self._parse_item(raw)
                if item and item.external_id not in items_by_id:
                    items_by_id[item.external_id] = item
        return list(items_by_id.values())

    def _parse_item(self, raw: dict) -> ParsedInternship | None:
        vac_id = str(raw.get('id') or '').strip()
        href = raw.get('href') or ''
        title = clean_text(raw.get('title'))
        if not vac_id or not title or not href:
            return None

        source_url = href if href.startswith('http') else f'{self.base_url}{href}'
        company_obj = raw.get('company') or {}
        company_name = clean_text(company_obj.get('title')) or 'Компания на Хабр Карьере'

        location_obj = raw.get('location') or {}
        city_candidates: list[str] = []
        for loc in (raw.get('locations') or []):
            if isinstance(loc, dict) and loc.get('title'):
                norm = normalize_city(loc.get('title'))
                if norm:
                    city_candidates.append(norm)
        if 'Москва' in city_candidates:
            city = 'Москва'
        elif city_candidates:
            city = city_candidates[0]
        else:
            city = normalize_city(location_obj.get('title'))
        is_remote = bool(raw.get('remoteWork'))
        work_format = normalize_work_format('', is_remote=is_remote) or ('office' if city else '')

        salary_obj = raw.get('salary') or {}
        raw_from = salary_obj.get('from')
        raw_to = salary_obj.get('to')
        currency = (salary_obj.get('currency') or '').lower()
        if currency and currency not in ('rur', 'rub', '₽'):
            salary_from = None
            salary_to = None
            salary_text = clean_text(salary_obj.get('formatted'))
        else:
            salary_from = int(raw_from) if isinstance(raw_from, (int, float)) and raw_from > 0 else None
            salary_to = int(raw_to) if isinstance(raw_to, (int, float)) and raw_to > 0 else None
            salary_text = '' if (salary_from or salary_to) else clean_text(salary_obj.get('formatted'))

        divisions = [clean_text(d.get('title')) for d in (raw.get('divisions') or []) if d.get('title')]
        skills = [clean_text(s.get('title')) for s in (raw.get('skills') or []) if s.get('title')]
        qual_title = clean_text((raw.get('salaryQualification') or {}).get('title'))
        is_intern = 'стаж' in qual_title.lower() or 'intern' in qual_title.lower()

        published_at = parse_iso_datetime((raw.get('publishedDate') or {}).get('date'))

        conditions_parts = []
        if qual_title:
            conditions_parts.append(f'Уровень: {qual_title}')
        if divisions:
            conditions_parts.append(f'Специализация: {", ".join(divisions)}')
        if is_remote:
            conditions_parts.append('Возможна удалённая работа')

        return ParsedInternship(
            external_id=vac_id,
            source_key=self.source_key,
            source_name=self.source_name,
            source_url=source_url,
            title=title,
            company_name=company_name,
            city=city,
            work_format=work_format,
            schedule=normalize_schedule(raw.get('employment')),
            salary=salary_from,
            salary_to=salary_to,
            salary_text=salary_text,
            requirements='',
            conditions='\n'.join(conditions_parts),
            skills=skills,
            raw_category=' '.join(divisions + ([qual_title] if qual_title else [])),
            published_at=published_at,
            is_internship_source=is_intern,
        )
