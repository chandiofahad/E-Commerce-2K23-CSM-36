from django.contrib import admin

from .models import SKU, Asset, Category, Product, Variant


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


class SKUInline(admin.TabularInline):
    model = SKU
    extra = 0
    fields = ("code", "variant", "price", "stock_quantity", "is_active")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "category", "status")
    list_filter = ("status", "category")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [SKUInline]


@admin.register(Variant)
class VariantAdmin(admin.ModelAdmin):
    list_display = ("product", "option_values")
    search_fields = ("product__name",)


@admin.register(SKU)
class SKUAdmin(admin.ModelAdmin):
    list_display = ("code", "product", "price", "stock_quantity", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "product__name")


admin.site.register(Asset)
