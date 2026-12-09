from __future__ import annotations

import html
import json
import re
import time
from urllib.parse import urlencode

from lxml import html as lhtml
import requests

from .base import (
    BaseParser,
    ParsedInternship,
    clean_text,
    html_to_text,
    normalize_city,
    normalize_schedule,
    normalize_work_format,
    parse_iso_datetime,
    parse_salary_text,
    split_requirements_and_conditions,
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
                    ('area', '1'),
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
        items = list(items_by_id.values())
        for idx, item in enumerate(items):
            if idx:
                time.sleep(0.1)
            self._enrich_item(item)
        return items

    def _enrich_item(self, item: ParsedInternship) -> None:
        if not item.source_url or '/vacancy/' not in item.source_url:
            return
        try:
            response = self.get(item.source_url, timeout=10)
        except requests.RequestException:
            return
        self._apply_detail_html(item, response.text)

    def _apply_detail_html(self, item: ParsedInternship, html_text: str) -> None:
        match = re.search(
            r'<template[^>]*id=["\']HH-Lux-InitialState["\'][^>]*>(.*?)</template>',
            html_text,
            re.DOTALL,
        )
        if not match:
            return
        try:
            state = json.loads(html.unescape(match.group(1)))
        except (ValueError, TypeError):
            return

        v = ((state.get('vacancyView') or {}).get('vacancyFull') or {}).get('vacancy') or {}
        if not isinstance(v, dict) or not v:
            return

        raw_skills = [
            clean_text(s.get('name') if isinstance(s, dict) else s)
            for s in (v.get('keySkills') or [])
        ]
        skills = [s for s in raw_skills if s]
        if skills:
            item.skills = skills[:10]

        desc_text = html_to_text(v.get('description'))
        if desc_text:
            req_text, cond_text = split_requirements_and_conditions(desc_text)
            if req_text:
                item.requirements = req_text
            if cond_text:
                item.conditions = cond_text

        wf = _parse_hh_work_format(v.get('workFormats') or v.get('workFormat'), v.get('@workSchedule'))
        if wf:
            item.work_format = wf

        sched_code, human_label = _parse_hh_schedule(
            v.get('workScheduleByDays'),
            v.get('workingHours'),
            v.get('@workSchedule'),
            v.get('employmentForm'),
            v.get('employment'),
            fallback_text=desc_text,
        )
        if sched_code:
            item.schedule = sched_code
        if human_label and human_label.lower() not in item.conditions.lower():
            prefix = f'График работы: {human_label}'
            item.conditions = f'{prefix}\n\n{item.conditions}'.strip() if item.conditions else prefix

        edu_obj = v.get('educationLevel')
        edu_text = clean_text(edu_obj.get('name') if isinstance(edu_obj, dict) else edu_obj)
        if edu_text and not item.education:
            item.education = edu_text

    def _extract_from_html(self, html_text: str) -> list[ParsedInternship]:

        match = re.search(
            r'<template[^>]*id=["\']HH-Lux-InitialState["\'][^>]*>(.*?)</template>',
            html_text,
            re.DOTALL,
        )
        if match:
            try:
                # HH-Lux-InitialState хранит HTML-экранированный JSON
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

        work_format = _parse_hh_work_format(
            v.get('workFormats') or v.get('workFormat'),
            v.get('@workSchedule'),
        )
        schedule, _ = _parse_hh_schedule(
            v.get('workScheduleByDays'),
            v.get('workingHours'),
            v.get('@workSchedule'),
            v.get('employmentForm'),
            v.get('employment'),
        )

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


def _flatten_hh_tokens(entries, elem_key: str) -> list[str]:
    tokens: list[str] = []
    for entry in (entries or []):
        if isinstance(entry, dict):
            if isinstance(entry.get(elem_key), list):
                tokens.extend(str(x) for x in entry[elem_key])
            elif entry.get('id'):
                tokens.append(str(entry['id']))
            elif entry.get('name'):
                tokens.append(str(entry['name']))
        else:
            tokens.append(str(entry))
    return tokens


def _parse_hh_work_format(work_formats, work_schedule_attr=None) -> str:
    tokens = _flatten_hh_tokens(work_formats, 'workFormatsElement')
    if work_schedule_attr:
        tokens.append(str(work_schedule_attr))
    wf_str = ' '.join(tokens).upper()
    if 'HYBRID' in wf_str or 'ГИБРИД' in wf_str:
        return 'hybrid'
    if 'REMOTE' in wf_str or 'УДАЛ' in wf_str:
        return 'remote'
    if 'ON_SITE' in wf_str or 'FIELD_WORK' in wf_str or 'ОФИС' in wf_str:
        return 'office'
    return ''


_HH_SCHEDULE_MAP = {
    'FOUR_ON_TWO_OFF': ('shift', '4/2'),
    'TWO_ON_TWO_OFF': ('shift', '2/2'),
    'THREE_ON_THREE_OFF': ('shift', '3/3'),
    'FOUR_ON_THREE_OFF': ('shift', '4/3'),
    'THREE_ON_TWO_OFF': ('shift', '3/2'),
    'SIX_ON_ONE_OFF': ('shift', '6/1'),
    'FIVE_ON_TWO_OFF': ('full_time', '5/2'),
    'FLEXIBLE': ('flexible', 'Гибкий график'),
    'WEEKEND': ('part_time', 'По выходным'),
    'SHIFT': ('shift', 'Сменный график'),
}

_HH_HOURS_MAP = {
    'HOURS_4': '4 ч/день',
    'HOURS_6': '6 ч/день',
    'HOURS_8': '8 ч/день',
    'HOURS_10': '10 ч/день',
    'HOURS_12': '12 ч/день',
    'FLEXIBLE': 'гибкие часы',
}


def _parse_hh_schedule(
    work_schedule_by_days,
    working_hours=None,
    work_schedule_attr=None,
    employment_form=None,
    employment_obj=None,
    fallback_text: str = '',
) -> tuple[str, str]:
    day_tokens = [t.upper() for t in _flatten_hh_tokens(work_schedule_by_days, 'workScheduleByDaysElement')]
    hour_tokens = [t.upper() for t in _flatten_hh_tokens(working_hours, 'workingHoursElement')]

    schedule_code = ''
    day_labels: list[str] = []
    for tok in day_tokens:
        mapped = _HH_SCHEDULE_MAP.get(tok)
        if mapped:
            if not schedule_code:
                schedule_code = mapped[0]
            if mapped[1] not in day_labels:
                day_labels.append(mapped[1])

    hour_labels: list[str] = []
    for tok in hour_tokens:
        lbl = _HH_HOURS_MAP.get(tok)
        if lbl and lbl not in hour_labels:
            hour_labels.append(lbl)

    if any(t in ('HOURS_4', 'HOURS_6') for t in hour_tokens) and schedule_code in ('', 'full_time') and 'FIVE_ON_TWO_OFF' not in day_tokens:
        schedule_code = 'part_time'

    if not schedule_code:
        extra_tokens: list[str] = []
        if work_schedule_attr:
            extra_tokens.append(str(work_schedule_attr))
        if employment_form:
            extra_tokens.append(str(employment_form))
        if isinstance(employment_obj, dict) and employment_obj.get('@type'):
            extra_tokens.append(str(employment_obj['@type']))
        extra_str = ' '.join(extra_tokens).upper()
        if 'FLEXIBLE' in extra_str:
            schedule_code = 'flexible'
        elif 'PART' in extra_str:
            schedule_code = 'part_time'
        elif 'FULL' in extra_str or 'FULLDAY' in extra_str:
            schedule_code = 'full_time'

    if not schedule_code and fallback_text:
        schedule_code = normalize_schedule(fallback_text)

    parts = day_labels + hour_labels
    human_label = ' · '.join(parts)
    return schedule_code, human_label


def _parse_salary_range(text: str) -> tuple[int | None, int | None]:
    salary_from, salary_to, _ = parse_salary_text(text)
    return salary_from, salary_to
