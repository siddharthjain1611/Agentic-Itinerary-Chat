// src/hooks/useSession.js

import { useState, useEffect, useCallback } from 'react';

const SESSION_KEY = 'itinerary_session_id';

export function useSession() {
  const [sessionId, setSessionId] = useState(null);

  // Load session from localStorage on mount
  useEffect(() => {
    const stored = localStorage.getItem(SESSION_KEY);
    if (stored) {
      setSessionId(stored);
    }
  }, []);

  // Save session to localStorage when it changes
  const saveSession = useCallback((newSessionId) => {
    setSessionId(newSessionId);
    if (newSessionId) {
      localStorage.setItem(SESSION_KEY, newSessionId);
    }
  }, []);

  // Clear session (for "New Trip" button)
  const clearSession = useCallback(() => {
    setSessionId(null);
    localStorage.removeItem(SESSION_KEY);
  }, []);

  return {
    sessionId,
    saveSession,
    clearSession,
  };
}