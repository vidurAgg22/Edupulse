"""
Management command: python manage.py reset_db
Drops and recreates the SQLite database, then re-seeds demo data.
Use for a completely fresh start.
"""
import os
from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = 'Resets the database and re-seeds demo data'

    def add_arguments(self, parser):
        parser.add_argument('--yes', action='store_true',
                            help='Skip confirmation prompt')

    def handle(self, *args, **options):
        if not options['yes']:
            confirm = input("This will DELETE all data and reset the database. Type 'yes' to confirm: ")
            if confirm.lower() != 'yes':
                self.stdout.write(self.style.WARNING('Aborted.'))
                return

        db_path = settings.DATABASES['default']['NAME']
        if os.path.exists(db_path):
            os.remove(db_path)
            self.stdout.write(self.style.SUCCESS(f'Deleted {db_path}'))

        # Run migrations
        from django.core.management import call_command
        self.stdout.write('Running migrations...')
        call_command('migrate', verbosity=0)
        self.stdout.write(self.style.SUCCESS('Migrations applied.'))

        # Seed demo data
        self.stdout.write('Seeding demo data...')
        call_command('seed_demo')
        self.stdout.write(self.style.SUCCESS('\nDatabase reset complete!'))
