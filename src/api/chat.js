// src/api/chat.js

const API_BASE = import.meta.env.VITE_API_BASE_URL?.toString() || 'http://localhost:8000';

/**
 * Sends a message to the itinerary chat API
 * @param {string} sessionId - The session ID (or null for new session)
 * @param {string} message - The user's message
 * @returns {Promise<{session_id: string, reply: string}>}
 */
export async function sendChatMessage(sessionId, message) {
  const response = await fetch(`${API_BASE}/itinerary-chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      session_id: sessionId,
      message: message,
    }),
  });

  if (!response.ok) {
    let errorMessage = `Server error (${response.status})`;
    try {
      const errorData = await response.json();
      errorMessage = errorData.detail || errorMessage;
    } catch {
      const text = await response.text();
      errorMessage = text.slice(0, 200) || errorMessage;
    }
    throw new Error(errorMessage);
  }

  return response.json();
}

/**
 * Checks if the backend is healthy
 * @returns {Promise<boolean>}
 */
export async function checkHealth() {
  try {
    const response = await fetch(`${API_BASE}/health`);
    return response.ok;
  } catch {
    return false;
  }
}