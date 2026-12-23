from django.contrib import admin

from .models import Medicine


@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    list_display = ("generic_name", "short_purpose")
    search_fields = ("generic_name", "purpose", "do_not_use")
    ordering = ("generic_name",)

    @admin.display(description="Purpose")
    def short_purpose(self, obj):
        text = obj.purpose or ""
        return text if len(text) <= 90 else text[:87] + "..."
