"use client";

import { useEffect, useReducer, useRef, useState } from "react";

import { sendChatMessage } from "@/lib/api";
import { createId } from "@/lib/id";
import { createChatRequest, getHistoryError } from "@/lib/chat";
import { loadConversationSession, parseConversationSession, saveConversationSession } from "@/lib/conversation-storage";
import { conversationsReducer, createConversation, initialConversationsState } from "@/lib/conversations";
import type { ChatMessage, ChatRequest } from "@/types/chat";

export function useChat() {
  const [includeVideos, setIncludeVideos] = useState(false);
  const [state, dispatch] = useReducer(conversationsReducer, initialConversationsState);
  const [historyWarning, setHistoryWarning] = useState<string | null>(null);
  const sessionId = useRef<string | undefined>(undefined);
  const canPersist = useRef(false);
  const activeRequests = useRef(new Map<string, AbortController>());

  useEffect(() => {
    const controller = new AbortController();
    let expiry: number | undefined;
    async function restore() {
      let restored;
      try {
        if (process.env.NEXT_PUBLIC_API_URL === "") {
          const result = await fetch("/api/session", {
            cache: "no-store", signal: AbortSignal.any([controller.signal, AbortSignal.timeout(8000)]),
          });
          if (!result.ok) throw new Error();
          const data = await result.json();
          if (controller.signal.aborted) return;
          if (data.enabled) {
            if (typeof data.id !== "string" || !Number.isInteger(data.remaining)) throw new Error();
            sessionId.current = data.id;
            expiry = window.setTimeout(() => window.location.reload(), data.remaining * 1000);
            restored = parseConversationSession(data.session ? JSON.stringify(data.session) : null);
            if (data.failed || restored.warning) {
              setHistoryWarning("Não foi possível recuperar o histórico. Recarregue para tentar novamente.");
            }
          }
        }
        if (!restored) {
          restored = loadConversationSession();
          canPersist.current = restored.canPersist;
        }
      } catch {
        if (controller.signal.aborted) return;
        setHistoryWarning("Não foi possível abrir a sessão. Recarregue a página.");
      }
      let session = restored?.session;
      if (!session) {
        const conversation = createConversation(createId(), new Date().toISOString());
        session = { version: 1 as const, conversations: [conversation], activeConversationId: conversation.id };
      }
      dispatch({ type: "restore", session, warning: restored?.warning ?? null });
    }
    void restore();
    const requests = activeRequests.current;
    return () => {
      controller.abort();
      window.clearTimeout(expiry);
      for (const controller of requests.values()) controller.abort();
      requests.clear();
    };
  }, []);

  useEffect(() => {
    if (!state.session || !canPersist.current) return;
    const session = state.session;
    function persist() {
      const warning = saveConversationSession(session);
      dispatch({ type: "storage-warning", warning });
    }
    persist();
    const interval = window.setInterval(persist, 60 * 60 * 1000);
    return () => window.clearInterval(interval);
  }, [state.session]);

  const conversation = state.session?.conversations.find(
    ({ id }) => id === state.session?.activeConversationId,
  );
  const pending = conversation ? state.pendingByConversation[conversation.id] : undefined;
  const isSending = Boolean(pending);
  const messages = conversation
    ? pending
      ? [...conversation.messages, pending.userMessage]
      : conversation.messages
    : [];

  function setDraft(draft: string) {
    if (!conversation) return;
    dispatch({ type: "draft", conversationId: conversation.id, draft, now: new Date().toISOString() });
  }

  function startNewConversation() {
    if (!state.session) return;
    dispatch({ type: "create", conversation: createConversation(createId(), new Date().toISOString()) });
  }

  function selectConversation(conversationId: string) {
    dispatch({ type: "select", conversationId });
  }

  async function sendMessage() {
    if (!conversation || activeRequests.current.has(conversation.id)) return;
    const conversationId = conversation.id;
    let request: ChatRequest;

    try {
      request = createChatRequest(conversationId, conversation.draft, conversation.messages);
      if (includeVideos) request.include_videos = true;
    } catch (cause) {
      dispatch({
        type: "error",
        conversationId,
        error: cause instanceof Error ? cause.message : "Não foi possível enviar.",
      });
      return;
    }

    const userMessage: ChatMessage = {
      id: createId(),
      role: "user",
      content: request.message,
    };
    const controller = new AbortController();
    activeRequests.current.set(conversationId, controller);
    dispatch({
      type: "begin",
      pending: { conversationId, userMessage },
      now: new Date().toISOString(),
    });

    try {
      const response = await sendChatMessage(request, controller.signal, sessionId.current);
      if (controller.signal.aborted) return;
      if (response.historyError) setHistoryWarning("Esta resposta ficou apenas nesta página. Não foi possível salvar no histórico.");
      dispatch({
        type: "success",
        conversationId,
        requestId: userMessage.id,
        assistant: { id: createId(), ...response.message },
        now: new Date().toISOString(),
      });
    } catch (cause) {
      if (controller.signal.aborted) return;
      dispatch({
        type: "failure",
        conversationId,
        requestId: userMessage.id,
        error: cause instanceof Error ? cause.message : "Não foi possível enviar. Tente novamente.",
      });
    } finally {
      if (activeRequests.current.get(conversationId) === controller) {
        activeRequests.current.delete(conversationId);
      }
    }
  }

  return {
    conversations: state.session?.conversations ?? [],
    includeVideos,
    setIncludeVideos,
    activeConversation: conversation,
    pendingConversationIds: Object.keys(state.pendingByConversation),
    isReady: state.session !== null,
    storageWarning: historyWarning ?? state.storageWarning,
    messages,
    draft: isSending ? "" : conversation?.draft ?? "",
    setDraft,
    isSending,
    error: conversation ? state.errors[conversation.id] || null : null,
    historyError: conversation ? getHistoryError(conversation.messages) : null,
    sendMessage,
    startNewConversation,
    selectConversation,
  };
}
