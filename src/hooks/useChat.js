// src/hooks/useChat.js

import { useState, useCallback } from 'react';
import { sendChatMessage } from '@/api/chat';
import { parseReply, normalizeItinerary } from '@/utils/parseReply';

export function useChat(sessionId, saveSession) {
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [latestItinerary, setLatestItinerary] = useState(null);

  const sendMessage = useCallback(async (text) => {
    if (!text.trim() || isLoading) return;

    const userMessage = { role: 'user', content: text.trim() };
    
    // Optimistically append user message
    setMessages(prev => [...prev, userMessage]);
    setError(null);
    setIsLoading(true);

    try {
      const response = await sendChatMessage(sessionId, text.trim());
      
      // Save/update session ID
      if (response.session_id && response.session_id !== sessionId) {
        saveSession(response.session_id);
      }

      // Parse the reply
      const parsed = parseReply(response.reply);
      
      // Create assistant message
      const assistantMessage = {
        role: 'assistant',
        content: parsed.type === 'text' ? parsed.content : JSON.stringify(parsed.data),
        parsed: parsed,
      };

      // Append assistant message
      setMessages(prev => [...prev, assistantMessage]);

      // Update latest itinerary if it's an itinerary response
      if (parsed.type === 'itinerary' && parsed.data) {
        const normalized = normalizeItinerary(parsed.data);
        setLatestItinerary(normalized);
      }
    } catch (err) {
      setError(err.message || 'An error occurred');
    } finally {
      setIsLoading(false);
    }
  }, [sessionId, saveSession, isLoading]);

  const resetSession = useCallback(() => {
    setMessages([]);
    setLatestItinerary(null);
    setError(null);
    setIsLoading(false);
  }, []);

  return {
    messages,
    isLoading,
    error,
    sendMessage,
    resetSession,
    latestItinerary,
  };
}