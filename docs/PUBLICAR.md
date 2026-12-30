# Publicar ENID (versión real)

## Costos (diciembre 2026)

| Qué | Dónde | Costo |
|---|---|---|
| Web (Flask), siempre prendida | Render `0.5c-512mb` | US$ 7/mes |
| Base de datos | Render Postgres `0.1c-256mb`, 1 GB | US$ 6 + 0,30/mes |
| Dominio `enid.com.ar` | NIC Argentina | $ 8.500 por año |
| Envío de mails | Resend, desde `avisos@enid.com.ar` | gratis (100 por día) |
| Casilla para leer y responder | Gmail de ENID | gratis |
| Recordatorios de clase | cron-job.org | gratis |

Total: unos **US$ 13,30 por mes + $ 8.500 por año**. Ojo: si no se aclara el disco, Render le pone
15 GB a la base (US$ 4,50 más por mes); `render-produccion.yaml` ya lo deja en 1 GB.

Lo gratis de Render no sirve para vender: la web se duerme y la base gratis se borra a los 30 días.
Vercel tampoco conviene: es para sitios JavaScript; ENID es Flask y necesita estar siempre corriendo.

## Antes de empezar (lo hacen Mateo y Leonardo)

1. **Dominio:** en nic.ar, con la clave fiscal de Leonardo (nivel 2), registrar `enid.com.ar`.
2. **Mails:** crear una cuenta gratis en resend.com, agregar el dominio `enid.com.ar` y cargar en Cloudflare
   los registros que pide. Crear una *API key* con permiso «Sending access» y pegarla en Render como
   `MAIL_PASSWORD`. Los mails salen de `avisos@enid.com.ar` y las respuestas llegan al Gmail de ENID.
   Con más de 100 mails por día hace falta otro plan o servicio. Más detalle en `docs/MAILS.md`.
3. **Mercado Pago:** en la aplicación de Checkout Pro de Leonardo, copiar el *Access Token* **de producción**
   y crear el webhook (ver `docs/ONLINE.md`) para tener la clave secreta.

Ninguno de estos datos se manda por chat: se pegan directo en Render.

## Crear la web

1. En Render: **New → Blueprint**, elegir el repo y en **Blueprint Path** poner `render-produccion.yaml`.
   Es una web y una base nuevas, aparte de la demo.
2. Render pide los secretos: `ADMIN_EMAIL` y `ADMIN_PASSWORD` (el usuario administrador), `MP_ACCESS_TOKEN`,
   `MP_WEBHOOK_SECRET` y `MAIL_PASSWORD`.
3. Al arrancar, la web crea las tablas, carga el programa 2027 (`flask programa cargar`: módulos,
   temario, fechas, packs con libro y datos legales) y el administrador. Se puede repetir sin miedo.
4. **Dominio:** NIC solo delega. Los registros se cargan en un DNS gratuito como Cloudflare: CNAME de `@`
   y de `www` a `enid.onrender.com`, en modo «DNS only». En NIC se delega a los dos servidores que da Cloudflare. La
   dirección de la web es `PUBLIC_URL`, en `render-produccion.yaml` (Render pisa lo que se escriba a mano), y el webhook
   de Mercado Pago es `https://enid.com.ar/webhooks/mercadopago`. `enid.onrender.com` sigue abriendo la misma web.
5. **Recordatorios de clase:** en cron-job.org (gratis), una tarea cada 10 minutos que haga
   `POST https://enid.com.ar/tareas/recordatorios` con la cabecera
   `Authorization: Bearer <CRON_TOKEN>` (el valor está en las variables de la web en Render).
6. Panel → **«¿Lista para abrir?»** todo en verde, `flask probar-mail` desde la Shell de Render, y una
   compra real chica (después se devuelve desde Mercado Pago).

## Libros de regalo

Los cuatrimestres traen un libro de regalo en PDF. Se sube en **Administración → Packs → Editar**
(campo «PDF del libro»). Quien compra el pack lo lee desde «Mis inscripciones», con el mismo visor que los
PDF de las clases: marca de agua con el escudo y sin descarga. El regalo no vence.
