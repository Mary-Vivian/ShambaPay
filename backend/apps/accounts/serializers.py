from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.common.phone import normalize_phone

from .models import AuditLog, CollectionPoint, Organization, User


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ["id", "name", "slug", "min_payout", "sms_signature"]
        read_only_fields = ["id", "slug"]


class CollectionPointSerializer(serializers.ModelSerializer):
    class Meta:
        model = CollectionPoint
        fields = ["id", "name", "county", "location", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_name(self, value):
        org = self.context["organization"]
        qs = CollectionPoint.objects.filter(organization=org, name__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A collection point with this name already exists.")
        return value


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, min_length=8)
    collection_point_name = serializers.CharField(source="collection_point.name", read_only=True, default=None)

    class Meta:
        model = User
        fields = [
            "id",
            "name",
            "email",
            "phone",
            "role",
            "collection_point",
            "collection_point_name",
            "is_active",
            "password",
            "last_login",
            "date_joined",
        ]
        read_only_fields = ["id", "last_login", "date_joined"]

    def validate_phone(self, value):
        return normalize_phone(value) if value else ""

    def validate_collection_point(self, value):
        if value and value.organization_id != self.context["organization"].id:
            raise serializers.ValidationError("Unknown collection point.")
        return value

    def validate(self, attrs):
        role = attrs.get("role", getattr(self.instance, "role", None))
        point = attrs.get("collection_point", getattr(self.instance, "collection_point", None))
        if role == User.Role.CLERK and not point:
            raise serializers.ValidationError({"collection_point": ["A clerk must belong to a collection point."]})
        if not self.instance and not attrs.get("password"):
            raise serializers.ValidationError({"password": ["Required for a new user."]})
        if attrs.get("password"):
            validate_password(attrs["password"])
        return attrs

    def create(self, validated):
        password = validated.pop("password")
        return User.objects.create_user(password=password, **validated)

    def update(self, instance, validated):
        password = validated.pop("password", None)
        for key, value in validated.items():
            setattr(instance, key, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class MeSerializer(serializers.ModelSerializer):
    organization = OrganizationSerializer(read_only=True)
    collection_point = CollectionPointSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "name", "email", "phone", "role", "organization", "collection_point"]


class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        if not self.user.organization_id:
            raise serializers.ValidationError({"detail": "This account is not linked to a business."})
        data["user"] = MeSerializer(self.user).data
        return data

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["org"] = user.organization_id
        return token


class AuditLogSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.name", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = ["id", "user", "user_name", "action", "entity", "entity_id", "before", "after", "ip", "created_at"]
