# Generated manually for adding legal page slugs to FoyertechPage.slug choices

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("foyertech_cms", "0002_foyertechemailsettings"),
    ]

    operations = [
        migrations.AlterField(
            model_name="foyertechpage",
            name="slug",
            field=models.CharField(
                choices=[
                    ("home-page", "Home Page"),
                    ("about-page", "About Us"),
                    ("careers-page", "Careers"),
                    ("services-page", "Services Page"),
                    ("industries-page", "Industries Page"),
                    ("pegatto-page", "Pegatto"),
                    ("qintra-page", "Qintra"),
                    ("contact-page", "Contact Us"),
                    ("privacy-policy-page", "Privacy Policy"),
                    ("terms-of-service-page", "Terms of Service"),
                    ("site-settings", "Site Settings"),
                ],
                max_length=64,
                unique=True,
            ),
        ),
    ]
