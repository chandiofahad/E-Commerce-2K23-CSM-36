"""
Catalog data foundation for StreetKart (Sprint 2).

Money is stored as DecimalField (never float) and every rule that matters
(unique slug, unique SKU code, price > 0, stock >= 0, no self-parent) is
also enforced by a database constraint, not only in Python.
"""
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from .validators import (
    validate_lowercase_slug,
    validate_sku_code,
    validate_specifications,
)


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Category(TimeStampedModel):
    # PROTECT: a category that still has children cannot be deleted by accident.
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="children"
    )
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, unique=True, validators=[validate_lowercase_slug])
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"
        constraints = [
            models.CheckConstraint(
                condition=~Q(parent=F("id")), name="category_not_its_own_parent"
            ),
        ]

    def __str__(self):
        return self.name

    # ---- hierarchy rules -------------------------------------------------
    def would_create_cycle(self, new_parent):
        """True if making `new_parent` the parent would make this category its own ancestor."""
        node = new_parent
        while node is not None:
            if self.pk is not None and node.pk == self.pk:
                return True
            node = node.parent
        return False

    def descendant_ids(self):
        """Ids of all children, grandchildren, ... (breadth-first)."""
        found, frontier = [], [self.pk]
        while frontier:
            children = list(
                Category.objects.filter(parent_id__in=frontier).values_list("pk", flat=True)
            )
            found.extend(children)
            frontier = children
        return found

    def clean(self):
        if self.parent_id:
            if self.would_create_cycle(self.parent):
                raise ValidationError(
                    {"parent": "A category cannot be its own parent or the parent of one of its ancestors."}
                )
            if self.is_active and not self.parent.is_active:
                raise ValidationError(
                    {"is_active": "An inactive parent cannot have an active child. Activate the parent first."}
                )

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def deactivate(self):
        """Deactivate this category and every category below it."""
        ids = [self.pk] + self.descendant_ids()
        Category.objects.filter(pk__in=ids).update(is_active=False, updated_at=timezone.now())
        self.is_active = False


class Product(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    # One canonical category per product (decision documented in SPRINT_2.md).
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, validators=[validate_lowercase_slug])
    description = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    # Column + validation rule only; management is Sprint 3.
    specifications = models.JSONField(default=dict, blank=True, validators=[validate_specifications])

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=["draft", "published", "archived"]),
                name="product_status_valid",
            ),
        ]

    def __str__(self):
        return self.name

    def has_active_sku(self):
        return self.pk is not None and self.skus.filter(is_active=True).exists()

    def clean(self):
        if self.status == self.Status.PUBLISHED:
            problems = []
            if not self.has_active_sku():
                problems.append("A published product needs at least one active SKU.")
            if not self.category.is_active:
                problems.append("A published product must be in an active category.")
            if problems:
                raise ValidationError({"status": problems})

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class Variant(TimeStampedModel):
    """
    One *valid* option combination of a product, e.g. {"color": "Black", "size": "M"}.
    A combination that is not sold simply has no Variant row (no fake / zero-stock SKU).
    """

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    option_values = models.JSONField()
    # Normalised copy of option_values used for the uniqueness rule, e.g. "color=black|size=m".
    combo_key = models.CharField(max_length=255, editable=False)

    class Meta:
        ordering = ["product_id", "id"]
        constraints = [
            models.UniqueConstraint(fields=["product", "combo_key"], name="unique_variant_combo_per_product"),
        ]

    def __str__(self):
        return f"{self.product.name} [{self.label}]"

    @property
    def label(self):
        return " / ".join(str(v) for _, v in sorted(self.option_values.items()))

    @staticmethod
    def make_combo_key(option_values):
        return "|".join(
            f"{k.strip().lower()}={v.strip().lower()}" for k, v in sorted(option_values.items())
        )

    def clean(self):
        ov = self.option_values
        if not isinstance(ov, dict) or not ov:
            raise ValidationError({"option_values": "Give at least one option, e.g. {\"color\": \"Black\", \"size\": \"M\"}."})
        for k, v in ov.items():
            if not isinstance(k, str) or not isinstance(v, str) or not k.strip() or not v.strip():
                raise ValidationError({"option_values": "Option names and values must be non-empty text."})
        self.combo_key = self.make_combo_key(ov)

        # Every variant of a product must use the same option names.
        sibling = Variant.objects.filter(product_id=self.product_id).exclude(pk=self.pk).first()
        if sibling is not None:
            wanted = {k.strip().lower() for k in sibling.option_values}
            given = {k.strip().lower() for k in ov}
            if wanted != given:
                raise ValidationError(
                    {"option_values": f"This product's variants use the options {sorted(wanted)}; got {sorted(given)}."}
                )

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class SKU(TimeStampedModel):
    """The sellable unit: has its own unique code, price and stock."""

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="skus")
    # Null for simple products that have no variants (CAT03: zero or more variants).
    variant = models.ForeignKey(Variant, null=True, blank=True, on_delete=models.PROTECT, related_name="skus")
    code = models.CharField(max_length=64, unique=True, validators=[validate_sku_code])
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock_quantity = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]
        verbose_name = "SKU"
        constraints = [
            models.CheckConstraint(condition=Q(price__gt=0), name="sku_price_positive"),
            models.CheckConstraint(condition=Q(stock_quantity__gte=0), name="sku_stock_not_negative"),
        ]

    def __str__(self):
        return self.code

    @property
    def available(self):
        return self.is_active and self.stock_quantity > 0

    def clean(self):
        self.code = (self.code or "").strip().upper()
        if self.variant_id and self.variant.product_id != self.product_id:
            raise ValidationError({"variant": "This variant belongs to a different product."})
        if self.price is not None and self.price <= 0:
            raise ValidationError({"price": "Price must be greater than zero."})
        if self.stock_quantity is not None and self.stock_quantity < 0:
            raise ValidationError({"stock_quantity": "Stock cannot be negative."})
        # A published product must always keep at least one active SKU.
        if not self.is_active and self.product.status == Product.Status.PUBLISHED:
            others = SKU.objects.filter(product_id=self.product_id, is_active=True).exclude(pk=self.pk)
            if not others.exists():
                raise ValidationError(
                    {"is_active": "This is the last active SKU of a published product. Move the product to draft or archived first."}
                )

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class Asset(TimeStampedModel):
    """Schema only in Sprint 2. Upload and management come in Sprint 3."""

    class Role(models.TextChoices):
        MAIN = "main", "Main image"
        GALLERY = "gallery", "Gallery"
        SIZE_CHART = "size_chart", "Size chart"

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="assets")
    variant = models.ForeignKey(Variant, null=True, blank=True, on_delete=models.SET_NULL, related_name="assets")
    storage_key = models.CharField(max_length=255)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.GALLERY)
    alt_text = models.CharField(max_length=255, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["product_id", "sort_order", "id"]

    def __str__(self):
        return self.storage_key
