import type { Conversation } from "@/types/chat";
import { Icon } from "./icon";

interface ConversationSidebarProps {
  conversations: Conversation[];
  activeConversationId?: string;
  pendingConversationIds: string[];
  onSelect: (id: string) => void;
}

export function ConversationSidebar({
  conversations, activeConversationId, pendingConversationIds, onSelect,
}: ConversationSidebarProps) {
  const ordered = [...conversations].sort(
    (a, b) => Date.parse(b.updatedAt) - Date.parse(a.updatedAt),
  );

  return (
    <>
      <h2>Conversas da sessão <span>{conversations.length}</span></h2>
      <nav aria-label="Selecionar conversa">
        <ul>
          {ordered.map(({ id, title, messages }) => {
            const pending = pendingConversationIds.includes(id);
            const count = messages.length;
            return (
              <li key={id}>
                <button type="button" aria-current={id === activeConversationId || undefined}
                  title={title} onClick={() => onSelect(id)}>
                  {pending ? <span className="spinner" /> : <Icon name="chat" size={17} />}
                  <span className="truncate"><span className="sr-only">Abrir conversa: </span>{title}</span>
                  <small>{pending ? "Aguardando resposta…" : `${count} ${count === 1 ? "mensagem" : "mensagens"}`}</small>
                </button>
              </li>
            );
          })}
        </ul>
      </nav>
      <p><Icon name="clock" size={17} />As conversas voltam ao atualizar esta aba. Fechar a aba normalmente encerra a sessão.</p>
    </>
  );
}
