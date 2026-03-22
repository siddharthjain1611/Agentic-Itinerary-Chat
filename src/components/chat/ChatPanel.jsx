// src/components/chat/ChatPanel.jsx

import { useRef, useEffect } from 'react';
import { MessageBubble } from './MessageBubble';
import { ChatInput } from './ChatInput';
import { TypingIndicator } from './TypingIndicator';
import { SuggestionChips } from './SuggestionChips';

export function ChatPanel({ messages, isLoading, onSendMessage, onViewItinerary }) {
  const messagesEndRef = useRef(null);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const hasMessages = messages.length > 0;

  return (
    <div className="flex flex-col h-full bg-slate-900">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800">
        <h1 className="text-xl font-semibold text-slate-100 flex items-center gap-2">
          <span className="text-2xl">✈️</span>
          Itinerary AI
        </h1>
      </div>

      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
        {!hasMessages && !isLoading && (
          <SuggestionChips onSelect={onSendMessage} />
        )}
        
        {messages.map((message, index) => (
          <MessageBubble
            key={index}
            message={message}
            onViewItinerary={onViewItinerary}
          />
        ))}
        
        {isLoading && (
          <div className="flex justify-start">
            <TypingIndicator />
          </div>
        )}
        
        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <ChatInput onSend={onSendMessage} isLoading={isLoading} disabled={false} />
    </div>
  );
}