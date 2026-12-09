"""Парсер стажировок с Changellenge (changellenge.com/vacancy/)."""

from __future__ import annotations

import re

from lxml import html as lhtml

from .base import (
    BaseParser,
    ParsedInternship,
    clean_text,
    normalize_city,
    normalize_schedule,
    normalize_work_format,
)


class ChangellengeParser(BaseParser):
    source_key = 'changellenge'
    source_name = 'Changellenge'
    url = 'https://changellenge.com/vacancy/'

    def fetch(self) -> list[ParsedInternship]:
        response = self.get(self.url)
        doc = lhtml.fromstring(response.text)

        items_by_id: dict[str, ParsedInternship] = {}
        links = doc.xpath('//a[starts-with(@href, "/vacancy/") and not(contains(@href, "/filter/"))]')
        for link in links:
            href = (link.get('href') or '').strip()
            if not href or href == '/vacancy/':
                continue
            slug = href.strip('/').split('/')[-1]
            if not slug or slug in items_by_id:
                continue

            # Ищем родительскую карточку вакансии
            card = link
            for _ in range(4):
                parent = card.getparent()
                if parent is None:
                    break
                card = parent
                if len(card.xpath('.//a[contains(@href, "/filter/")]')) >= 1:
                    break

            card_text = clean_text(card.text_content())
            if not card_text:
                continue

            title = clean_text(link.text_content())
            if not title or title.lower() in ('просмотрено', 'все вакансии', 'подробнее'):
                continue

            city = ''
            for city_link in card.xpath('.//a[contains(@href, "city-is-")]'):
                city = normalize_city(city_link.text_content())
                if city:
                    break

            company_name = _extract_company_from_slug(slug) or 'Партнёр Changellenge'
            is_intern = 'стажировк' in card_text.lower() or 'стажер' in title.lower() or 'intern' in title.lower() or 'нет опыта' in card_text.lower()

            items_by_id[slug] = ParsedInternship(
                external_id=slug,
                source_key=self.source_key,
                source_name=self.source_name,
                source_url=f'https://changellenge.com{href}',
                title=title,
                company_name=company_name,
                city=city,
                work_format=normalize_work_format(card_text),
                schedule=normalize_schedule(card_text),
                conditions=card_text[:500],
                is_internship_source=is_intern,
            )
        return list(items_by_id.values())


def _extract_company_from_slug(slug: str) -> str:
    known = {
        'sber': 'Сбер',
        'yandex': 'Яндекс',
        'tbank': 'Т-Банк',
        't-bank': 'Т-Банк',
        'alfa': 'Альфа-Банк',
        'vtb': 'ВТБ',
        'ozon': 'Ozon',
        'mts': 'МТС',
        'beeline': 'Билайн',
        'ingosstrakh': 'Ингосстрах',
        'gazprombank': 'Газпромбанк',
        'drt': 'ДРТ',
        'b1': 'Б1',
        'kept': 'Кэпт',
        'x5': 'X5 Group',
    }
    parts = re.split(r'[-_]+', slug.lower())
    for part in parts:
        if part in known:
            return known[part]
    return ''
