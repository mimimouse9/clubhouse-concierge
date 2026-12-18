import { useEffect, useRef, useState } from "react";
import { Loader2, Send, X } from "lucide-react";
import type { ChatMessage } from "../types";

interface ChatDrawerProps {
  open: boolean;
  courseName: string;
  messages: ChatMessage[];
  sending: boolean;
  onClose: () => void;
  onSend: (text: string) => void;
  onConfirmTool: (confirmationId: string, approved: boolean) => void;
}

export function ChatDrawer({
  open,
  courseName,
  messages,
  sending,
  onClose,
  onSend,
  onConfirmTool,
}: ChatDrawerProps) {
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (open) endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [open, messages, sending]);

  if (!open) return null;

  return (
    <>
      <div className="drawer-backdrop" onClick={onClose} />
      <aside className="drawer" aria-label="Concierge chat">
        <div className="drawer-head">
          <div>
            <h2>Ask the Concierge</h2>
            <div className="section-sub">
              {courseName ? `Context: ${courseName}` : "General golf travel planning"}
            </div>
          </div>
          <button
            id="btn-close-chat"
            type="button"
            className="btn btn-ghost btn-icon"
            onClick={onClose}
            aria-label="Close chat"
          >
            <X size={18} />
          </button>
        </div>

        <div className="drawer-body">
          {messages.length === 0 && (
            <div className="chat-bubble assistant">
              {courseName
                ? `Ask me anything about ${courseName} — dress code, caddies, rental clubs, nearby dining, packing advice, or ask me to hold a tee time on your calendar.`
                : "Ask me about any golf course, or prepare a full dossier first for instant context-aware Q&A."}
            </div>
          )}

          {messages.map((msg) => (
            <div key={msg.id} className={`chat-bubble ${msg.role}`}>
              {msg.text}
              {msg.pending_confirmation && (
                <div className="chat-confirm-box">
                  <strong style={{ display: "block", marginBottom: "0.3rem" }}>
                    Confirmation Required ({msg.pending_confirmation.tool_name})
                  </strong>
                  <p style={{ margin: "0 0 0.5rem", color: "var(--ink-secondary)" }}>
                    {msg.pending_confirmation.prompt}
                  </p>
                  <pre
                    className="mono"
                    style={{
                      margin: "0 0 0.6rem",
                      fontSize: "0.74rem",
                      whiteSpace: "pre-wrap",
                      color: "var(--ink-secondary)",
                    }}
                  >
                    {JSON.stringify(msg.pending_confirmation.arguments, null, 2)}
                  </pre>
                  <div style={{ display: "flex", gap: "0.4rem" }}>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      disabled={sending}
                      onClick={() =>
                        onConfirmTool(msg.pending_confirmation!.confirmation_id, true)
                      }
                    >
                      Approve Hold
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={sending}
                      onClick={() =>
                        onConfirmTool(msg.pending_confirmation!.confirmation_id, false)
                      }
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}

          {sending && (
            <div className="chat-bubble assistant" style={{ display: "inline-flex", gap: "0.4rem", alignItems: "center" }}>
              <Loader2 size={14} className="spin" /> Thinking…
            </div>
          )}
          <div ref={endRef} />
        </div>

        <div className="drawer-foot">
          <form
            className="chat-form"
            onSubmit={(e) => {
              e.preventDefault();
              if (!sending && input.trim()) {
                onSend(input.trim());
                setInput("");
              }
            }}
          >
            <input
              id="input-chat-message"
              type="text"
              placeholder="Ask about caddies, spikes, dining, or hold a tee time…"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={sending}
            />
            <button
              id="btn-send-chat"
              type="submit"
              className="btn btn-primary"
              disabled={sending || !input.trim()}
              aria-label="Send message"
            >
              <Send size={15} />
            </button>
          </form>
        </div>
      </aside>
    </>
  );
}
