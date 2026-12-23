from django.db import migrations
from django.utils.text import slugify


def backfill(apps, schema_editor):
    projects = apps.get_model("core", "Project").objects.using(schema_editor.connection.alias)
    used = set(projects.exclude(slug__isnull=True).values_list("slug", flat=True))
    for project in projects.filter(slug__isnull=True).order_by("pk"):
        base = slugify(project.title) or "project"
        slug = base
        suffix = 2
        while slug in used:
            slug = f"{base}-{suffix}"
            suffix += 1
        projects.filter(pk=project.pk).update(slug=slug)
        used.add(slug)


class Migration(migrations.Migration):
    dependencies = [("core", "0005_project_case_studies")]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
