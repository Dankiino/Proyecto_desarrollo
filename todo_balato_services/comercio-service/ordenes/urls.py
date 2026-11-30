from django.urls import path
from .views import CarritoCalcularView, CheckoutView, ConsultarOrdenView
from .views_pagos import IniciarPagoView, ReverificarPagoView, retorno_webpay
from .carrito_views import CarritoView, CombinarCarritoView, ItemCarritoView
from .health_views import CatalogoInternoHealthView, DbHealthView, HealthView

from .admin_ordenes import AdminOrdenDetalleView, AdminOrdenRevisionView, AdminOrdenesView

urlpatterns = [
    path("health", HealthView.as_view()),
    path("health/db", DbHealthView.as_view()),
    path("health/catalogo", CatalogoInternoHealthView.as_view()),
    path("admin/ordenes", AdminOrdenesView.as_view()),
    path("admin/ordenes/<uuid:orden_id>", AdminOrdenDetalleView.as_view()),
    path("admin/ordenes/<uuid:orden_id>/revision", AdminOrdenRevisionView.as_view()),
    path("carrito", CarritoView.as_view()),
    path("carrito/calcular", CarritoCalcularView.as_view()),
    path("carrito/combinar", CombinarCarritoView.as_view()),
    path("carrito/items/<str:producto_id>", ItemCarritoView.as_view()),
    path("checkout", CheckoutView.as_view()),
    path(
        "ordenes/<uuid:orden_id>",
        ConsultarOrdenView.as_view(),
        name="consultar-orden",
    ),
    path("pagos/iniciar", IniciarPagoView.as_view()),
    path("pagos/webpay/retorno", retorno_webpay),
    path("pagos/<uuid:orden_id>/reverificar", ReverificarPagoView.as_view()),
]
