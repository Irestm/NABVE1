export type CspDirectives = Readonly<Record<string, readonly string[]>>;

export const ELECTRON_BACKEND_ORIGIN: string = "http://127.0.0.1:8756";
export const ELECTRON_BACKEND_WS_ORIGIN: string = "ws://127.0.0.1:8756";
export const TMDB_IMAGE_ORIGIN: string = "https://image.tmdb.org";

export const PRODUCTION_CSP_DIRECTIVES: CspDirectives = {
  "default-src": ["'self'", "file:"],
  "script-src": ["'self'", "file:"],
  "style-src": ["'self'", "file:", "'unsafe-inline'"],
  "font-src": ["'self'", "file:", "data:"],
  "img-src": ["'self'", "file:", "data:", "blob:", ELECTRON_BACKEND_ORIGIN, TMDB_IMAGE_ORIGIN],
  "media-src": ["'self'", "file:", "data:", "blob:", ELECTRON_BACKEND_ORIGIN],
  "connect-src": ["'self'", "data:", "blob:", ELECTRON_BACKEND_ORIGIN, ELECTRON_BACKEND_WS_ORIGIN],
  "worker-src": ["'self'", "blob:"],
  "object-src": ["'none'"],
  "frame-src": ["'none'"],
  "base-uri": ["'self'"],
  "form-action": ["'self'"],
};

export function serializeContentSecurityPolicy(directives: CspDirectives): string {
  return Object.entries(directives)
    .map(([name, sources]: [string, readonly string[]]) => `${name} ${sources.join(" ")}`)
    .join("; ");
}

export const PRODUCTION_CONTENT_SECURITY_POLICY: string = serializeContentSecurityPolicy(PRODUCTION_CSP_DIRECTIVES);
