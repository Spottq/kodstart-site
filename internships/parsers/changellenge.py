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
    parse_salary_text,
    sanitize_title_and_salary,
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

            title_els = link.xpath('.//*[contains(@class, "title")] | .//h4 | .//h3')
            raw_title = clean_text(title_els[0].text_content()) if title_els else clean_text(link.text_content())
            salary_els = card.xpath('.//*[contains(@class, "salary")]')
            salary_raw = clean_text(salary_els[0].text_content()) if salary_els else ''
            salary_from, salary_to, salary_text = parse_salary_text(salary_raw)
            title, salary_from, salary_to, salary_text = sanitize_title_and_salary(
                raw_title, salary_from, salary_to, salary_text
            )
            if not title or title.lower() in ('просмотрено', 'все вакансии', 'подробнее'):
                continue

            city = ''
            for city_link in card.xpath('.//a[contains(@href, "city-is-")]'):
                city = normalize_city(city_link.text_content())
                if city:
                    break

            meta_tags: list[str] = []
            seen_tags: set[str] = set()
            for tag_el in card.xpath('.//a[contains(@href, "/filter/")]'):
                tag_text = re.sub(r'\s+', ' ', clean_text(tag_el.text_content())).strip()
                tag_low = tag_text.lower()
                if not tag_text or tag_low in ('просмотрено', 'вакансия') or tag_low in seen_tags:
                    continue
                seen_tags.add(tag_low)
                meta_tags.append(tag_text)

            conditions = ' · '.join(meta_tags) if meta_tags else ''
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
                salary=salary_from,
                salary_to=salary_to,
                salary_text=salary_text,
                conditions=conditions[:500],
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
        'avito': 'Авито',
        'vk': 'VK',
        'sibur': 'СИБУР',
        'kaspersky': 'Лаборатория Касперского',
        'rostelecom': 'Ростелеком',
        'megafon': 'МегаФон',
        'domrf': 'ДОМ.РФ',
        'tinkoff': 'Т-Банк',
        'rshb': 'Россельхозбанк',
        'severstal': 'Северсталь',
        'rosatom': 'Росатом',
    }
    parts = re.split(r'[-_]+', slug.lower())
    for part in parts:
        if part in known:
            return known[part]
    return ''
