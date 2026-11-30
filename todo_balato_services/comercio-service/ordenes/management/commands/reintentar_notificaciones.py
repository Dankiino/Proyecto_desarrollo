"""Comando para reintentar notificaciones de correo pendientes o fallidas."""

from django.core.management.base import BaseCommand

from ordenes.notificaciones import reintentar_notificaciones


class Command(BaseCommand):
    help = "Reintenta el envío de correos de confirmación pendientes (o fallidos con --incluir-fallidas)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--incluir-fallidas",
            action="store_true",
            help="Reintenta también los avisos marcados como FALLIDO.",
        )

    def handle(self, *args, **options):
        r = reintentar_notificaciones(incluir_fallidas=options["incluir_fallidas"])
        self.stdout.write(
            f"Procesadas: {r['procesadas']} | Enviadas: {r['enviadas']} | "
            f"Pendientes: {r['pendientes']} | Fallidas: {r['fallidas']}"
        )
