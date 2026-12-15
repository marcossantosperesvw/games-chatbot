"use client";

import { useEffect, useRef } from "react";

import { useChat } from "@/hooks/use-chat";

import { ChatComposer } from "./chat-composer";
import { ConversationSidebar } from "./conversation-sidebar";
import { Icon } from "./icon";
import { MessageList } from "./message-list";

const SUGGESTIONS = [
  ["people", "Quero um jogo cooperativo"],
  ["download", "Como instalar a Epic Games no Windows?"],
  ["cloud", "Como funciona o Steam Cloud?"],
  ["gamepad", "Como conectar meu controle ao PC?"],
] as const;

function Brand() {
  return <span className="brand"><Icon name="gamepad" size={34} />Chat Jogos</span>;
}

export function Chat() {
  const chat = useChat();
  const drawer = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 48rem)");
    function closeDrawer() {
      if (desktop.matches) drawer.current?.close();
    }
    desktop.addEventListener("change", closeDrawer);
    return () => desktop.removeEventListener("change", closeDrawer);
  }, []);

  const history = (
    <ConversationSidebar
      conversations={chat.conversations}
      activeConversationId={chat.activeConversation?.id}
      pendingConversationId={chat.pendingConversationId}
      onSelect={(id) => {
        chat.selectConversation(id);
        drawer.current?.close();
      }}
    />
  );

  return (
    <main className="chat-shell">
      <aside className="sidebar desktop" aria-label="Conversas da sessão">
        <div className="sidebar-header"><Brand /></div>
        {history}
      </aside>
      <dialog ref={drawer} className="drawer" aria-label="Conversas da sessão"
        onClick={(event) => {
          if (event.target === event.currentTarget) drawer.current?.close();
        }}>
        <div className="sidebar">
          <div className="sidebar-header">
            <Brand />
            <button type="button" className="icon-button" aria-label="Fechar conversas"
              onClick={() => drawer.current?.close()}><Icon name="close" /></button>
          </div>
          {history}
        </div>
      </dialog>
      <section className="workspace" aria-label="Chat sobre jogos">
        <header className="chat-header">
          <button type="button" className="icon-button mobile" aria-label="Conversas"
            aria-haspopup="dialog" onClick={() => drawer.current?.showModal()}>
            <Icon name="menu" size={24} />
          </button>
          <h1>
            <span className="mobile"><Brand /></span>
            <span className="desktop truncate" title={chat.activeConversation?.title}>
              {chat.activeConversation?.title ?? "Chat Jogos"}
            </span>
          </h1>
          <button type="button" className="new-chat" disabled={!chat.isReady}
            aria-label="Nova conversa" onClick={chat.startNewConversation}>
            <Icon name="plus" /><span className="desktop">Nova conversa</span>
          </button>
        </header>
        {chat.storageWarning && (
          <p role="status" className="notice warning"><Icon name="alert" />{chat.storageWarning}</p>
        )}
        {chat.isWaitingForOtherConversation && (
          <p role="status" className="notice">
            <Icon name="clock" />Aguarde a resposta em outra conversa para enviar. Você já pode escrever aqui.
          </p>
        )}
        {!chat.isReady ? (
          <div role="status" className="loading-session">
            <span className="spinner" />Recuperando conversas da sessão…
          </div>
        ) : chat.messages.length === 0 ? (
          <div className="welcome-scroll">
            <div className="welcome column">
              <div className="landscape" aria-hidden="true" />
              <h2>O que vamos jogar ou aprender hoje?</h2>
              <p>Escolha uma sugestão ou mande sua pergunta.</p>
              <div className="suggestions">
                {SUGGESTIONS.map(([icon, text]) => (
                  <button key={icon} type="button" onClick={() => {
                    chat.setDraft(text);
                    input.current?.focus();
                  }}>
                    <Icon name={icon} size={23} />
                    {text}
                    <Icon name="arrow" size={16} />
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <MessageList key={chat.activeConversation?.id} messages={chat.messages} isSending={chat.isSending} />
        )}
        <div className="composer column">
          <label className="consent">
            <input type="checkbox" checked={chat.includeVideos} disabled={chat.isSending || chat.isWaitingForOtherConversation}
              onChange={(event) => chat.setIncludeVideos(event.target.checked)} />
            <span><strong>Incluir tutoriais do YouTube.</strong>{" "}
              Autorizo o envio dos termos relevantes da pergunta ao Google e aceito os{" "}
              <a href="https://www.youtube.com/t/terms" target="_blank" rel="noopener noreferrer">Termos do YouTube</a>{" "}
              e a <a href="/privacidade" target="_blank" rel="noopener noreferrer">política de privacidade</a>.
            </span>
          </label>
          <ChatComposer
            key={chat.activeConversation?.id}
            input={input}
            draft={chat.draft}
            isSending={chat.isSending}
            isBlocked={!chat.isReady}
            isSendBlocked={chat.isWaitingForOtherConversation}
            error={chat.error}
            historyError={chat.historyError}
            onDraftChange={chat.setDraft}
            onSend={chat.sendMessage}
          />
        </div>
      </section>
    </main>
  );
}
