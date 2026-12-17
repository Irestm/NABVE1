import type { components } from "./generated";

export type SchemaName = keyof components["schemas"];
export type Schema<Name extends SchemaName> = components["schemas"][Name];

export function jsonBody<Name extends SchemaName>(value: Schema<Name>): string {
  return JSON.stringify(value);
}
