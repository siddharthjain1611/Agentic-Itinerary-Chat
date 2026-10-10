import { ChatPanel } from "@/components/ChatPanel";

/**
 * Layout only.
 *
 * ChatPanel owns the conversation *and* the itinerary state, and renders the
 * itinerary column itself. Index deliberately does not hold a second copy:
 * doing so previously rendered the plan twice (once here, once inside
 * ChatPanel) because both panels read from separate state.
 */
const Index = () => {
  return (
    <div className="h-screen w-full bg-background">
      <ChatPanel />
    </div>
  );
};

export default Index;