"""Парсер стажировок с hh.ru по профильным направлениям КМПО РАНХиГС."""

from __future__ import annotations

import html
import json
import re
from urllib.parse import urlencode

from lxml import html as lhtml
import requests

from .base import (
    BaseParser,
    ParsedInternship,
    clean_text,
    normalize_city,
    normalize_schedule,
    normalize_work_format,
    parse_iso_datetime,
    parse_salary_text,
)


class HHParser(BaseParser):
    source_key = 'hh'
    source_name = 'hh.ru'
    timeout = 15

    SEARCH_QUERIES = (
        'стажер AND (программист OR разработчик OR тестировщик OR администратор OR поддержка)',
        'стажер AND (бухгалтер OR экономист OR финансист OR банк OR страхование)',
        'стажер AND (юрист OR логист OR делопроизводитель OR туризм OR кадастр)',
        '(стажер OR практикант) AND (колледж OR СПО OR техникум)',
    )

    def fetch(self) -> list[ParsedInternship]:
        items_by_id: dict[str, ParsedInternship] = {}
        for query in self.SEARCH_QUERIES:
            params = urlencode(
                [
                    ('text', query),
                    ('area', '1'),  # Москва
                    ('items_on_page', '20'),
                    ('search_field', 'name'),
                    ('education', 'not_required_or_not_specified'),
                    ('education', 'special_secondary'),
                    ('experience', 'noExperience'),
                ],
                doseq=True,
            )
            url = f'https://hh.ru/search/vacancy?{params}'
            try:
                response = self.get(url)
            except requests.RequestException:
                continue
            for item in self._extract_from_html(response.text):
                if item.external_id not in items_by_id:
                    items_by_id[item.external_id] = item
        return list(items_by_id.values())

    def _extract_from_html(self, html_text: str) -> list[ParsedInternship]:
        # Пробуем извлечь структурированный JSON из HH-Lux-InitialState
        match = re.search(
            r'<template[^>]*id=["\']HH-Lux-InitialState["\'][^>]*>(.*?)</template>',
            html_text,
            re.DOTALL,
        )
        if match:
            try:
                state = json.loads(html.unescape(match.group(1)))
                vacancies = (
                    state.get('vacancySearchResult', {}).get('vacancies')
                    or state.get('vacancies')
                    or []
                )
                parsed = [self._parse_state_item(v) for v in vacancies]
                valid = [p for p in parsed if p is not None]
                if valid:
                    return valid
            except (ValueError, TypeError):
                pass

        # Fallback: парсинг HTML-карточек через lxml по ссылкам serp-item__title
        doc = lhtml.fromstring(html_text)
        results: list[ParsedInternship] = []
        seen_ids: set[str] = set()
        for link_el in doc.xpath('//a[@data-qa="serp-item__title"]'):
            href = (link_el.get('href') or '').split('?')[0]
            title = clean_text(link_el.text_content())
            id_match = re.search(r'/vacancy/(\d+)', href)
            vac_id = id_match.group(1) if id_match else href
            if not vac_id or not title or vac_id in seen_ids:
                continue
            seen_ids.add(vac_id)
            source_url = href if href.startswith('http') else f'https://hh.ru{href}'

            ancestors = link_el.xpath('./ancestor::*[contains(@data-qa, "vacancy-serp__vacancy")][1]')
            card = ancestors[0] if ancestors else link_el.getparent()
            for _ in range(3):
                if card is None or ancestors:
                    break
                if card.getparent() is not None:
                    card = card.getparent()

            company_els = card.xpath('.//*[@data-qa="vacancy-serp__vacancy-employer"]') if card is not None else []
            company_name = clean_text(company_els[0].text_content()) if company_els else 'Работодатель hh.ru'

            city_els = card.xpath('.//*[@data-qa="vacancy-serp__vacancy-address"]') if card is not None else []
            city = normalize_city(city_els[0].text_content()) if city_els else 'Москва'

            salary_els = card.xpath('.//*[@data-qa="vacancy-serp__vacancy-compensation"]') if card is not None else []
            salary_text = clean_text(salary_els[0].text_content()) if salary_els else ''
            salary_from, salary_to = _parse_salary_range(salary_text)

            req_els = card.xpath('.//*[@data-qa="vacancy-serp__vacancy_snippet_requirement"]') if card is not None else []
            resp_els = card.xpath('.//*[@data-qa="vacancy-serp__vacancy_snippet_responsibility"]') if card is not None else []
            requirements = clean_text(req_els[0].text_content()) if req_els else ''
            conditions = clean_text(resp_els[0].text_content()) if resp_els else ''
            card_text = card.text_content() if card is not None else title

            results.append(
                ParsedInternship(
                    external_id=str(vac_id),
                    source_key=self.source_key,
                    source_name=self.source_name,
                    source_url=source_url,
                    title=title,
                    company_name=company_name,
                    city=city,
                    work_format=normalize_work_format(card_text),
                    schedule=normalize_schedule(card_text),
                    salary=salary_from,
                    salary_to=salary_to,
                    salary_text=salary_text,
                    requirements=requirements,
                    conditions=conditions,
                )
            )
        return results

    def _parse_state_item(self, v: dict) -> ParsedInternship | None:
        vac_id = str(v.get('vacancyId') or v.get('id') or '').strip()
        title = clean_text(v.get('name'))
        if not vac_id or not title:
            return None

        links = v.get('links') or {}
        raw_url = links.get('desktop') or f'https://hh.ru/vacancy/{vac_id}'
        source_url = raw_url.split('?')[0]

        company_obj = v.get('company') or {}
        company_name = clean_text(company_obj.get('visibleName') or company_obj.get('name')) or 'Работодатель hh.ru'
        city = normalize_city((v.get('area') or {}).get('name')) or 'Москва'

        comp = v.get('compensation') or {}
        salary_from = None
        salary_to = None
        salary_text = ''
        if isinstance(comp, dict) and 'noCompensation' not in comp:
            currency = (comp.get('currencyCode') or '').upper()
            mode = (comp.get('mode') or '').upper()
            raw_from = comp.get('from')
            raw_to = comp.get('to')
            if currency in ('', 'RUR', 'RUB') and mode in ('', 'MONTH'):
                salary_from = int(raw_from) if isinstance(raw_from, (int, float)) and raw_from > 0 else None
                salary_to = int(raw_to) if isinstance(raw_to, (int, float)) and raw_to > 0 else None
            elif raw_from or raw_to:
                unit = {'HOUR': ' / час', 'SHIFT': ' / смену', 'FLY_IN_FLY_OUT': ' / вахта'}.get(mode, '')
                cur_sym = '₽' if currency in ('', 'RUR', 'RUB') else currency
                if raw_from and raw_to and raw_to > raw_from:
                    salary_text = f'{int(raw_from):,} – {int(raw_to):,} {cur_sym}{unit}'.replace(',', '\u00a0')
                elif raw_from:
                    salary_text = f'от {int(raw_from):,} {cur_sym}{unit}'.replace(',', '\u00a0')
                elif raw_to:
                    salary_text = f'до {int(raw_to):,} {cur_sym}{unit}'.replace(',', '\u00a0')

        wf_tokens: list[str] = []
        for entry in (v.get('workFormats') or v.get('workFormat') or []):
            if isinstance(entry, dict):
                if isinstance(entry.get('workFormatsElement'), list):
                    wf_tokens.extend(str(x) for x in entry['workFormatsElement'])
                elif entry.get('name'):
                    wf_tokens.append(str(entry['name']))
            else:
                wf_tokens.append(str(entry))
        if v.get('@workSchedule'):
            wf_tokens.append(str(v['@workSchedule']))
        wf_str = ' '.join(wf_tokens).upper()
        if 'HYBRID' in wf_str or 'ГИБРИД' in wf_str:
            work_format = 'hybrid'
        elif 'REMOTE' in wf_str or 'УДАЛ' in wf_str:
            work_format = 'remote'
        elif 'ON_SITE' in wf_str or 'FIELD_WORK' in wf_str or 'ОФИС' in wf_str:
            work_format = 'office'
        else:
            work_format = ''

        sched_tokens: list[str] = []
        for entry in (v.get('workScheduleByDays') or []):
            if isinstance(entry, dict):
                if isinstance(entry.get('workScheduleByDaysElement'), list):
                    sched_tokens.extend(str(x) for x in entry['workScheduleByDaysElement'])
                elif entry.get('name'):
                    sched_tokens.append(str(entry['name']))
            else:
                sched_tokens.append(str(entry))
        if v.get('@workSchedule'):
            sched_tokens.append(str(v['@workSchedule']))
        if v.get('employmentForm'):
            sched_tokens.append(str(v['employmentForm']))
        emp = v.get('employment')
        if isinstance(emp, dict) and emp.get('@type'):
            sched_tokens.append(str(emp['@type']))
        sched_str = ' '.join(sched_tokens).upper()
        if 'FLEXIBLE' in sched_str or 'ГИБК' in sched_str:
            schedule = 'flexible'
        elif 'PART' in sched_str or 'НЕПОЛН' in sched_str:
            schedule = 'part_time'
        elif 'FIVE_ON_TWO_OFF' in sched_str or 'FULL' in sched_str or 'FULLDAY' in sched_str:
            schedule = 'full_time'
        else:
            schedule = ''

        snippet = v.get('snippet') or {}
        requirements = clean_text(snippet.get('requirement'))
        conditions = clean_text(snippet.get('responsibility'))
        edu_obj = v.get('educationLevel')
        education = clean_text(edu_obj.get('name') if isinstance(edu_obj, dict) else edu_obj)
        pub_raw = v.get('publicationTime')
        pub_str = pub_raw.get('$') if isinstance(pub_raw, dict) else pub_raw
        published_at = parse_iso_datetime(pub_str)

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
            salary=salary_from,
            salary_to=salary_to,
            salary_text=salary_text,
            requirements=requirements,
            conditions=conditions,
            education=education,
            published_at=published_at,
        )


def _parse_salary_range(text: str) -> tuple[int | None, int | None]:
    salary_from, salary_to, _ = parse_salary_text(text)
    return salary_from, salary_to
