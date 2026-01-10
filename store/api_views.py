# store/api_views.py
from rest_framework import viewsets, generics, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.db import transaction
from .models import Faction, Product, Cart, CartItem, Order
from .serializers import (
    FactionSerializer, ProductSerializer, 
    CartSerializer, CartItemSerializer,
    AddToCartSerializer
)

# ========== VIEWSETS (для админки или полного CRUD) ==========
class FactionViewSet(viewsets.ModelViewSet):
    """Полный CRUD для фракций"""
    queryset = Faction.objects.all()
    serializer_class = FactionSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

class ProductViewSet(viewsets.ModelViewSet):
    """Полный CRUD для товаров"""
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    
    def get_queryset(self):
        """Фильтрация товаров через API параметры"""
        queryset = Product.objects.all()
        
        # Фильтр по фракции
        faction_id = self.request.query_params.get('faction')
        if faction_id:
            queryset = queryset.filter(faction_id=faction_id)
        
        # Фильтр по типу товара
        product_type = self.request.query_params.get('type')
        if product_type:
            queryset = queryset.filter(product_type=product_type)
        
        return queryset

# ========== API VIEWS (для конкретных действий) ==========
class ProductListAPI(generics.ListAPIView):
    """Список товаров с фильтрами (публичный доступ)"""
    serializer_class = ProductSerializer
    
    def get_queryset(self):
        queryset = Product.objects.all()
        
        # Пример сложной фильтрации
        faction_id = self.request.query_params.get('faction')
        product_type = self.request.query_params.get('type')
        min_price = self.request.query_params.get('min_price')
        max_price = self.request.query_params.get('max_price')
        
        if faction_id:
            queryset = queryset.filter(faction_id=faction_id)
        if product_type:
            queryset = queryset.filter(product_type=product_type)
        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        if max_price:
            queryset = queryset.filter(price__lte=max_price)
            
        return queryset

class CartAPIView(APIView):
    """API для работы с корзиной текущего пользователя"""
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        """Получить корзину пользователя"""
        cart, created = Cart.objects.get_or_create(user=request.user)
        serializer = CartSerializer(cart)
        return Response(serializer.data)
    
    def post(self, request):
        """Добавить товар в корзину"""
        serializer = AddToCartSerializer(data=request.data)
        if serializer.is_valid():
            product_id = serializer.validated_data['product_id']
            quantity = serializer.validated_data.get('quantity', 1)
            
            # Бизнес-логика добавления в корзину
            product = get_object_or_404(Product, id=product_id)
            cart, _ = Cart.objects.get_or_create(user=request.user)
            
            cart_item, created = CartItem.objects.get_or_create(
                cart=cart, 
                product=product,
                defaults={'quantity': quantity}
            )
            
            if not created:
                cart_item.quantity += quantity
                cart_item.save()
            
            return Response(
                CartItemSerializer(cart_item).data,
                status=status.HTTP_201_CREATED
            )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class CartItemAPIView(APIView):
    """API для работы с конкретным элементом корзины"""
    permission_classes = [permissions.IsAuthenticated]
    
    def delete(self, request, item_id):
        """Удалить элемент из корзины"""
        cart_item = get_object_or_404(
            CartItem, 
            id=item_id,
            cart__user=request.user  # Важно: проверяем владельца!
        )
        cart_item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    
    def patch(self, request, item_id):
        """Обновить количество товара"""
        cart_item = get_object_or_404(
            CartItem, 
            id=item_id,
            cart__user=request.user
        )
        
        quantity = request.data.get('quantity')
        if quantity is None:
            return Response(
                {'error': 'quantity обязательное поле'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            quantity = int(quantity)
            if quantity <= 0:
                cart_item.delete()
                return Response(status=status.HTTP_204_NO_CONTENT)
            else:
                cart_item.quantity = quantity
                cart_item.save()
                return Response(CartItemSerializer(cart_item).data)
        except ValueError:
            return Response(
                {'error': 'quantity должно быть числом'},
                status=status.HTTP_400_BAD_REQUEST
            )

class OrderAPIView(APIView):
    """API для работы с заказами"""
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        """Создать заказ из корзины"""
        cart = get_object_or_404(Cart, user=request.user)
        
        if not cart.cartitem_set.exists():
            return Response(
                {'error': 'Корзина пуста'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Проверяем наличие товаров на складе
        for item in cart.cartitem_set.all():
            if item.quantity > item.product.stock:
                return Response(
                    {'error': f'Недостаточно товара: {item.product.name}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        # Создаем заказ в транзакции
        with transaction.atomic():
            # Рассчитываем общую сумму
            total_price = sum(item.total_price() for item in cart.cartitem_set.all())
            
            # Создаем заказ
            order = Order.objects.create(
                user=request.user,
                total_price=total_price,
                status='PROCESSING'
            )
            
            # Добавляем товары в заказ
            order.items.set(cart.cartitem_set.all())
            
            # Уменьшаем остатки на складе
            for item in cart.cartitem_set.all():
                item.product.stock -= item.quantity
                item.product.save()
            
            # Очищаем корзину
            cart.cartitem_set.all().delete()
        
        # Здесь можно добавить отправку email, уведомлений и т.д.
        
        return Response(
            {
                'order_id': order.id,
                'total_price': str(total_price),
                'status': order.status,
                'message': 'Заказ успешно создан'
            },
            status=status.HTTP_201_CREATED
        )