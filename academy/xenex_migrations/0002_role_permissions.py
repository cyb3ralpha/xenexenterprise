"""Give dashboard roles that already exist their default Academy permissions."""
from django.db import migrations


def grant(apps, schema_editor):
    from control.roles import ACADEMY, grant_to_existing_roles
    grant_to_existing_roles(apps, ACADEMY)


class Migration(migrations.Migration):
    dependencies = [("academy", "0001_initial"), ("auth", "0012_alter_user_first_name_max_length")]
    operations = [migrations.RunPython(grant, migrations.RunPython.noop)]
