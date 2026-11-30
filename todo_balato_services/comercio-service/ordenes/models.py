import uuid
from django.db import models


class Orden(models.Model):
    ESTADO_CHOICES = [
        ("PENDIENTE_PAGO", "PENDIENTE_PAGO"),
        ("CONFIRMACION_PENDIENTE", "CONFIRMACION_PENDIENTE"),
        ("CONFIRMADA", "CONFIRMADA"),
        ("RECHAZADA", "RECHAZADA"),
        ("CANCELADA", "CANCELADA"),
        ("VENCIDA", "VENCIDA"),
        ("REVISION_REQUERIDA", "REVISION_REQUERIDA"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cliente_id = models.UUIDField(db_index=True)  # referencia al Usuario de Gestión, no FK real
    cliente_correo = models.EmailField(blank=True, default="")
    estado = models.CharField(max_length=30, choices=ESTADO_CHOICES, default="PENDIENTE_PAGO")
    moneda = models.CharField(max_length=3, default="CLP")
    total = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    idempotency_key = models.CharField(max_length=100, unique=True)
    reserva_expira_en = models.DateTimeField(null=True, blank=True)
    confirmada_en = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Orden {self.id} ({self.estado})"


class DetalleOrden(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    orden = models.ForeignKey(Orden, related_name="lineas", on_delete=models.CASCADE)
    producto_id = models.CharField(max_length=100)  # id de Mongo, es string
    nombre_producto = models.CharField(max_length=255)
    precio_unitario = models.DecimalField(max_digits=12, decimal_places=0)
    cantidad = models.PositiveIntegerField()
    subtotal = models.DecimalField(max_digits=12, decimal_places=0)


class Carrito(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cliente_id = models.UUIDField(unique=True, db_index=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)


class LineaCarrito(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    carrito = models.ForeignKey(Carrito, related_name="lineas", on_delete=models.CASCADE)
    producto_id = models.CharField(max_length=100)
    cantidad = models.PositiveIntegerField()

    class Meta:
        unique_together = ("carrito", "producto_id")


class Pago(models.Model):
    ESTADO_CHOICES = [
        ("PENDIENTE", "PENDIENTE"),
        ("APROBADO", "APROBADO"),
        ("RECHAZADO", "RECHAZADO"),
        ("CANCELADO", "CANCELADO"),
        ("POR_VERIFICAR", "POR_VERIFICAR"),  # Webpay no respondió: se vuelve a consultar
        ("INCONSISTENTE", "INCONSISTENTE"),  # Webpay autorizó pero monto u orden no coinciden
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    orden = models.OneToOneField(Orden, related_name="pago", on_delete=models.CASCADE)
    proveedor = models.CharField(max_length=50, default="webpay_plus")
    token_ws = models.CharField(max_length=255, null=True, blank=True)
    id_externo = models.CharField(max_length=255, null=True, blank=True)
    buy_order = models.CharField(max_length=26, unique=True, null=True, blank=True)  # máx. 26 caracteres en Webpay
    url_pago = models.URLField(max_length=500, null=True, blank=True)
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default="PENDIENTE")
    monto_verificado = models.DecimalField(max_digits=12, decimal_places=0, null=True, blank=True)
    moneda_verificada = models.CharField(max_length=3, null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)


class Notificacion(models.Model):
    TIPO_CHOICES = [
        ("CONFIRMACION_CLIENTE", "CONFIRMACION_CLIENTE"),
        ("CONFIRMACION_ADMIN", "CONFIRMACION_ADMIN"),
    ]
    ESTADO_CHOICES = [
        ("PENDIENTE", "PENDIENTE"),
        ("ENVIADO", "ENVIADO"),
        ("FALLIDO", "FALLIDO"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    orden = models.ForeignKey(Orden, related_name="notificaciones", on_delete=models.CASCADE)
    tipo = models.CharField(max_length=30, choices=TIPO_CHOICES)
    destinatario = models.EmailField()
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default="PENDIENTE")
    intentos = models.PositiveIntegerField(default=0)
    ultimo_error = models.TextField(null=True, blank=True)
    enviado_en = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["orden", "tipo"], name="uniq_notificacion_orden_tipo"),
        ]

    def __str__(self):
        return f"{self.tipo} -> {self.destinatario} ({self.estado})"


class EjecucionConciliacion(models.Model):
    RESULTADO_CHOICES = [
        ("VENCIDA_LIBERADA", "VENCIDA_LIBERADA"),
        ("CONFIRMADA_TARDIA", "CONFIRMADA_TARDIA"),
        ("RECHAZADA_CERRADA", "RECHAZADA_CERRADA"),
        ("CANCELADA_CERRADA", "CANCELADA_CERRADA"),
        ("REVISION_MANUAL", "REVISION_MANUAL"),
        ("SIN_CAMBIOS", "SIN_CAMBIOS"),
        ("ERROR", "ERROR"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    orden = models.ForeignKey(
        Orden,
        related_name="ejecuciones_conciliacion",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    resultado = models.CharField(max_length=30, choices=RESULTADO_CHOICES)
    requiere_revision_manual = models.BooleanField(default=False, db_index=True)
    intentos = models.PositiveIntegerField(default=1)
    ultimo_error = models.TextField(null=True, blank=True)
    ejecutado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-ejecutado_en"]

    def __str__(self):
        return f"Conciliacion {self.id} -> {self.resultado} (intentos={self.intentos})"

class RevisionAdministrativa(models.Model):
    administrador_id = models.UUIDField()
    orden = models.ForeignKey(Orden, related_name="revisiones_administrativas", on_delete=models.CASCADE)
    resultado = models.CharField(max_length=30, choices=EjecucionConciliacion.RESULTADO_CHOICES)
    requiere_revision_manual = models.BooleanField(default=False)
    ejecutado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-ejecutado_en", "-id"]
