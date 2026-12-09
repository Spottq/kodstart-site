from __future__ import annotations

from datetime import datetime, timezone as dt_timezone
import os

from .base import (
    BaseParser,
    ParsedInternship,
    clean_text,
    normalize_city,
    normalize_schedule,
    normalize_work_format,
)


class SuperJobParser(BaseParser):
    source_key = 'superjob'
    source_name = 'SuperJob'
    endpoint = 'https://api.superjob.ru/2.0/vacancies/'

    SEARCH_PARAMS = (
        {'keyword': 'стажер', 'town': 4, 'experience': 1, 'count': 100},
        {'keyword': 'стажировка', 'town': 4, 'count': 100},
        {'keyword': 'практикант', 'town': 4, 'count': 50},
    )

    def fetch(self) -> list[ParsedInternship]:
        api_key = os.environ.get('SUPERJOB_API_KEY', '').strip()
        if not api_key:
            return []

        items_by_id: dict[str, ParsedInternship] = {}
        headers = {'X-Api-App-Id': api_key}
        for params in self.SEARCH_PARAMS:
            response = self.get(self.endpoint, headers=headers, params=params)
            payload = response.json()
            for raw in payload.get('objects', []):
                if not isinstance(raw, dict):
                    continue
                item = self._parse_item(raw)
                if item and item.external_id not in items_by_id:
                    items_by_id[item.external_id] = item
        return list(items_by_id.values())

    def _parse_item(self, raw: dict) -> ParsedInternship | None:
        vac_id = str(raw.get('id') or '').strip()
        title = clean_text(raw.get('profession'))
        source_url = (raw.get('link') or '').strip()
        if not vac_id or not title or not source_url:
            return None

        company_name = clean_text(raw.get('firm_name')) or 'Компания на SuperJob'
        town_obj = raw.get('town') if isinstance(raw.get('town'), dict) else {}
        city = normalize_city(town_obj.get('title'))

        currency = (raw.get('currency') or '').lower()
        salary = raw.get('payment_from')
        salary_to = raw.get('payment_to')
        if raw.get('agreement') or (currency and currency not in ('rub', 'rur', '₽')):
            salary = None
            salary_to = None

        place_title = clean_text((raw.get('place_of_work') or {}).get('title') if isinstance(raw.get('place_of_work'), dict) else '')
        if 'территории работодателя' in place_title.lower():
            work_format = 'office'
        else:
            work_format = normalize_work_format(place_title)

        requirements = clean_text(raw.get('candidat'))
        conditions = clean_text(raw.get('work'))

        type_title = clean_text((raw.get('type_of_work') or {}).get('title') if isinstance(raw.get('type_of_work'), dict) else '')
        schedule = (
            normalize_schedule(type_title)
            or normalize_schedule(conditions)
            or normalize_schedule(requirements)
        )

        edu_obj = raw.get('education') if isinstance(raw.get('education'), dict) else {}
        education = clean_text(edu_obj.get('title'))

        cat_parts: list[str] = []
        for cat in raw.get('catalogues') or []:
            if not isinstance(cat, dict):
                continue
            if cat.get('title'):
                cat_parts.append(clean_text(cat.get('title')))
            for pos in cat.get('positions') or []:
                if isinstance(pos, dict) and pos.get('title'):
                    cat_parts.append(clean_text(pos.get('title')))

        skills: list[str] = []
        for sk in raw.get('professionalSkills') or []:
            if isinstance(sk, dict) and sk.get('title'):
                skills.append(clean_text(sk.get('title')))
            elif isinstance(sk, str) and sk.strip():
                skills.append(clean_text(sk))

        published_at = None
        ts = raw.get('date_published')
        if isinstance(ts, (int, float)) and ts > 0:
            published_at = datetime.fromtimestamp(ts, tz=dt_timezone.utc)

        return ParsedInternship(
            external_id=vac_id,
            source_key=self.source_key,
            source_name=self.source_name,
            source_url=source_url,
            title=title,
            company_name=company_name,
            city=city,
            work_format=work_format,
            schedule=schedule,
            salary=int(salary) if isinstance(salary, (int, float)) and salary > 0 else None,
            salary_to=int(salary_to) if isinstance(salary_to, (int, float)) and salary_to > 0 else None,
            requirements=requirements,
            conditions=conditions,
            skills=skills,
            raw_category=' '.join(cat_parts),
            education=education,
            published_at=published_at,
            is_internship_source=False,
        )
