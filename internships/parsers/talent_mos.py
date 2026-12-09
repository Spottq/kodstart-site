"""Парсер стажировок Правительства Москвы (talent.mos.ru/internships/)."""

from __future__ import annotations

import re

from lxml import html as lhtml

from .base import BaseParser, ParsedInternship, clean_text


class TalentMosParser(BaseParser):
    source_key = 'talent_mos'
    source_name = 'Правительство Москвы'
    url = 'https://talent.mos.ru/internships/'

    def fetch(self) -> list[ParsedInternship]:
        response = self.get(self.url)
        doc = lhtml.fromstring(response.text)

        items_by_id: dict[str, ParsedInternship] = {}
        for link in doc.xpath('//a[contains(@href, "/internships/")]'):
            href = (link.get('href') or '').strip()
            if not href or href.rstrip('/') == 'https://talent.mos.ru/internships' or href == '/internships/':
                continue
            full_url = href if href.startswith('http') else f'https://talent.mos.ru{href}'
            slug = re.sub(r'[^a-zA-Z0-9_-]+', '-', full_url.rstrip('/').split('/')[-1]).strip('-')
            if not slug or slug in items_by_id:
                continue

            card = link.getparent()
            raw_text = clean_text(card.text_content()) if card is not None else clean_text(link.text_content())
            title = clean_text(link.text_content())
            if not title or len(title) < 6 or 'напомнить' in title.lower():
                continue

            items_by_id[slug] = ParsedInternship(
                external_id=slug,
                source_key=self.source_key,
                source_name=self.source_name,
                source_url=full_url,
                title=title[:200],
                company_name='Правительство Москвы',
                city='Москва',
                work_format='office',
                schedule='part_time',
                conditions=raw_text[:500],
                is_internship_source=True,
            )
        return list(items_by_id.values())
