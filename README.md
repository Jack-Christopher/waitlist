# Waitlist

Cola de un restaurante. El comensal se anota desde el QR, ve su puesto y dice si va o si se retira. El anfitrión llama, reordena la fila y mira el día en una pantalla.

## El comensal

Entra por el enlace del local, por ejemplo `/join/demo`. El formulario pide nombre, código de país, teléfono y cuántas personas son. El teléfono se guarda en formato internacional. Si ese número ya está en la cola de ese local, no entra otra vez. En otro local sí puede. Si canceló o no vino, puede anotarse de nuevo.

Al anotarse pasa a su turno, en `/t/` más un código que no es el teléfono. Si cierra y vuelve a abrir el formulario del mismo local mientras sigue en cola, regresa a ese turno.

Mientras espera ve su puesto. La página se actualiza sola: cada 20 segundos, o cada 5 si está entre los primeros. Puede decir «Ya no voy» desde que está en espera.

Cuando el anfitrión lo llama, el puesto pasa a 0 y tiene 10 minutos. Ahí aparecen «Voy en camino» y «Ya no voy». Si confirma, la pantalla se despide y lo esperan en la mesa. Si no responde a tiempo, pierde el turno. Confirmar antes de que lo llamen no está permitido.

## El anfitrión

Entra con correo y contraseña en `/login`. Ve la cola del día: quién fue llamado y todavía no confirma, quién espera y quién ya dijo que va en camino. En la espera arrastra las filas para cambiar el orden. Llama a la persona que elija, no solo a la primera. Si dos tablets llaman al mismo comensal a la vez, una llamada queda y la otra recibe un error.

El reporte, en `/host/report`, se puede ver en cualquier momento, no solo al cierre. Muestra cuántos se unieron, cuántos confirmaron que iban, cuántos se fueron sin sentarse, cuántos no vinieron al ser llamados y la espera media. El día es el del local. Se puede consultar otra fecha.

## Cómo verlo

```bash
cp .env.example .env
docker compose up --build
```

- App: http://localhost:8080
- Formulario del comensal: http://localhost:8080/join/demo
- Anfitrión: http://localhost:8080/login (`HOST_EMAIL` y `HOST_PASSWORD` en `.env`)

Sin Docker: el API con `uvicorn` en el puerto 8000 (`backend/`) y el front con `npm run dev` (`frontend/`). Vite manda `/api` a ese puerto.

Cambia `SECRET_KEY` y `HOST_PASSWORD` antes de usar esto fuera de tu máquina.

El aviso por WhatsApp y el correo del reporte no salen en esta versión. Las mismas acciones están en la página: el comensal confirma o cancela ahí, y el anfitrión lee el reporte ahí. El tiempo estimado de espera tampoco se muestra todavía.
