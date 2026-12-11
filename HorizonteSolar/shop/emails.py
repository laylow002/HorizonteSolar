import json
import urllib.error
import urllib.request
from django.conf import settings
from django.utils import timezone
from django.utils.html import escape


def enviar_correo_pedido(pedido):
    usuario = pedido.usuario
    fecha_local = timezone.localtime(pedido.fecha).strftime("%d/%m/%Y %H:%M")
    caduca_local = timezone.localtime(pedido.fecha_caducidad).strftime("%d/%m/%Y %H:%M")

    nombre = usuario.get_full_name() or "No indicado"
    correo_cliente = usuario.email or "No indicado"
    telefono_cliente = usuario.telefono or "No indicado"
    notas = pedido.notas or "Sin notas adicionales"
    total = pedido.calcular_total()

    lineas_texto = []
    filas_html = []

    for item in pedido.items.select_related("opcion_comprada__articulo__producto", "opcion_comprada__ubicacion").all():
        if item.opcion_comprada:
            producto = item.opcion_comprada.articulo.producto.nombre
            especificacion = item.opcion_comprada.articulo.especificacion
            estado = item.opcion_comprada.nombre_ubicacion
            lineas_texto.append(
                f"- {item.cantidad}x {producto} ({especificacion}) [{estado}] "
                f"| ${item.precio} c/u -> Subtotal: ${item.subtotal()}"
            )
            filas_html.append(
                f"<tr>"
                f"<td style='padding:8px;border-bottom:1px solid #eee;'>"
                f"<strong>{escape(producto)}</strong><br>"
                f"<small style='color:#666;'>{escape(especificacion)} · {escape(estado)}</small></td>"
                f"<td style='padding:8px;border-bottom:1px solid #eee;text-align:center;'>{item.cantidad}</td>"
                f"<td style='padding:8px;border-bottom:1px solid #eee;text-align:right;'>${item.precio}</td>"
                f"<td style='padding:8px;border-bottom:1px solid #eee;text-align:right;'><strong>${item.subtotal()}</strong></td>"
                f"</tr>"
            )
        else:
            lineas_texto.append(f"- {item.cantidad}x Producto eliminado -> Subtotal: ${item.subtotal()}")
            filas_html.append(
                f"<tr>"
                f"<td style='padding:8px;border-bottom:1px solid #eee;'>Producto eliminado</td>"
                f"<td style='padding:8px;border-bottom:1px solid #eee;text-align:center;'>{item.cantidad}</td>"
                f"<td style='padding:8px;border-bottom:1px solid #eee;text-align:right;'>${item.precio}</td>"
                f"<td style='padding:8px;border-bottom:1px solid #eee;text-align:right;'><strong>${item.subtotal()}</strong></td>"
                f"</tr>"
            )

    texto = (
        f"Nuevo pedido registrado en Horizonte Solar\n"
        f"==========================================\n\n"
        f"Pedido: #{pedido.id}\n"
        f"Fecha: {fecha_local}\n"
        f"Reserva válida hasta: {caduca_local}\n\n"
        f"DATOS DEL CLIENTE\n"
        f"Usuario: {usuario.username}\n"
        f"Nombre: {nombre}\n"
        f"Teléfono: {telefono_cliente}\n"
        f"Correo: {correo_cliente}\n"
        f"Notas: {notas}\n\n"
        f"CONTENIDO DE LA COMPRA\n"
        + "\n".join(lineas_texto)
        + f"\n\nTOTAL: ${total}\n"
    )

    html = f"""
    <div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;color:#222;">
        <h2 style="background:#2c3e50;color:#fff;padding:16px;margin:0;border-radius:6px 6px 0 0;">
            Nuevo Pedido #{pedido.id} - Horizonte Solar
        </h2>
        <div style="border:1px solid #ddd;border-top:0;padding:20px;border-radius:0 0 6px 6px;">
            <p style="margin-top:0;">
                <strong>Fecha:</strong> {fecha_local}<br>
                <strong>Reserva válida hasta:</strong> {caduca_local}
            </p>
            <h3 style="border-bottom:2px solid #eee;padding-bottom:6px;">Datos del cliente</h3>
            <p>
                <strong>Usuario:</strong> {escape(usuario.username)}<br>
                <strong>Nombre:</strong> {escape(nombre)}<br>
                <strong>Teléfono:</strong> {escape(telefono_cliente)}<br>
                <strong>Correo:</strong> {escape(correo_cliente)}<br>
                <strong>Notas:</strong> {escape(notas)}
            </p>
            <h3 style="border-bottom:2px solid #eee;padding-bottom:6px;">Contenido de la compra</h3>
            <table style="width:100%;border-collapse:collapse;font-size:14px;">
                <thead>
                    <tr style="background:#f8f9fa;">
                        <th style="padding:8px;text-align:left;">Artículo</th>
                        <th style="padding:8px;text-align:center;">Cant.</th>
                        <th style="padding:8px;text-align:right;">Precio</th>
                        <th style="padding:8px;text-align:right;">Subtotal</th>
                    </tr>
                </thead>
                <tbody>
                    {"".join(filas_html)}
                </tbody>
            </table>
            <p style="text-align:right;font-size:18px;margin-top:16px;">
                <strong>TOTAL: ${total}</strong>
            </p>
        </div>
    </div>
    """

    api_key = settings.RESEND_API_KEY
    if not api_key:
        print("\n[AVISO] RESEND_API_KEY no configurada. Correo impreso en consola:\n")
        print(texto)
        return

    payload = {
        "from": settings.RESEND_FROM_EMAIL,
        "to": [settings.PEDIDOS_EMAIL_DESTINO],
        "subject": f"Nuevo Pedido #{pedido.id} - Horizonte Solar",
        "text": texto,
        "html": html,
    }
    if usuario.email:
        payload["reply_to"] = usuario.email

    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "HorizonteSolar/1.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            response.read()
    except urllib.error.HTTPError as e:
        detalle = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Error de Resend ({e.code}): {detalle}") from e