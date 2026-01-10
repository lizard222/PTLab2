# store/api_urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import api_views

# Для ViewSets используем роутер
router = DefaultRouter()
router.register(r'factions', api_views.FactionViewSet)
router.register(r'products', api_views.ProductViewSet)


urlpatterns = [
    path('', include(router.urls)),
    
    path('products/', api_views.ProductListAPI.as_view(), name='api_product_list'),
    
    path('cart/', api_views.CartAPIView.as_view(), name='api_cart'),
    path('cart/items/<int:item_id>/', api_views.CartItemAPIView.as_view(), name='api_cart_item'),
    
    path('orders/create/', api_views.OrderAPIView.as_view(), name='api_create_order'),

    path('auth/', include('rest_framework.urls')),  # Web-интерфейс DRF
]