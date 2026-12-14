from django.core.management import call_command
from django.core.management.base import BaseCommand

class Command(BaseCommand):
    help = "Run migrations (name kept for entrypoint compatibility)."
    def handle(self, *args, **options):
        # Neon pooled connections are transaction-pooled, so session-level
        # advisory locks are unsafe there. Django migrations are idempotent
        # and this pilot runs a single backend service instance.
        call_command("migrate", interactive=False, verbosity=1)
