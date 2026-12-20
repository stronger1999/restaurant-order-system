from django.contrib import admin

from .models import MenuCategory, MenuItem, RestaurantTable

admin.site.register(RestaurantTable)
admin.site.register(MenuCategory)
admin.site.register(MenuItem)
