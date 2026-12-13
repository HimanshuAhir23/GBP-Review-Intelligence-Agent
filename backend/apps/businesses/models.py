from django.db import models


class Business(models.Model):
    business_name = models.CharField(max_length=255, db_index=True)
    brand_name = models.CharField(max_length=255, blank=True, default="")
    business_category = models.CharField(max_length=150, db_index=True)
    description = models.TextField(blank=True, default="")
    location = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "businesses"
        ordering = ["business_name"]
        indexes = [
            models.Index(fields=["business_name", "business_category"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["business_name", "business_category", "location"],
                name="uq_business_name_category_location",
            )
        ]

    def __str__(self) -> str:
        return f"{self.business_name} ({self.business_category})"
