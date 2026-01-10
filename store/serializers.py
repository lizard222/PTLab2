# store/serializers.py
from rest_framework import serializers
from .models import Faction, Product, Cart, CartItem, Order
from django.contrib.auth.models import User

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email']

class FactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Faction
        fields = ['id', 'name', 'description', 'logo']

class ProductSerializer(serializers.ModelSerializer):
    faction = FactionSerializer(read_only=True)
    faction_id = serializers.PrimaryKeyRelatedField(
        queryset=Faction.objects.all(),
        source='faction',
        write_only=True
    )
    
    class Meta:
        model = Product
        fields = [
            'id', 'name', 'faction', 'faction_id',
            'product_type', 'description', 'price',
            'stock', 'get_discounted_price', 'image'
        ]
        read_only_fields = ['get_discounted_price']

class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(),
        source='product',
        write_only=True
    )
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    
    class Meta:
        model = CartItem
        fields = ['id', 'product', 'product_id', 'quantity', 'total_price']

class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = Cart
        fields = ['id', 'user', 'created_at', 'items']

class AddToCartSerializer(serializers.Serializer):
    """Специальный сериализатор для добавления в корзину"""
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(default=1, min_value=1)
    
    def validate_product_id(self, value):
        if not Product.objects.filter(id=value).exists():
            raise serializers.ValidationError("Товар не найден")
        return value