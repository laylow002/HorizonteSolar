def carrito_contador(request):
    carrito = request.session.get("carrito", {})
    total_items = sum(carrito.values())
    return {"carrito_total_items": total_items}