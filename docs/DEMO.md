# Versión de prueba para compartir con colegas

Una copia de ENID con contenido de ejemplo, para mostrarla y juntar opiniones. No cobra de verdad
y Google no la indexa.

## Qué trae
- Cartel amarillo «Versión de prueba» con el usuario del alumno de prueba (`alumno@demo.enid` / `demo1234`).
- 8 módulos en vivo de ejemplo ($100.000 c/u) con temario, ficha y una muestra gratis de 15 páginas en PDF.
- 3 cápsulas pregrabadas, el programa completo ($500.000) y dos bimestres ($300.000).
- Los libros de Leonardo Felicia con sus tapas.
- Formulario «Dejanos tu opinión»; las respuestas se ven en el panel, en «Opiniones».

Todo se edita o borra desde el panel. `flask demo cargar` no pisa nada si el contenido ya está.

## Publicarla en Render (gratis)
1. Creá una cuenta en https://render.com con tu GitHub.
2. **New → Blueprint** y elegí el repo `ENID---Pagos`. Render lee `render.yaml`.
3. Te pide estos valores (no van en el código):
   - `ADMIN_EMAIL` y `ADMIN_PASSWORD` (mínimo 8 caracteres): tu usuario de administrador.
   - `MP_ACCESS_TOKEN` y `MP_WEBHOOK_SECRET`: las credenciales **de prueba** de Mercado Pago.
     Podés dejarlas vacías: la web anda igual y al tocar «Inscribirme» avisa que los pagos no están configurados.
4. **Apply**. En unos minutos te da una dirección `https://enid-demo.onrender.com` (o parecida) para compartir.

## A tener en cuenta
- El plan gratis se duerme tras 15 minutos sin visitas: la primera visita tarda ~1 minuto en despertar.
- La base de datos gratis de Render vence a los 30 días. Para algo más largo, pasala a un plan pago.
- Para la versión real: sacá `DEMO` y seguí `docs/ONLINE.md`.
