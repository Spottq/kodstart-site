from django.core.management.base import BaseCommand

from internships.parsers import KNOWN_SOURCES, run_parsers
from internships.parsers.runner import purge_non_matching_parsed


class Command(BaseCommand):
    help = 'Собирает стажировки с внешних сайтов и отсеивает лишние специальности (только КМПО РАНХиГС).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--source',
            nargs='+',
            help='Коды источников для парсинга (например: hh habr trudvsem fut changellenge stadika talent_mos).',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Проверить парсинг и фильтрацию без записи в базу данных.',
        )
        parser.add_argument(
            '--list-sources',
            action='store_true',
            help='Показать список всех настроенных источников.',
        )
        parser.add_argument(
            '--revalidate',
            action='store_true',
            help='Удалить из базы ранее спарсенные записи, не проходящие актуальный фильтр СПО/КМПО.',
        )

    def handle(self, *args, **options):
        if options['list_sources']:
            for src in KNOWN_SOURCES:
                state = 'активен' if src['enabled'] else 'отключён'
                self.stdout.write(f"- {src['key']:14} | {src['name']:30} | {state:9} | {src['note']}")
            return

        if options.get('revalidate') and not options.get('dry_run'):
            purged = purge_non_matching_parsed()
            self.stdout.write(self.style.WARNING(f'Очищено устаревших/неподходящих записей: {purged}'))

        runs = run_parsers(
            source_keys=options.get('source'),
            dry_run=bool(options.get('dry_run')),
        )
        total_saved = 0
        total_filtered = 0
        for run in runs:
            total_saved += run.saved_count
            total_filtered += run.filtered_out_count
            if run.status == 'ok':
                self.stdout.write(
                    self.style.SUCCESS(
                        f"[{run.source_key}] найдено={run.fetched_count}, "
                        f"новых={run.saved_count}, обновлено={run.updated_count}, "
                        f"отсеяно={run.filtered_out_count}"
                    )
                )
            else:
                self.stdout.write(
                    self.style.ERROR(f"[{run.source_key}] ошибка: {run.error_message}")
                )

        self.stdout.write(
            self.style.SUCCESS(
                f'Готово: добавлено новых {total_saved}, отсеяно по лишним специальностям {total_filtered}.'
            )
        )
