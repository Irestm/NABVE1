import { requestJson } from "./client";
import { jsonBody } from "./schema";
import type { Schema } from "./schema";

export type ClaudeConnection = ProvidersOverview["claude_connection"];
export type ChainKind = "default" | "complex";
export type ProviderHealthStatus = ProviderHealth["status"];
export type ProviderInfo = Schema<"ProviderInfo">;

export type ProvidersOverview = Omit<Schema<"ProvidersOverview">, "chains"> & {
  chains: Record<ChainKind, string[]>;
};

export type ProviderHealth = Schema<"ProviderHealthModel">;
export type ProvidersConfigUpdate = Schema<"ProvidersConfigUpdate">;

export function getProviders(): Promise<ProvidersOverview> {
  return requestJson<ProvidersOverview>("/api/providers");
}

export function getProvidersHealth(): Promise<ProviderHealth[]> {
  return requestJson<ProviderHealth[]>("/api/providers/health");
}

export function updateProvidersConfig(update: ProvidersConfigUpdate): Promise<ProvidersOverview> {
  return requestJson<ProvidersOverview>("/api/providers/config", {
    method: "PUT",
    body: jsonBody<"ProvidersConfigUpdate">(update),
  });
}

export function saveProviderKey(name: string, apiKey: string): Promise<ProvidersOverview> {
  return requestJson<ProvidersOverview>(`/api/providers/${encodeURIComponent(name)}/key`, {
    method: "POST",
    body: jsonBody<"ProviderKeyRequest">({ api_key: apiKey }),
  });
}

export function deleteProviderKey(name: string): Promise<ProvidersOverview> {
  return requestJson<ProvidersOverview>(`/api/providers/${encodeURIComponent(name)}/key`, { method: "DELETE" });
}
