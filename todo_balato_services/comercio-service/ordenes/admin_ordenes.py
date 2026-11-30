from datetime import date, datetime, time, timedelta, timezone

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .conciliacion import conciliar_orden
from .models import DetalleOrden, Orden, Pago, RevisionAdministrativa
from .permissions import EsAdminActivo


ESTADOS_ATENCION = ("CONFIRMACION_PENDIENTE", "REVISION_REQUERIDA")
PAGOS_ATENCION = ("POR_VERIFICAR", "INCONSISTENTE")
ATENCION = Q(estado__in=ESTADOS_ATENCION) | Q(pago__estado__in=PAGOS_ATENCION)


class FiltrosOrdenes(serializers.Serializer):
    estado = serializers.ChoiceField(choices=Orden.ESTADO_CHOICES, required=False)
    desde = serializers.DateField(required=False)
    hasta = serializers.DateField(required=False)
    solo_atencion = serializers.BooleanField(required=False)

    def validate(self, datos):
        desde, hasta = datos.get("desde"), datos.get("hasta")
        if desde and hasta and desde > hasta:
            raise serializers.ValidationError({"hasta": "Debe ser igual o posterior a desde."})
        return datos


class PagoResumen(serializers.ModelSerializer):
    class Meta:
        model = Pago
        fields = ("proveedor", "estado", "monto_verificado", "moneda_verificada",
                  "creado_en", "actualizado_en")


class PagoDetalle(PagoResumen):
    class Meta(PagoResumen.Meta):
        fields = PagoResumen.Meta.fields + ("buy_order",)


class LineaResumen(serializers.ModelSerializer):
    class Meta:
        model = DetalleOrden
        fields = ("id", "producto_id", "nombre_producto", "precio_unitario", "cantidad", "subtotal")


class RevisionResumen(serializers.ModelSerializer):
    class Meta:
        model = RevisionAdministrativa
        fields = ("resultado", "requiere_revision_manual", "ejecutado_en")


class OrdenResumen(serializers.ModelSerializer):
    pago = PagoResumen(read_only=True)
    requiere_atencion = serializers.SerializerMethodField()

    class Meta:
        model = Orden
        fields = ("id", "cliente_id", "estado", "total", "moneda", "creado_en",
                  "pago", "requiere_atencion")

    def get_requiere_atencion(self, orden):
        pago = getattr(orden, "pago", None)
        return orden.estado in ESTADOS_ATENCION or (
            pago is not None and pago.estado in PAGOS_ATENCION
        )


class OrdenDetalle(OrdenResumen):
    pago = PagoDetalle(read_only=True)
    lineas = LineaResumen(many=True, read_only=True)
    ultima_revision = serializers.SerializerMethodField()

    class Meta(OrdenResumen.Meta):
        fields = OrdenResumen.Meta.fields + (
            "cliente_correo", "lineas", "actualizado_en", "reserva_expira_en",
            "confirmada_en", "ultima_revision",
        )

    def get_ultima_revision(self, orden):
        if "revision" in self.context:
            return self.context["revision"]
        revision = orden.revisiones_administrativas.first()
        return RevisionResumen(revision).data if revision else None


class AdminOrdenesView(APIView):
    permission_classes = [EsAdminActivo]

    def get(self, request):
        filtros = FiltrosOrdenes(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        datos = filtros.validated_data
        ordenes = Orden.objects.select_related("pago").order_by("-creado_en", "-id")
        if "estado" in datos:
            ordenes = ordenes.filter(estado=datos["estado"])
        if "desde" in datos:
            inicio = datetime.combine(datos["desde"], time.min, tzinfo=timezone.utc)
            ordenes = ordenes.filter(creado_en__gte=inicio)
        if "hasta" in datos and datos["hasta"] < date.max:
            fin = datetime.combine(datos["hasta"] + timedelta(days=1), time.min, tzinfo=timezone.utc)
            ordenes = ordenes.filter(creado_en__lt=fin)
        if datos.get("solo_atencion"):
            ordenes = ordenes.filter(ATENCION)

        paginador = PageNumberPagination()
        paginador.page_size = 20
        pagina = paginador.paginate_queryset(ordenes, request, view=self)
        return paginador.get_paginated_response(OrdenResumen(pagina, many=True).data)


class AdminOrdenDetalleView(APIView):
    permission_classes = [EsAdminActivo]

    def get(self, request, orden_id):
        orden = get_object_or_404(Orden.objects.select_related("pago"), pk=orden_id)
        return Response(OrdenDetalle(orden).data)


class AdminOrdenRevisionView(APIView):
    permission_classes = [EsAdminActivo]

    def post(self, request, orden_id):
        ejecucion = conciliar_orden(orden_id, administrador_id=request.user.id)
        if ejecucion is None:
            raise NotFound("Pedido inexistente.")
        orden = Orden.objects.select_related("pago").get(pk=orden_id)
        revision = RevisionResumen(ejecucion).data
        return Response({
            "revision": revision,
            "orden": OrdenDetalle(orden, context={"revision": revision}).data,
        })
