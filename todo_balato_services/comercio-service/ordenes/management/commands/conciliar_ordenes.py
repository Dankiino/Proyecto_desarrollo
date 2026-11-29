from django.core.management.base import BaseCommand

from ordenes.conciliacion import conciliar_ordenes_vencidas
from ordenes.models import Orden


class Command(BaseCommand):
    help = (
        "Revisa órdenes con tiempo de pago vencido o en confirmación/revisión pendiente, "
        "consulta Webpay antes de liberar stock y registra resultados de conciliación."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--limite",
            type=int,
            default=None,
            help="Cantidad máxima de órdenes a conciliar en esta ejecución.",
        )

    def handle(self, *args, **options):
        limite = options.get("limite")
        ejecuciones = conciliar_ordenes_vencidas(limite=limite)

        revision_ids = []
        for ejec in ejecuciones:
            orden_en_revision = bool(ejec.orden and ejec.orden.estado == "REVISION_REQUERIDA")
            if ejec.requiere_revision_manual or orden_en_revision:
                if ejec.orden_id:
                    revision_ids.append(str(ejec.orden_id))

        # También incluir órdenes ya marcadas en REVISION_REQUERIDA aunque no tuvieran reserva_expira_en vencida
        pendientes_revision_bd = list(
            Orden.objects.filter(estado="REVISION_REQUERIDA").values_list("id", flat=True)
        )
        for oid in pendientes_revision_bd:
            s_oid = str(oid)
            if s_oid not in revision_ids:
                revision_ids.append(s_oid)

        self.stdout.write(
            self.style.SUCCESS(f"Conciliación completada. Órdenes procesadas: {len(ejecuciones)}")
        )
        self.stdout.write(f"Casos que requieren revisión manual: {len(revision_ids)}")
        if revision_ids:
            self.stdout.write("IDs revisión manual: " + ", ".join(revision_ids))

        for ejec in ejecuciones:
            detalle = (
                f"- Orden {ejec.orden_id}: resultado={ejec.resultado}, "
                f"intentos={ejec.intentos}, revision_manual={ejec.requiere_revision_manual}"
            )
            if ejec.ultimo_error:
                detalle += f", error={ejec.ultimo_error}"
            self.stdout.write(detalle)