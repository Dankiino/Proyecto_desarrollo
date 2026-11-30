from django.contrib import admin

from .models import DetalleOrden, EjecucionConciliacion, Notificacion, Orden, Pago


@admin.register(Orden)
class OrdenAdmin(admin.ModelAdmin):
    list_display = ("id", "cliente_correo", "estado", "total", "moneda", "confirmada_en", "creado_en")
    list_filter = ("estado", "moneda")
    search_fields = ("id", "cliente_correo")


@admin.register(Notificacion)
class NotificacionAdmin(admin.ModelAdmin):
    list_display = ("orden_id", "tipo", "destinatario", "estado", "intentos", "enviado_en", "actualizado_en")
    list_filter = ("estado", "tipo")
    search_fields = ("orden__id", "destinatario")
    readonly_fields = (
        "orden",
        "tipo",
        "destinatario",
        "estado",
        "intentos",
        "ultimo_error",
        "enviado_en",
        "creado_en",
        "actualizado_en",
    )


@admin.register(Pago)
class PagoAdmin(admin.ModelAdmin):
    exclude = ("token_ws",)
    list_display = ("orden_id", "proveedor", "buy_order", "estado", "monto_verificado", "actualizado_en")
    list_filter = ("estado", "proveedor")


admin.site.register(DetalleOrden)
admin.site.register(EjecucionConciliacion)
