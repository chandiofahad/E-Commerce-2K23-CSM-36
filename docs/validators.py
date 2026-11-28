import re

from django.core.exceptions import ValidationError

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SKU_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]{2,63}$")


def validate_lowercase_slug(value):
    """Slugs are lowercase letters, digits and single hyphens only."""
    if not SLUG_RE.match(value):
        raise ValidationError(
            "Slug must be lowercase letters, numbers and single hyphens (e.g. 'oversized-hoodie')."
        )


def validate_sku_code(value):
    """SKU codes are stored in upper case, e.g. HOOD-BLK-M."""
    if not SKU_CODE_RE.match(value):
        raise ValidationError(
            "SKU code must be 3-64 characters: capital letters, numbers and hyphens (e.g. HOOD-BLK-M)."
        )


def validate_specifications(value):
    """
    Written validation rule for Product.specifications (JSONB column):

      * must be a flat JSON object (no nesting);
      * at most 20 keys;
      * keys are non-empty strings up to 50 characters;
      * values are strings (up to 200 chars), numbers or booleans.

    Only the column and this rule exist in Sprint 2. Editing specifications
    through the admin API is part of the Sprint 3 backlog.
    """
    if not isinstance(value, dict):
        raise ValidationError("Specifications must be a JSON object.")
    if len(value) > 20:
        raise ValidationError("Specifications can have at most 20 keys.")
    for key, val in value.items():
        if not isinstance(key, str) or not key.strip() or len(key) > 50:
            raise ValidationError("Specification keys must be non-empty strings up to 50 characters.")
        if isinstance(val, bool) or isinstance(val, (int, float)):
            continue
        if isinstance(val, str) and len(val) <= 200:
            continue
        raise ValidationError(
            f"Specification '{key}' must be a string (max 200 chars), number or boolean."
        )
