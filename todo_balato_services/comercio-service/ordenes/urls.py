from django.urls import path
from .views import CarritoCalcularView, CheckoutView
from .views_pagos import IniciarPagoView, ReverificarPagoView, retorno_webpay
from .carrito_views import CarritoView, CombinarCarritoView, ItemCarritoView
from .health_views import CatalogoInternoHealthView, DbHealthView, HealthView

urlpatterns = [
    path("health", HealthView.as_view()),
    path("health/db", DbHealthView.as_view()),
    path("health/catalogo", CatalogoInternoHealthView.as_view()),
    path("carrito", CarritoView.as_view()),
    path("carrito/calcular", CarritoCalcularView.as_view()),
    path("carrito/combinar", CombinarCarritoView.as_view()),
    path("carrito/items/<str:producto_id>", ItemCarritoView.as_view()),
    path("checkout", CheckoutView.as_view()),
    path("pagos/iniciar", IniciarPagoView.as_view()),
    path("pagos/webpay/retorno", retorno_webpay),
    path("pagos/<uuid:orden_id>/reverificar", ReverificarPagoView.as_view()),
]