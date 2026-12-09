export interface ApiClient {
  get(path: string, params?: Record<string, string | number | boolean>): Promise<unknown>;
  post(path: string, body: Record<string, unknown>): Promise<unknown>;
  delete(path: string): Promise<unknown>;
}
