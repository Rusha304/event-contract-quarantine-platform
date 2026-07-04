import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000",
});

export async function getJson<T>(path: string): Promise<T> {
  const response = await api.get<T>(path);
  return response.data;
}

export async function postJson<T>(path: string, payload?: unknown): Promise<T> {
  const response = await api.post<T>(path, payload);
  return response.data;
}

export { api };
