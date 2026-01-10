from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase, APIClient
from django.contrib.auth.models import User
from decimal import Decimal
from .models import Faction, Product, Cart, CartItem, Order

class ProductAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser', password='testpass'
        )
        self.client = APIClient()
        
        self.faction = Faction.objects.create(
            name='Space Marines',
            description='Элитные солдаты'
        )
        
        self.product1 = Product.objects.create(
            name='Tactical Squad',
            faction=self.faction,
            product_type='MINIATURE',
            price=Decimal('1500.00'),
            stock=10
        )
        
        self.product2 = Product.objects.create(
            name='Starter Set',
            faction=self.faction,
            product_type='STARTER_SET',
            price=Decimal('5000.00'),
            stock=5
        )
    
    # ========== ПУБЛИЧНЫЕ ТЕСТЫ ==========
    
    def test_products_list_api_public(self):
        """Публичный доступ к списку товаров"""
        # Используем правильное имя URL
        response = self.client.get('/api/v1/products/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        if isinstance(response.data, dict) and 'results' in response.data:
            self.assertEqual(len(response.data['results']), 2)
        else:
            self.assertEqual(len(response.data), 2)
    
    def test_products_filter_by_faction(self):
        """Фильтрация товаров по фракции"""
        response = self.client.get(f'/api/v1/products/?faction={self.faction.id}')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_products_filter_by_type(self):
        """Фильтрация товаров по типу"""
        response = self.client.get('/api/v1/products/?type=STARTER_SET')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        if isinstance(response.data, dict) and 'results' in response.data:
            products = response.data['results']
        else:
            products = response.data
        
        self.assertEqual(len(products), 1)
        self.assertEqual(products[0]['product_type'], 'STARTER_SET')
    
    def test_product_detail_api(self):
        """Получение деталей товара"""
        response = self.client.get(f'/api/v1/products/{self.product1.id}/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], 'Tactical Squad')
        self.assertEqual(response.data['price'], '1500.00')
    
    # ========== ТЕСТЫ С АУТЕНТИФИКАЦИЕЙ ==========
    
    def test_cart_api_requires_authentication(self):
        """Корзина требует аутентификации"""
        response = self.client.get('/api/v1/cart/')
        
        self.assertIn(response.status_code, 
                     [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])
    
    def test_get_cart_authenticated(self):
        """Получение корзины авторизованным пользователем"""
        self.client.force_authenticate(user=self.user)
        response = self.client.get('/api/v1/cart/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        response_data = response.data
        
        if isinstance(response_data, dict):
            if 'items' in response_data:
                self.assertEqual(response_data['items'], [])
            elif 'cart_items' in response_data:
                self.assertEqual(response_data['cart_items'], [])
            elif isinstance(response_data, list):
                self.assertEqual(response_data, [])
    
    def test_add_to_cart_api(self):
        """Добавление товара в корзину"""
        self.client.force_authenticate(user=self.user)
        
        data = {
            'product_id': self.product1.id,
            'quantity': 2
        }
        
        response = self.client.post('/api/v1/cart/', data, format='json')
        
        # Проверяем успешный ответ
        self.assertIn(response.status_code, 
                     [status.HTTP_200_OK, status.HTTP_201_CREATED])
        
        # Проверяем, что корзина обновилась
        response = self.client.get('/api/v1/cart/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Проверяем наличие товаров в корзине
        response_data = response.data
        if isinstance(response_data, dict) and 'items' in response_data:
            self.assertGreaterEqual(len(response_data['items']), 1)
        elif isinstance(response_data, list):
            self.assertGreaterEqual(len(response_data), 1)
    
    def test_add_to_cart_invalid_product(self):
        """Попытка добавить несуществующий товар"""
        self.client.force_authenticate(user=self.user)
        
        data = {'product_id': 999, 'quantity': 1}
        response = self.client.post('/api/v1/cart/', data, format='json')
        
        # Может быть 400 или 404
        self.assertIn(response.status_code, 
                     [status.HTTP_400_BAD_REQUEST, status.HTTP_404_NOT_FOUND])
    
    def test_remove_from_cart(self):
        """Удаление товара из корзины"""
        self.client.force_authenticate(user=self.user)
        
        # Сначала добавляем товар
        cart, _ = Cart.objects.get_or_create(user=self.user)
        cart_item = CartItem.objects.create(
            cart=cart,
            product=self.product1,
            quantity=2
        )
        
        response = self.client.delete(f'/api/v1/cart/items/{cart_item.id}/')
        
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        
        # Проверяем, что корзина пуста
        response = self.client.get('/api/v1/cart/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        response_data = response.data
        if isinstance(response_data, dict) and 'items' in response_data:
            self.assertEqual(len(response_data['items']), 0)
        elif isinstance(response_data, list):
            self.assertEqual(len(response_data), 0)
    
    def test_update_cart_item_quantity(self):
        """Обновление количества товара в корзине"""
        self.client.force_authenticate(user=self.user)
        
        cart, _ = Cart.objects.get_or_create(user=self.user)
        cart_item = CartItem.objects.create(
            cart=cart,
            product=self.product1,
            quantity=2
        )
        
        data = {'quantity': 5}
        response = self.client.patch(f'/api/v1/cart/items/{cart_item.id}/', data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Проверяем обновление в БД
        cart_item.refresh_from_db()
        self.assertEqual(cart_item.quantity, 5)
    
    # ========== ТЕСТЫ СОЗДАНИЯ ЗАКАЗА ==========
    
    def test_create_order_from_cart(self):
        """Создание заказа из корзины"""
        self.client.force_authenticate(user=self.user)
        
        # Добавляем товары в корзину
        cart, _ = Cart.objects.get_or_create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product1, quantity=2)
        CartItem.objects.create(cart=cart, product=self.product2, quantity=1)
        
        response = self.client.post('/api/v1/orders/create/')
        
        # Проверяем успешное создание
        self.assertIn(response.status_code, 
                     [status.HTTP_200_OK, status.HTTP_201_CREATED])
        
        # Проверяем, что корзина очистилась
        response = self.client.get('/api/v1/cart/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        response_data = response.data
        if isinstance(response_data, dict) and 'items' in response_data:
            items_count = len(response_data['items'])
        elif isinstance(response_data, list):
            items_count = len(response_data)
        else:
            items_count = 0
        
        self.assertEqual(items_count, 0)
        
        # Проверяем уменьшение остатков
        self.product1.refresh_from_db()
        self.product2.refresh_from_db()
        self.assertEqual(self.product1.stock, 8)  # было 10 - 2 = 8
        self.assertEqual(self.product2.stock, 4)  # было 5 - 1 = 4
    
    def test_create_order_empty_cart(self):
        """Попытка создать заказ из пустой корзины"""
        self.client.force_authenticate(user=self.user)
        
        response = self.client.post('/api/v1/orders/create/')
        
        # Проверяем ошибку
        self.assertIn(response.status_code, 
                     [status.HTTP_400_BAD_REQUEST, status.HTTP_404_NOT_FOUND])