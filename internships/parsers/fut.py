"""Парсер стажировок с FutureToday (fut.ru)."""

from __future__ import annotations

import json
import re

from .base import (
    BaseParser,
    ParsedInternship,
    clean_text,
    normalize_city,
    normalize_schedule,
    normalize_work_format,
)


class FutureTodayParser(BaseParser):
    source_key = 'fut'
    source_name = 'FutureToday'
    url = 'https://fut.ru/internship'

    def fetch(self) -> list[ParsedInternship]:
        response = self.get(self.url)
        match = re.search(
            r'<script[^>]*id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',
            response.text,
            re.DOTALL,
        )
        if not match:
            return []

        payload = json.loads(match.group(1))
        publications = (
            payload.get('props', {})
            .get('pageProps', {})
            .get('data', {})
            .get('publications', [])
        )

        items_by_id: dict[str, ParsedInternship] = {}
        for group in publications:
            records = group if isinstance(group, list) else [group]
            for raw in records:
                if not isinstance(raw, dict):
                    continue
                item = self._parse_item(raw)
                if item and item.external_id not in items_by_id:
                    items_by_id[item.external_id] = item
        return list(items_by_id.values())

    def _parse_item(self, raw: dict) -> ParsedInternship | None:
        uuid = str(raw.get('uuid') or raw.get('id') or '').strip()
        alias = str(raw.get('alias') or '').strip()
        title = clean_text(raw.get('title'))
        if not uuid or not title:
            return None

        company_obj = raw.get('company') if isinstance(raw.get('company'), dict) else {}
        company_name = (
            clean_text(company_obj.get('caption') or company_obj.get('name') or company_obj.get('title'))
            or 'Компания на FutureToday'
        )
        company_alias = str(company_obj.get('alias') or '').strip()

        raw_link = str(raw.get('generatedLink') or raw.get('link') or '').strip()
        if raw_link.startswith('http://') or raw_link.startswith('https://'):
            source_url = raw_link
        elif raw_link.startswith('/'):
            source_url = f"https://fut.ru{raw_link.split('?')[0]}"
        elif company_alias and alias:
            source_url = f'https://fut.ru/internship/{company_alias}/{alias}'
        else:
            source_url = 'https://fut.ru/internship'

        description = clean_text(raw.get('description'))

        tags = [clean_text(t.get('caption')) for t in (raw.get('tags') or []) if isinstance(t, dict) and t.get('caption')]
        tags_text = ' '.join(tags)
        city = ''
        for tag in tags:
            normalized = normalize_city(tag)
            if normalized in ('Москва', 'Санкт-Петербург', 'Казань', 'Екатеринбург', 'Новосибирск'):
                city = normalized
                break

        return ParsedInternship(
            external_id=uuid,
            source_key=self.source_key,
            source_name=self.source_name,
            source_url=source_url,
            title=title,
            company_name=company_name,
            city=city,
            work_format=normalize_work_format(tags_text),
            schedule=normalize_schedule(tags_text),
            conditions=description,
            skills=tags[:6],
            raw_category=tags_text,
            is_internship_source=True,
        )
