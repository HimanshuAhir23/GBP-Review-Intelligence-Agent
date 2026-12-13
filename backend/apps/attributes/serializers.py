from rest_framework import serializers
from .models import AttributeDefinition


class AttributeDefinitionSerializer(serializers.ModelSerializer):
    parent_attribute_name = serializers.CharField(
        source="parent_attribute.attribute_name", read_only=True, default=None
    )
    business_name = serializers.CharField(
        source="business.business_name", read_only=True, default=None
    )

    class Meta:
        model = AttributeDefinition
        fields = [
            "id",
            "business_category",
            "attribute_name",
            "parent_attribute",
            "parent_attribute_name",
            "attribute_category",
            "description",
            "business",
            "business_name",
            "is_system_defined",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "parent_attribute_name", "business_name"]

    def validate(self, attrs):
        parent = attrs.get("parent_attribute")
        instance = getattr(self, "instance", None)
        if parent and instance and parent.pk == instance.pk:
            raise serializers.ValidationError(
                {"parent_attribute": "An attribute cannot be its own parent."}
            )
        category = attrs.get(
            "business_category",
            instance.business_category if instance else None,
        )
        name = attrs.get(
            "attribute_name",
            instance.attribute_name if instance else None,
        )
        business = attrs.get("business", instance.business if instance else None)
        if category and name:
            qs = AttributeDefinition.objects.filter(
                business_category__iexact=category.strip(),
                attribute_name__iexact=name.strip(),
                business=business,
            )
            if instance:
                qs = qs.exclude(pk=instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {"attribute_name": "This attribute already exists for the selected category/business."}
                )
        return attrs
