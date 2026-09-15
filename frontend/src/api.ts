export type Ticket = {
  token: string;
  display_name: string;
  party_size: number;
  status: string;
  position: number | null;
  eta_minutes: number | null;
  can_cancel: boolean;
  can_confirm: boolean;
  restaurant_slug?: string | null;
};

export type HostTicket = {
  id: number;
  display_name: string;
  phone_e164: string;
  party_size: number;
  status: string;
  position: number | null;
  joined_at: string;
  called_at: string | null;
};

export type HostQueue = {
  called: HostTicket[];
  waiting: HostTicket[];
  on_the_way: HostTicket[];
};

export type Report = {
  date: string;
  joined: number;
  seated: number;
  left_without_sitting: number;
  no_shows: number;
  avg_wait_minutes: number | null;
};

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

const DETAIL_MESSAGES: Record<string, string> = {
  invalid_credentials: "Correo o contraseña incorrectos.",
  not_authenticated: "Inicia sesión para continuar.",
  invalid_token: "La sesión expiró. Vuelve a entrar.",
  phone_already_in_queue:
    "Ese teléfono ya está en la cola. No puedes usarlo de nuevo hasta que salga. Si ya te anotaste, vuelve a abrir el enlace de tu turno.",
  phone_without_whatsapp: "Ese número no tiene WhatsApp vinculado.",
  too_many_join_attempts: "Demasiados registros desde este dispositivo o red. Prueba más tarde.",
  too_many_login_attempts: "Demasiados intentos de inicio de sesión. Espera un momento.",
  invalid_phone: "Revisa el código de país y el número.",
  invalid_transition: "Esa acción ya no está disponible.",
  ticket_not_found: "No encontramos tu turno.",
  restaurant_not_found: "Este restaurante no existe.",
};

export const ACTIVE_GUEST_STATUSES = new Set(["waiting", "called", "on_the_way"]);

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    return DETAIL_MESSAGES[err.detail] ?? err.detail;
  }
  return "No se pudo completar la operación.";
}

function getToken(): string | null {
  return sessionStorage.getItem("host_token");
}

export function setToken(token: string | null): void {
  if (token) sessionStorage.setItem("host_token", token);
  else sessionStorage.removeItem("host_token");
}

export function getDeviceId(): string {
  const key = "waitlist_device_id";
  let id = localStorage.getItem(key);
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem(key, id);
  }
  return id;
}

export function guestTokenKey(slug: string): string {
  return `waitlist_guest_${slug}`;
}

export function saveGuestToken(slug: string, token: string): void {
  localStorage.setItem(guestTokenKey(slug), token);
}

export function getGuestToken(slug: string): string | null {
  return localStorage.getItem(guestTokenKey(slug));
}

export function clearGuestToken(slug: string): void {
  localStorage.removeItem(guestTokenKey(slug));
}

export function guestPollMs(ticket: Ticket | null): number {
  if (!ticket) return 20_000;
  const position = ticket.position;
  if (position !== null && position < 5) return 5_000;
  return 20_000;
}

async function request<T>(path: string, init: RequestInit = {}, auth = false): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (auth) {
    const token = getToken();
    if (token) headers.set("Authorization", `Bearer ${token}`);
  }
  const response = await fetch(path, { ...init, headers });
  if (!response.ok) {
    let detail = "request_failed";
    try {
      const body = (await response.json()) as { detail?: string };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* ignore non-json */
    }
    throw new ApiError(response.status, detail);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  restaurant: (slug: string) => request<{ slug: string; name: string }>(`/api/v1/restaurants/${slug}`),
  join: (slug: string, body: object) =>
    request<Ticket>(`/api/v1/restaurants/${slug}/tickets`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  ticket: (token: string) => request<Ticket>(`/api/v1/tickets/${token}`),
  cancel: (token: string) =>
    request<Ticket>(`/api/v1/tickets/${token}/cancel`, { method: "POST" }),
  confirm: (token: string) =>
    request<Ticket>(`/api/v1/tickets/${token}/confirm`, { method: "POST" }),
  login: (email: string, password: string) =>
    request<{ access_token: string }>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<{ restaurant_name: string }>("/api/v1/auth/me", {}, true),
  queue: () => request<HostQueue>("/api/v1/host/queue", {}, true),
  reorder: (waitingIds: number[]) =>
    request("/api/v1/host/queue/order", {
      method: "PUT",
      body: JSON.stringify({ waiting_ids: waitingIds }),
    }, true),
  call: (id: number) => request(`/api/v1/host/tickets/${id}/call`, { method: "POST" }, true),
  report: (day?: string) =>
    request<Report>(day ? `/api/v1/host/reports?day=${day}` : "/api/v1/host/reports", {}, true),
};
