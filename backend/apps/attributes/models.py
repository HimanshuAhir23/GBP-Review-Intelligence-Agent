from django.db import models
from apps.businesses.models import Business


class AttributeDefinition(models.Model):
    business_category = models.CharField(max_length=150, db_index=True)
    attribute_name = models.CharField(max_length=150, db_index=True)
    parent_attribute = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="child_attributes",
    )
    attribute_category = models.CharField(max_length=100, blank=True, default="General")
    description = models.TextField(blank=True, default="")
    business = models.ForeignKey(
        Business,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="custom_attributes",
        help_text="Optional: scope custom attribute to a specific business.",
    )
    is_system_defined = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "attribute_definitions"
        ordering = ["business_category", "attribute_name"]
        indexes = [
            models.Index(fields=["business_category", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.business_category} -> {self.attribute_name}"
