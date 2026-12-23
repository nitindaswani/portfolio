from django.core.management import BaseCommand, call_command
from django.db import connection, transaction

from core.models import Achievement, Education, Experience, Project, Skill, TimelineEvent


class Command(BaseCommand):
    help = "Load the public seed fixture once, when the portfolio database is empty."

    @transaction.atomic
    def handle(self, *args, **options):
        if connection.vendor == "postgresql":
            # Serialize first-time seeding across application instances.
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(%s)", [71293420])
        models = (Project, Skill, Experience, Education, Achievement, TimelineEvent)
        if any(model.objects.exists() for model in models):
            self.stdout.write("Portfolio records already exist. Seed skipped.")
            return
        call_command("loaddata", "portfolio", verbosity=options["verbosity"])
