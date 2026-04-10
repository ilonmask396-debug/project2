from rest_framework import serializers

from .models import Ad, Category, City


class AdSerializer(serializers.ModelSerializer):
    author = serializers.CharField(source="author.username", read_only=True)
    category = serializers.CharField(source="category.name", read_only=True)
    city = serializers.CharField(source="city.name", read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(source="category", queryset=Category.objects.all(), write_only=True)
    city_id = serializers.PrimaryKeyRelatedField(source="city", queryset=City.objects.all(), write_only=True)

    class Meta:
        model = Ad
        fields = [
            "uuid",
            "title",
            "description",
            "price",
            "is_top",
            "is_moderated",
            "category",
            "category_id",
            "city",
            "city_id",
            "author",
            "created_at",
        ]
        read_only_fields = ["uuid", "is_top", "is_moderated", "author", "created_at", "category", "city"]

    def create(self, validated_data):
        validated_data["author"] = self.context["request"].user
        validated_data["is_moderated"] = False
        return super().create(validated_data)
