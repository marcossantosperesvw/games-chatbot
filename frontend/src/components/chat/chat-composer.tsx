import { useEffect, useRef, type RefObject } from "react";

import { countCharacters, MAX_MESSAGE_LENGTH } from "@/lib/chat";

import { Icon } from "./icon";

interface ChatComposerProps {
  input: RefObject<HTMLTextAreaElement | null>;
  draft: string;
  isSending: boolean;
  isBlocked: boolean;
  isSendBlocked: boolean;
  error: string | null;
  historyError: string | null;
  onDraftChange: (value: string) => void;
  onSend: () => void;
}

export function ChatComposer({
  input,
  draft,
  isSending,
  isBlocked,
  isSendBlocked,
  error,
  historyError,
  onDraftChange,
  onSend,
}: ChatComposerProps) {
  const wasSending = useRef(false);
  const length = countCharacters(draft.trim());
  const isTooLong = length > MAX_MESSAGE_LENGTH;
  const canSend =
    Boolean(length) && !isTooLong && !isSending && !isBlocked && !isSendBlocked && !historyError;

  useEffect(() => {
    if (wasSending.current && !isSending) input.current?.focus();
    wasSending.current = isSending;
  }, [input, isSending]);

  return (
    <form
      aria-label="Enviar mensagem"
      aria-busy={isSending}
      onSubmit={(event) => {
        event.preventDefault();
        if (canSend) onSend();
      }}
    >
      {historyError && (
        <p role="status" className="notice warning">
          {historyError}
        </p>
      )}
      {error && (
        <p id="chat-error" role="alert" className="notice error">
          <Icon name="alert" />{error} Seu texto foi preservado para uma nova tentativa.
        </p>
      )}
      <label htmlFor="chat-message" className="sr-only">
        Sua mensagem
      </label>
      <div className="message-field">
        <textarea
          ref={input}
          id="chat-message"
          name="message"
          rows={1}
          value={draft}
          disabled={isSending || isBlocked}
          aria-invalid={isTooLong}
          aria-describedby={`chat-help chat-count${error ? " chat-error" : ""}`}
          placeholder="Sua mensagem…"
          onChange={(event) => onDraftChange(event.target.value)}
          onKeyDown={(event) => {
            if (
              event.key === "Enter" &&
              !event.shiftKey &&
              !event.nativeEvent.isComposing
            ) {
              event.preventDefault();
              if (canSend) onSend();
            }
          }}
        />
        <button
          type="submit"
          disabled={!canSend}
          className="send"
          aria-label={isSending ? "Enviando mensagem" : "Enviar mensagem"}
        >
          {isSending ? <span className="spinner" /> : <Icon name="send" size={24} />}
        </button>
      </div>
      <div className="composer-meta">
        <p className="disclaimer">A conversa atual é enviada à OpenAI. A IA pode cometer erros.</p>
        <p id="chat-help">Enter envia · Shift+Enter cria uma nova linha</p>
        <p id="chat-count" className={isTooLong ? "over-limit" : undefined}>
          {isTooLong && <span role="alert">Limite excedido · </span>}
          {length.toLocaleString("pt-BR")} / 4.000
        </p>
      </div>
    </form>
  );
}
