"""Create the two groups and give them their permissions.

Uploaders can upload files and correct values. Reviewers can do both, and also accept a
problem as it is. The views check these permissions, not only the buttons on the page.
"""

from django.db import migrations

UPLOADERS = ["add_import", "change_loan"]
REVIEWERS = [*UPLOADERS, "accept_issue"]


def create_groups(apps, schema_editor):
    # Django creates permissions after all migrations have run. Create them now, so the
    # groups below can be given them on a brand-new database.
    from django.contrib.auth.management import create_permissions

    for app_config in apps.get_app_configs():
        app_config.models_module = True
        create_permissions(app_config, apps=apps, verbosity=0)
        app_config.models_module = None

    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    for name, codenames in (("Uploaders", UPLOADERS), ("Reviewers", REVIEWERS)):
        group, _ = Group.objects.get_or_create(name=name)
        group.permissions.set(
            Permission.objects.filter(content_type__app_label="loans", codename__in=codenames)
        )


def remove_groups(apps, schema_editor):
    apps.get_model("auth", "Group").objects.filter(name__in=["Uploaders", "Reviewers"]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("loans", "0003_sign_in_and_history"),
    ]

    operations = [migrations.RunPython(create_groups, remove_groups)]
