/** Runtime validation of data crossing the HTTP/storage boundary. No JWT decoding. */
export type Role = 'participant' | 'organizer';
export type Profile = { id: string; email: string; full_name: string | null; role: Role };
export type TokenResponse = { access_token: string; token_type: 'bearer'; expires_in: number };
export type StoredSession = { token: string; expiresAt: number };

export function isRole(role: unknown): role is Role {
  return role === 'participant' || role === 'organizer';
}

function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    throw new Error('Unexpected server response');
  }
  return value as Record<string, unknown>;
}

export function parseToken(value: unknown): TokenResponse {
  const data = record(value);
  if (typeof data.access_token !== 'string' || !data.access_token ||
      data.token_type !== 'bearer' || typeof data.expires_in !== 'number' ||
      !Number.isFinite(data.expires_in) || data.expires_in <= 0) {
    throw new Error('Unexpected authentication response');
  }
  return { access_token: data.access_token, token_type: 'bearer', expires_in: data.expires_in };
}

export function parseProfile(value: unknown): Profile {
  const data = record(value);
  if (typeof data.id !== 'string' || !data.id ||
      typeof data.email !== 'string' || !data.email ||
      !(data.full_name === null || typeof data.full_name === 'string') ||
      !isRole(data.role)) {
    throw new Error('Unexpected account profile response');
  }
  return { id: data.id, email: data.email, full_name: data.full_name, role: data.role };
}

export function parseStoredSession(value: string | null, now = Date.now()): StoredSession | null {
  if (!value) return null;
  try {
    const data = record(JSON.parse(value));
    if (typeof data.token !== 'string' || !data.token ||
        typeof data.expiresAt !== 'number' || !Number.isFinite(data.expiresAt) ||
        data.expiresAt <= now) return null;
    return { token: data.token, expiresAt: data.expiresAt };
  } catch {
    return null;
  }
}

export function newStoredSession(response: TokenResponse, now = Date.now()): StoredSession {
  return { token: response.access_token, expiresAt: now + Math.max(1, response.expires_in - 30) * 1000 };
}

export function registrationError(fullName: string, email: string, password: string): string | null {
  if (!fullName.trim()) return 'Please enter your full name.';
  if (fullName.trim().length > 120) return 'Full name must be at most 120 characters.';
  if (!/^\S+@\S+\.\S+$/.test(email.trim())) return 'Enter a valid email address.';
  if (password.length < 12 || password.length > 128) return 'Password must be 12–128 characters.';
  return null;
}

export function signInError(email: string, password: string): string | null {
  if (!/^\S+@\S+\.\S+$/.test(email.trim())) return 'Enter a valid email address.';
  if (!password) return 'Enter your password.';
  return null;
}

export function destination(role: Role): '/participant-home' | '/organizer-home' {
  return role === 'organizer' ? '/organizer-home' : '/participant-home';
}

/** The session object stays identical across profile edits, but changes on login/restore. */
export type RouteSession =
  | { kind: 'loading' | 'signedOut' | 'offline' }
  | { kind: 'signedIn'; profile: Pick<Profile, 'role'>; stored: StoredSession };

export function sessionIdentity(state: RouteSession): StoredSession | RouteSession['kind'] {
  return state.kind === 'signedIn' ? state.stored : state.kind;
}

/** Explicit allowlist: new routes are inaccessible until assigned an access policy. */
const routeAccess: Readonly<Record<string, 'entry' | 'guest' | 'member' | Role>> = {
  'index': 'entry',
  'login': 'guest',
  'register': 'guest',
  'account-settings': 'member',
  'participant-home': 'participant',
  'explore': 'participant',
  'event/[id]': 'participant',
  'registration/[id]': 'participant',
  'registration-result': 'participant',
  'my-events': 'participant',
  'participation/[id]': 'participant',
  'cancel-registration/[id]': 'participant',
  'reconfirmation/[id]': 'participant',
  'participant-profile': 'participant',
  'participant-notifications': 'participant',
  'organizer-home': 'organizer',
  'organizer-events': 'organizer',
  'organizer-insights': 'organizer',
  'organizer-profile': 'organizer',
  'organizer-event/new': 'organizer',
  'organizer-event/[id]': 'organizer',
  'organizer-event/edit/[id]': 'organizer',
  'organizer-event/edit-published/[id]': 'organizer',
  'organizer-event/participants/[id]': 'organizer',
  'organizer-event/reconfirmation/[id]': 'organizer',
  'organizer-event/checkin/[id]': 'organizer',
  'organizer-event/audience/[id]': 'organizer',
  'organizer-event/evidence/[id]': 'organizer',
};

export function sessionRouteAllowed(name: string, state: RouteSession): boolean {
  if (!Object.hasOwn(routeAccess, name)) return false;
  const access = routeAccess[name];
  if (access === 'entry') return true;
  if (access === 'guest') return state.kind === 'signedOut';
  if (state.kind !== 'signedIn') return false;
  return access === 'member' || access === state.profile.role;
}
