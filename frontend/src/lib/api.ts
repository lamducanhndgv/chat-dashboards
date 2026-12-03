export type Dashboard = {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
};

export type Widget = {
  id: string;
  title: string;
  description: string;
  position: number;
  operations: unknown[];
};

const base = () => process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request(path: string, init?: RequestInit): Promise<Response> {
  const res = await fetch(`${base()}${path}`, init);
  if (!res.ok) throw new ApiError(res.status, `${init?.method ?? "GET"} ${path} failed: ${res.status}`);
  return res;
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  return (await request(path, init)).json() as Promise<T>;
}

const jsonInit = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const listDashboards = () => json<Dashboard[]>("/api/dashboards");
export const createDashboard = (title?: string) =>
  json<Dashboard>("/api/dashboards", jsonInit("POST", title === undefined ? {} : { title }));
export const getDashboard = (id: string) => json<Dashboard>(`/api/dashboards/${id}`);
export const renameDashboard = (id: string, title: string) =>
  json<Dashboard>(`/api/dashboards/${id}`, jsonInit("PATCH", { title }));
export const deleteDashboard = async (id: string): Promise<void> => {
  await request(`/api/dashboards/${id}`, { method: "DELETE" });
};
export const listWidgets = (dashboardId: string) =>
  json<Widget[]>(`/api/dashboards/${dashboardId}/widgets`);
