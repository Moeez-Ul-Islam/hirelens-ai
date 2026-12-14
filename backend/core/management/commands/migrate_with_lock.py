from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection

class Command(BaseCommand):
    help = "Run migrations under a PostgreSQL advisory lock when available."
    def handle(self, *args, **options):
        if connection.vendor == "postgresql":
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_lock(%s)", [918273645])
                try:
                    call_command("migrate", interactive=False, verbosity=1)
                finally:
                    cursor.execute("SELECT pg_advisory_unlock(%s)", [918273645])
        else:
            call_command("migrate", interactive=False, verbosity=1)
