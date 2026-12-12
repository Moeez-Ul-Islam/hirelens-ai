from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]
    operations = [
        migrations.AddField(model_name="evaluation", name="cache_key",
                            field=models.CharField(blank=True, db_index=True, max_length=64)),
        migrations.AddField(model_name="evaluation", name="prompt_version",
                            field=models.CharField(blank=True, max_length=100)),
        migrations.AddField(model_name="evaluation", name="usage",
                            field=models.JSONField(default=dict)),
        migrations.AddField(model_name="evaluation", name="estimated_cost_usd",
                            field=models.FloatField(default=0)),
        migrations.AddField(model_name="evaluation", name="evidence_verification",
                            field=models.JSONField(default=dict)),
    ]
