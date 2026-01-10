from django.test import TestCase
from django.urls import reverse
from unittest.mock import Mock, patch, MagicMock
from decimal import Decimal
from django.contrib.auth.models import User
from .models import Product, Cart, CartItem
from . import views
import json

class MockTests(TestCase):
    """Тесты с использованием мок-объектов"""
    
    def setUp(self):
        """Базовые настройки"""
        self.user = User.objects.create_user(
            username='mock_user',
            password='testpass'
        )
        self.client.login(username='mock_user', password='testpass')
    
    # ========== МОКИ ДЛЯ ВНЕШНИХ ЗАВИСИМОСТЕЙ ==========
    
    @patch('store.views.Product.objects')
    def test_product_list_view_with_mock(self, mock_product_manager):
        """Тест главной страницы с моком Product.objects"""
        mock_queryset = Mock()
        mock_product_manager.all.return_value = mock_queryset
        mock_queryset.filter.return_value = mock_queryset
        
        mock_product = Mock()
        mock_product.id = 1
        mock_product.name = "Mock Product"
        mock_product.price = Decimal('1000.00')
        mock_product.get_discounted_price.return_value = Decimal('1000.00')
        
        mock_queryset.__iter__ = Mock(return_value=iter([mock_product]))
        
        response = self.client.get(reverse('product_list'))
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'store/faction_list.html')
        
        mock_product_manager.all.assert_called_once()
    
    @patch('store.views.get_object_or_404')
    @patch('store.views.Cart.objects')
    def test_add_to_cart_with_mocks(self, mock_cart_manager, mock_get_object_or_404):
        """Тест добавления в корзину с моками"""
        mock_product = Mock(spec=Product)
        mock_product.id = 1
        mock_product.name = "Mocked Product"
        
        mock_cart = Mock(spec=Cart)
        mock_cart.user = self.user
        
        mock_cart_item = Mock(spec=CartItem)
        mock_cart_item.quantity = 1
        mock_cart_item.save = Mock()
        
        mock_get_object_or_404.return_value = mock_product
        mock_cart_manager.get_or_create.return_value = (mock_cart, False)
        
        with patch('store.views.CartItem.objects.get_or_create') as mock_get_or_create:
            mock_get_or_create.return_value = (mock_cart_item, True)
            
            response = self.client.post(reverse('add_to_cart', args=[1]))
            
            self.assertEqual(response.status_code, 302)
            mock_get_object_or_404.assert_called_once_with(Product, id=1)
            mock_cart_manager.get_or_create.assert_called_once_with(user=self.user)
            mock_get_or_create.assert_called_once_with(cart=mock_cart, product=mock_product)
    
    # ========== МОКИ ДЛЯ БИЗНЕС-ЛОГИКИ ==========
    
    def test_product_discount_logic_with_mock(self):
        """Тест логики скидок с моком продукта"""
        mock_product = Mock(spec=Product)
        
        mock_product.product_type = 'MINIATURE'
        mock_product.price = Decimal('1000.00')
        
        def mock_get_discounted_price():
            if mock_product.product_type == 'STARTER_SET':
                return mock_product.price * Decimal('0.9')
            return mock_product.price
        
        mock_product.get_discounted_price = mock_get_discounted_price
        
        self.assertEqual(mock_product.get_discounted_price(), Decimal('1000.00'))
        
        mock_product.product_type = 'STARTER_SET'
        self.assertEqual(mock_product.get_discounted_price(), Decimal('900.00'))
    
    
    # ========== МОКИ ДЛЯ СЛОЖНЫХ ВЫЧИСЛЕНИЙ ==========
    
    @patch('store.models.Decimal')
    def test_cart_item_total_price_with_mock(self, mock_decimal):
        """Тест расчета общей стоимости с моком Decimal"""
        # Настраиваем моки
        mock_product = Mock()
        mock_product.get_discounted_price.return_value = Decimal('1000.00')
        
        mock_cart_item = Mock()
        mock_cart_item.product = mock_product
        mock_cart_item.quantity = 3
        
        def mock_total_price():
            return mock_product.get_discounted_price() * mock_cart_item.quantity
        
        mock_cart_item.total_price = mock_total_price
        
        result = mock_cart_item.total_price()
        mock_product.get_discounted_price.assert_called_once()
        
        self.assertEqual(result, Decimal('3000.00'))
    
    # ========== МОКИ ДЛЯ API ТЕСТОВ ==========
    
    @patch('store.api_views.Cart.objects')
    @patch('store.api_views.get_object_or_404')
    def test_api_cart_with_mocks(self, mock_get_object_or_404, mock_cart_manager):
        """Тест API корзины с моками"""
        from rest_framework.test import APIClient
        from rest_framework.authtoken.models import Token
        
        token = Token.objects.create(user=self.user)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        
        mock_cart = Mock()
        mock_cart.user = self.user
        mock_cart.cartitem_set = Mock()
        mock_cart.cartitem_set.all.return_value = []
        
        mock_cart_manager.get_or_create.return_value = (mock_cart, False)
        
        with patch('store.api_views.CartSerializer') as mock_serializer:
            mock_serializer_instance = Mock()
            mock_serializer_instance.data = {'id': 1, 'items': []}
            mock_serializer.return_value = mock_serializer_instance
            
            response = client.get(reverse('api_cart'))
            
            self.assertEqual(response.status_code, 200)
            mock_cart_manager.get_or_create.assert_called_once_with(user=self.user)
            mock_serializer.assert_called_once_with(mock_cart)
    
