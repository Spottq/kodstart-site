from __future__ import annotations

from .base import (
    BaseParser,
    ParsedInternship,
    clean_text,
    normalize_city,
    normalize_schedule,
    normalize_work_format,
    parse_salary_text,
)


class TrudvsemParser(BaseParser):
    source_key = 'trudvsem'
    source_name = 'Работа России'
    timeout = 22

    ENDPOINTS = (
        'https://opendata.trudvsem.ru/api/v1/vacancies/region/77?text=%D1%81%D1%82%D0%B0%D0%B6%D0%B5%D1%80&limit=50',
        'https://opendata.trudvsem.ru/api/v1/vacancies?text=%D1%81%D1%82%D0%B0%D0%B6%D0%B8%D1%80%D0%BE%D0%B2%D0%BA%D0%B0&limit=50',
    )

    def fetch(self) -> list[ParsedInternship]:
        items_by_id: dict[str, ParsedInternship] = {}
        for url in self.ENDPOINTS:
            response = self.get(url)
            payload = response.json()
            vacancies = payload.get('results', {}).get('vacancies', [])
            for entry in vacancies:
                raw = entry.get('vacancy') if isinstance(entry, dict) else None
                if not raw:
                    continue
                item = self._parse_item(raw)
                if item and item.external_id not in items_by_id:
                    items_by_id[item.external_id] = item
        return list(items_by_id.values())

    def _parse_item(self, raw: dict) -> ParsedInternship | None:
        vac_id = str(raw.get('id') or '').strip()
        title = clean_text(raw.get('job-name'))
        source_url = (raw.get('vac_url') or '').strip()
        if not vac_id or not title or not source_url:
            return None

        company_name = clean_text((raw.get('company') or {}).get('name')) or 'Работодатель (Работа России)'
        region_name = (raw.get('region') or {}).get('name')
        city = normalize_city(region_name)

        salary_min = raw.get('salary_min')
        salary_max = raw.get('salary_max')
        salary_from = int(salary_min) if isinstance(salary_min, (int, float)) and salary_min > 0 else None
        salary_to = int(salary_max) if isinstance(salary_max, (int, float)) and salary_max > 0 else None
        salary_text = clean_text(raw.get('salary'))
        if salary_from is None and salary_to is None and salary_text:
            salary_from, salary_to, salary_text = parse_salary_text(salary_text)
        elif salary_from or salary_to:
            salary_text = ''
        duty = clean_text(raw.get('duty'))
        req_obj = raw.get('requirement') if isinstance(raw.get('requirement'), dict) else {}
        req_edu = clean_text(req_obj.get('education'))
        raw_reqs = raw.get('requirements')
        req_text = clean_text(raw_reqs.get('name') if isinstance(raw_reqs, dict) else raw_reqs)
        requirements = '\n'.join(part for part in (req_edu, req_text) if part)
        cat_obj = raw.get('category') if isinstance(raw.get('category'), dict) else {}
        category = clean_text(cat_obj.get('specialisation'))

        return ParsedInternship(
            external_id=vac_id,
            source_key=self.source_key,
            source_name=self.source_name,
            source_url=source_url,
            title=title,
            company_name=company_name,
            city=city,
            work_format=normalize_work_format(raw.get('workPlaceType')),
            schedule=(
                normalize_schedule(raw.get('schedule'))
                or normalize_schedule(raw.get('busy_type'))
                or normalize_schedule(duty)
            ),
            salary=salary_from,
            salary_to=salary_to,
            salary_text=salary_text,
            requirements=requirements,
            conditions=duty,
            raw_category=category,
            education=req_edu,
        )
