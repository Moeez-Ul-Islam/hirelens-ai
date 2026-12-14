from django.core.management.base import BaseCommand
from django.utils import timezone
from core.models import DirectUploadIntent
from core.services.storage import delete_object

class Command(BaseCommand):
    help = "Expire pending direct uploads and delete orphan objects."
    def handle(self, *args, **options):
        stale = DirectUploadIntent.objects.filter(status=DirectUploadIntent.Status.PENDING, expires_at__lt=timezone.now())
        count = 0
        for intent in stale.iterator():
            delete_object(intent.object_key)
            intent.status = DirectUploadIntent.Status.EXPIRED
            intent.save(update_fields=["status", "updated_at"])
            count += 1
        self.stdout.write(self.style.SUCCESS(f"Expired {count} direct upload(s)."))
