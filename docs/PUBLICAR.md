# Publicar ENID (versión real)

## Costos recomendados (diciembre 2026)

| Qué | Dónde | Costo |
|---|---|---|
| Web (Flask) | Render, instancia de 512 MB | US$ 7/mes |
| Base de datos | Render Postgres de 256 MB | US$ 6/mes (+ US$ 0,30 por GB) |
| Dominio `entrenadoresconidentidad.com.ar` | NIC Argentina | $ 8.500 por año |
| Mail | Gmail de ENID (entrenadoresconidentidad@gmail.com) | gratis |

Total: unos **US$ 13 por mes + $ 8.500 por año**.

Por qué Render: ya está armado (`render.yaml`), no hay que mantener un servidor, el
certificado https es automático y Mercado Pago llega sin ngrok. Lo gratis de Render
no sirve para vender: la web se duerme y la base gratis se borra a los 30 días.

Alternativa más barata (US$ 6/mes): un VPS de DigitalOcean con Docker + Caddy
(`docs/ONLINE.md`). Cuesta la mitad, pero las actualizaciones, copias de seguridad
y caídas pasan a ser trabajo nuestro.

## Pasos

1. **Dominio**: en nic.ar, con la clave fiscal de Leonardo (nivel 2), registrar
   `entrenadoresconidentidad.com.ar`.
2. **Render**: en el servicio, pasar la web y la base a los planes pagos; sacar `DEMO=1`.
3. **Variables** (las carga Mateo en Render, nunca por chat): `MP_ACCESS_TOKEN`,
   `MP_WEBHOOK_SECRET` **de producción** de la cuenta de Leonardo,
   `PUBLIC_URL=https://entrenadoresconidentidad.com.ar`, `MAIL_SERVER`, `MAIL_USERNAME` y `MAIL_PASSWORD` (contraseña de aplicación de Gmail).
4. En Render → Shell: `flask programa cargar` (8 módulos, temario, fechas, packs y
   datos legales). Se puede repetir sin miedo: no borra nada ni pisa precios.
5. Conectar el dominio en Render (Settings → Custom Domains) y en NIC (DNS).
6. Panel → «¿Lista para abrir?» todo en verde, y una compra real chica para probar.
