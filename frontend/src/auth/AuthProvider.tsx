import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import * as SecureStore from 'expo-secure-store';
import { ApiError, getProfile, login, register as registerAccount, request } from '../api/client';
import { newStoredSession, parseStoredSession, type Profile, type Role, type StoredSession } from '../lib/contracts';

const STORAGE_KEY = 'localloop.session.v1';

export class AccountCreatedButLoginFailed extends Error {
  constructor() { super('Account created, but automatic login failed. Please log in with your new account.'); }
}
type SessionState =
  | { kind: 'loading' }
  | { kind: 'signedOut' }
  | { kind: 'signedIn'; profile: Profile; stored: StoredSession }
  | { kind: 'offline'; message: string };

type AuthContextValue = {
  state: SessionState;
  signIn(email: string, password: string): Promise<void>;
  signUp(fullName: string, email: string, password: string, role: Role): Promise<void>;
  signOut(): Promise<void>;
  updateFullName(name: string): Promise<void>;
  retry(): Promise<void>;
};
const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<SessionState>({ kind: 'loading' });

  const restore = useCallback(async () => {
    setState({ kind: 'loading' });
    try {
      const stored = parseStoredSession(await SecureStore.getItemAsync(STORAGE_KEY));
      if (!stored) {
        await SecureStore.deleteItemAsync(STORAGE_KEY);
        setState({ kind: 'signedOut' });
        return;
      }
      try {
        const profile = await getProfile(stored.token);
        setState({ kind: 'signedIn', profile, stored });
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          await SecureStore.deleteItemAsync(STORAGE_KEY);
          setState({ kind: 'signedOut' });
        } else {
          // Do not use an unverified cached role when the backend is unreachable.
          setState({ kind: 'offline', message: 'Could not verify your session. Check your connection and try again.' });
        }
      }
    } catch {
      setState({ kind: 'offline', message: 'Could not access secure session storage.' });
    }
  }, []);

  useEffect(() => { void restore(); }, [restore]);

  const signIn = useCallback(async (email: string, password: string) => {
    const token = await login(email, password);
    const profile = await getProfile(token.access_token);
    const stored = newStoredSession(token);
    await SecureStore.setItemAsync(STORAGE_KEY, JSON.stringify(stored));
    setState({ kind: 'signedIn', profile, stored });
  }, []);

  const signUp = useCallback(async (fullName: string, email: string, password: string, role: Role) => {
    // Account creation does not return a token. Perform a real login afterward.
    await registerAccount(fullName, email, password, role);
    try { await signIn(email, password); }
    catch { throw new AccountCreatedButLoginFailed(); }
  }, [signIn]);

  const signOut = useCallback(async () => {
    await SecureStore.deleteItemAsync(STORAGE_KEY);
    setState({ kind: 'signedOut' });
  }, []);

  const updateFullName = useCallback(async (name: string) => {
    if (state.kind !== 'signedIn') throw new Error('Please sign in again.');
    const profile = await request<Profile>('/api/users/me', {
      method: 'PATCH', token: state.stored.token, body: { full_name: name.trim() },
    });
    setState(current => current.kind === 'signedIn' ? { ...current, profile } : current);
  }, [state]);
  const value = useMemo(() => ({ state, signIn, signUp, signOut, updateFullName, retry: restore }),
    [state, signIn, signUp, signOut, updateFullName, restore]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside AuthProvider');
  return value;
}
