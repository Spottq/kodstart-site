"""Оркестратор запуска парсеров, фильтрации по специальностям КМПО и сохранения в БД."""

from __future__ import annotations

import re

from django.db import transaction
from django.utils import timezone

from internships.models import Internship, ParseRun
from internships.specialties import classify_internship
from users.models import sync_skills

from .base import BaseParser, ParsedInternship, clean_text, sanitize_title_and_salary
from .changellenge import ChangellengeParser
from .extra_sources import KNOWN_SOURCES
from .fut import FutureTodayParser
from .habr import HabrCareerParser
from .hh import HHParser
from .stadika import StadikaParser
from .superjob import SuperJobParser
from .talent_mos import TalentMosParser
from .trudvsem import TrudvsemParser

PARSER_CLASSES: tuple[type[BaseParser], ...] = (
    HabrCareerParser,
    HHParser,
    TrudvsemParser,
    FutureTodayParser,
    ChangellengeParser,
    StadikaParser,
    TalentMosParser,
    SuperJobParser,
)

SOURCE_NAMES = {src['key']: src['name'] for src in KNOWN_SOURCES}
SOURCE_NAMES['college'] = 'Колледж'


def get_active_parsers(source_keys: list[str] | tuple[str, ...] | None = None) -> list[BaseParser]:
    if not source_keys:
        return [cls() for cls in PARSER_CLASSES]
    allowed = {key.strip().lower() for key in source_keys if key.strip()}
    return [cls() for cls in PARSER_CLASSES if cls.source_key in allowed]


def purge_non_matching_parsed() -> int:
    """Удаляет ранее спарсенные стажировки, не проходящие актуальный фильтр СПО/КМПО."""
    removed = 0
    for item in Internship.objects.filter(origin='parsed').prefetch_related('skills'):
        is_intern_source = item.source_key in ('fut', 'stadika', 'talent_mos')
        classified = classify_internship(
            title=item.title,
            description=f'{item.requirements}\n{item.conditions}',
            skills=item.skills_list(),
            is_internship_source=is_intern_source,
        )
        if classified is None:
            item.delete()
            removed += 1
    return removed


def run_parsers(
    source_keys: list[str] | tuple[str, ...] | None = None,
    dry_run: bool = False,
) -> list[ParseRun]:
    """Запускает выбранные парсеры, отсеивает лишние специальности и сохраняет результаты."""
    parsers = get_active_parsers(source_keys)
    runs: list[ParseRun] = []

    for parser in parsers:
        run = ParseRun(
            source_key=parser.source_key,
            source_name=parser.source_name,
            status='ok',
        )
        if not dry_run:
            run.save()

        try:
            raw_items = parser.fetch()
            run.fetched_count = len(raw_items)

            for item in raw_items:
                item.title, item.salary, item.salary_to, item.salary_text = sanitize_title_and_salary(
                    item.title, item.salary, item.salary_to, item.salary_text
                )
                item.company_name = re.sub(r'\s+', ' ', clean_text(item.company_name)).strip()
                classified = classify_internship(
                    title=item.title,
                    description=f'{item.requirements}\n{item.conditions}',
                    skills=item.skills,
                    category=item.raw_category,
                    education=item.education,
                    is_internship_source=item.is_internship_source,
                )
                if classified is None:
                    run.filtered_out_count += 1
                    continue

                specialty_code, department_code = classified
                if dry_run:
                    run.saved_count += 1
                    continue

                outcome = _upsert_parsed_internship(item, specialty_code, department_code)
                if outcome == 'created':
                    run.saved_count += 1
                elif outcome == 'updated':
                    run.updated_count += 1

        except Exception as exc:
            run.status = 'error'
            run.error_message = f'{type(exc).__name__}: {exc}'[:1000]

        run.finished_at = timezone.now()
        if not dry_run:
            run.save()
        runs.append(run)

    return runs


@transaction.atomic
def _upsert_parsed_internship(
    item: ParsedInternship,
    specialty_code: str,
    department_code: str,
) -> str:
    existing = None
    if item.external_id:
        existing = Internship.objects.filter(
            source_key=item.source_key,
            external_id=item.external_id,
        ).first()
    if existing is None and item.source_url:
        existing = Internship.objects.filter(source_url=item.source_url).first()

    # Не перезаписываем ручные объявления колледжа
    if existing is not None and existing.origin == 'college':
        return 'skipped'

    defaults = {
        'company_name': item.company_name[:200],
        'title': item.title[:200],
        'specialty': specialty_code,
        'department': department_code,
        'origin': 'parsed',
        'source_key': item.source_key,
        'source_name': item.source_name[:100],
        'source_url': item.source_url[:1000],
        'external_id': item.external_id[:200],
        'city': item.city[:100],
        'work_format': item.work_format,
        'schedule': item.schedule,
        'duration': item.duration,
        'salary': item.salary,
        'salary_to': item.salary_to,
        'salary_text': item.salary_text[:120],
        'requirements': item.requirements,
        'conditions': item.conditions,
        'published_at': item.published_at,
    }

    if existing is None:
        obj = Internship.objects.create(**defaults, is_published=True)
        if item.skills:
            sync_skills(obj.skills, ', '.join(item.skills[:10]))
        return 'created'

    # Обновляем поля спарсенной вакансии, сохраняя ручное решение колледжа по публикации
    for field, value in defaults.items():
        setattr(existing, field, value)
    existing.save()
    if item.skills:
        sync_skills(existing.skills, ', '.join(item.skills[:10]))
    return 'updated'
