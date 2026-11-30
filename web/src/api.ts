// Typed client for the Python API. Money arrives as decimal strings and stays strings
// until display: the browser never does arithmetic on money.

export type Tariff = {
  code: string;
  quality: "economy" | "premium";
  resolution: string;
  duration_s: number;
  audio: boolean;
  price_usd: string;
  reference_model: string;
};

export type AttemptStatus = "running" | "accepted" | "rejected" | "errored";

export type Attempt = {
  no: number;
  variant_id: string;
  model: string;
  cost_usd: string;
  status: AttemptStatus;
  video_url: string | null;
  note: string | null;
};

export type OrderStatus = "in_progress" | "accepted" | "failed";

export type Order = {
  id: string;
  customer: string;
  tariff_code: string;
  prompt: string;
  status: OrderStatus;
  price_usd: string;
  spending_cap_usd: string;
  spent_usd: string;
  amount_due_usd: string;
  margin_usd: string;
  video_url: string | null;
  attempts: Attempt[];
};

export type Config = { mode: "simulation" | "live"; auto_production: boolean };

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(response.status, body.detail ?? body.error ?? response.statusText);
  }
  return response.json() as Promise<T>;
}

export const api = {
  config: () => request<Config>("/api/config"),
  tariffs: () => request<Tariff[]>("/api/tariffs"),
  recentOrders: () => request<Order[]>("/api/orders?limit=10"),
  order: (id: string) => request<Order>(`/api/orders/${id}`),
  createOrder: (body: { customer: string; tariff_code: string; prompt: string }) =>
    request<Order>("/api/orders", { method: "POST", body: JSON.stringify(body) }),
};

export const usd = (value: string) => `$${Number(value).toFixed(2)}`;
