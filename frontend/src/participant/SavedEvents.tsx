import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import * as SecureStore from 'expo-secure-store';
import { useAuth } from '../auth/AuthProvider';

type SavedValue = { ids: number[]; toggle(id: number): Promise<void>; has(id: number): boolean };
const SavedContext = createContext<SavedValue | null>(null);
export function SavedEventsProvider({ children }: { children: React.ReactNode }) {
  const { state } = useAuth();
  const userId = state.kind === 'signedIn' && state.profile.role === 'participant' ? state.profile.id : null;
  const key = userId ? `localloop.saved.v1.${userId}` : null;
  const [ids, setIds] = useState<number[]>([]);
  useEffect(() => {
    let current = true;
    setIds([]);
    if (key) void SecureStore.getItemAsync(key).then(raw => {
      if (!current || !raw) return;
      try {
        const value: unknown = JSON.parse(raw);
        if (Array.isArray(value)) setIds(value.filter(v => Number.isSafeInteger(v) && v > 0).slice(0, 50));
      } catch { /* Ignore invalid saved IDs. */ }
    }).catch(() => { /* OS secure store may not be available in every environment. */ });
    return () => { current = false; };
  }, [key]);
  const toggle = useCallback(async (id: number) => {
    if (!key) return;
    const next = ids.includes(id) ? ids.filter(v => v !== id) : [id, ...ids].slice(0, 50);
    // Update only after persistence succeeds, so the heart always reflects stored state.
    await SecureStore.setItemAsync(key, JSON.stringify(next));
    setIds(next);
  }, [ids, key]);
  const value = useMemo(() => ({ ids, has: (id: number) => ids.includes(id), toggle }), [ids, toggle]);
  return <SavedContext.Provider value={value}>{children}</SavedContext.Provider>;
}
export function useSavedEvents(): SavedValue {
  const value = useContext(SavedContext);
  if (!value) throw new Error('SavedEventsProvider missing');
  return value;
}
