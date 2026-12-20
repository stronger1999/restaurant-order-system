from django.core.management.base import BaseCommand
from django.db import transaction
from restaurant.models import RestaurantTable, MenuCategory, MenuItem
from restaurant.catalog import DISHES


class Command(BaseCommand):
    help = (
        "Add missing demo dishes and tables without creating users or replacing edits."
    )

    @transaction.atomic
    def handle(self, *args, **kwargs):
        for number in range(1, 9):
            RestaurantTable.objects.get_or_create(number=number, defaults={"seats": 4})
        added = 0
        for group, name, price, description in DISHES:
            if MenuItem.objects.filter(name=name).exists():
                continue
            category, _ = MenuCategory.objects.get_or_create(name=group)
            MenuItem.objects.create(
                category=category, name=name, price=price, description=description
            )
            added += 1
        self.stdout.write(self.style.SUCCESS(f"Added {added} dishes."))
