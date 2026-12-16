from django.db import migrations


def remove_archived_tasks(apps, schema_editor):
    TaskEntity = apps.get_model("tasks", "TaskEntity")
    TaskEntity.objects.filter(is_archived=True).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("tasks", "0002_recoveryattempt_taskentity_archived_at_and_more"),
    ]

    operations = [
        migrations.RunPython(remove_archived_tasks, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name="taskentity",
            name="archived_at",
        ),
        migrations.RemoveField(
            model_name="taskentity",
            name="is_archived",
        ),
    ]
