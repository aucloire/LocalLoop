import { parseProfile, parseToken, type Profile, type Role, type TokenResponse } from '../lib/contracts.ts';

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly retryAfter: number | null;
  constructor(status: number, code: string, message: string, retryAfter: number | null = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.retryAfter = retryAfter;
  }
}

export function apiBaseUrl(): string {
  const value = process.env.EXPO_PUBLIC_API_URL?.trim().replace(/\/+$/, '');
  if (!value || !/^https?:\/\/[^/]+/i.test(value)) {
    throw new Error('Set EXPO_PUBLIC_API_URL in frontend/.env before starting Expo.');
  }
  return value;
}

export async function request<T>(path: string, options: {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  body?: unknown;
  token?: string;
  timeoutMs?: number;
  baseUrl?: string;
} = {}, fetchImpl: typeof fetch = fetch): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), options.timeoutMs ?? 10000);
  try {
    const response = await fetchImpl(`${options.baseUrl ?? apiBaseUrl()}${path}`, {
      method: options.method ?? 'GET',
      headers: {
        'Accept': 'application/json',
        ...(options.body === undefined ? {} : { 'Content-Type': 'application/json' }),
        ...(options.token ? { Authorization: `Bearer ${options.token}` } : {}),
      },
      ...(options.body === undefined ? {} : { body: JSON.stringify(options.body) }),
      signal: controller.signal,
    });
    let result: unknown;
    try { result = await response.json(); } catch { result = null; }
    if (!response.ok) {
      const error = result && typeof result === 'object' && !Array.isArray(result)
        ? result as { code?: unknown; message?: unknown } : {};
      const retry = response.headers.get('Retry-After');
      const retryAfter = retry && /^\d+$/.test(retry) ? Number(retry) : null;
      throw new ApiError(response.status,
        typeof error.code === 'string' ? error.code : 'API_ERROR',
        typeof error.message === 'string' ? error.message : 'The server could not complete your request.',
        retryAfter);
    }
    return result as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (controller.signal.aborted) throw new ApiError(0, 'TIMEOUT', 'Connection timed out. Please try again.');
    if (error instanceof Error && error.message.startsWith('Set EXPO_PUBLIC_API_URL')) throw error;
    throw new ApiError(0, 'NETWORK', 'Cannot reach LocalLoop. Check the API URL and your connection.');
  } finally {
    clearTimeout(timeout);
  }
}

export async function login(email: string, password: string): Promise<TokenResponse> {
  return parseToken(await request('/api/auth/login', {
    method: 'POST', body: { email: email.trim(), password },
  }));
}

export async function register(fullName: string, email: string, password: string, role: Role): Promise<void> {
  await request('/api/auth/register', {
    method: 'POST', body: { full_name: fullName.trim(), email: email.trim(), password, role },
  });
}

export async function getProfile(token: string): Promise<Profile> {
  return parseProfile(await request('/api/users/me', { token }));
}

export function userFacingError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'Invalid email or password, or your session has expired.';
    if (error.status === 409) return 'An account with this email already exists.';
    if (error.status === 422) return 'Please review your form fields.';
    if (error.status === 429) return `Too many requests. Try again${error.retryAfter ? ` in ${error.retryAfter} seconds` : ' later'}.`;
    if (error.status === 503) return 'The authentication service is temporarily unavailable.';
    return error.message;
  }
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.';
}
