"""Парсер стажировок со Стадики (russia.stadika.ru/internships)."""

from __future__ import annotations

from lxml import html as lhtml

from .base import (
    BaseParser,
    ParsedInternship,
    clean_text,
    normalize_city,
    normalize_work_format,
)


class StadikaParser(BaseParser):
    source_key = 'stadika'
    source_name = 'Стадика'
    url = 'https://russia.stadika.ru/internships'

    def fetch(self) -> list[ParsedInternship]:
        response = self.get(self.url)
        doc = lhtml.fromstring(response.text)

        items_by_id: dict[str, ParsedInternship] = {}
        links = doc.xpath('//a[contains(@href, "/internships/")]')
        for link in links:
            href = (link.get('href') or '').strip()
            if not href or href.rstrip('/').endswith('/internships'):
                continue
            slug = href.rstrip('/').split('/')[-1]
            if not slug or slug in items_by_id:
                continue

            card = link.getparent()
            card_text = clean_text(card.text_content()) if card is not None else clean_text(link.text_content())
            if not card_text or 'набор закрыт' in card_text.lower():
                continue

            headings = card.xpath('.//h2 | .//h3 | .//h4 | .//strong') if card is not None else []
            title = clean_text(headings[0].text_content()) if headings else clean_text(link.text_content())
            if not title or title.lower() == 'подробнее':
                title = slug.replace('-', ' ').title()

            company_name = _guess_company(title, card_text)
            city = normalize_city(card_text) if 'москва' in card_text.lower() or 'петербург' in card_text.lower() else ''
            full_url = href if href.startswith('http') else f'https://russia.stadika.ru{href}'

            items_by_id[slug] = ParsedInternship(
                external_id=slug,
                source_key=self.source_key,
                source_name=self.source_name,
                source_url=full_url,
                title=title[:200],
                company_name=company_name,
                city=city,
                work_format=normalize_work_format(card_text),
                conditions=card_text[:500],
                is_internship_source=True,
            )
        return list(items_by_id.values())


def _guess_company(title: str, card_text: str) -> str:
    combined = f'{title} {card_text}'.lower()
    companies = (
        ('сбер', 'Сбер'),
        ('sber', 'Сбер'),
        ('яндекс', 'Яндекс'),
        ('yandex', 'Яндекс'),
        ('т-банк', 'Т-Банк'),
        ('t-bank', 'Т-Банк'),
        ('тинькофф', 'Т-Банк'),
        ('альфа-банк', 'Альфа-Банк'),
        ('alfa-bank', 'Альфа-Банк'),
        ('втб', 'ВТБ'),
        ('vtb', 'ВТБ'),
        ('мтс', 'МТС'),
        ('mts', 'МТС'),
        ('билайн', 'Билайн'),
        ('ozon', 'Ozon'),
        ('озон', 'Ozon'),
        ('авито', 'Авито'),
        ('avito', 'Авито'),
        ('vk', 'VK'),
        ('вк', 'VK'),
        ('уралсиб', 'Уралсиб'),
        ('uralsib', 'Уралсиб'),
        ('газпром', 'Газпром'),
        ('росбанк', 'Росбанк'),
    )
    for token, label in companies:
        if token in combined:
            return label
    return 'Компания на Стадике'
