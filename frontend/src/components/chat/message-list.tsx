import { useEffect, useRef, useState } from "react";

import { replySegments } from "@/lib/recommendations";
import type { ChatMessage, GameCover, StoreLink } from "@/types/chat";
import { Brand } from "./brand";
import { Icon } from "./icon";
import { TutorialVideo } from "./tutorial-video";

function RecommendationCard({ cover, links }: { cover: GameCover; links: StoreLink[] }) {
  const [failed, setFailed] = useState(false);
  if (failed && !links.length) return null;
  return (
    <article className="game-card recommendation">
      {!failed && (
        // A CDN da IGDB já entrega a miniatura dimensionada para a exportação estática.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          loading="lazy"
          src={`https://images.igdb.com/igdb/image/upload/t_cover_big/${cover.image_id}.jpg`}
          alt={`Capa de ${cover.title}`}
          width={264}
          height={374}
          referrerPolicy="no-referrer"
          onError={() => setFailed(true)}
        />
      )}
      <div>
        <h3>{cover.title}</h3>
        {!failed && <small>Capa via IGDB</small>}
        <div className="store-actions">
          {links.map(({ store, url }) => (
            <a key={url} href={url} target="_blank" rel="noopener noreferrer">
              Ver {store === "Xbox" ? "no" : "na"} {store}<Icon name="arrow" size={17} />
              <span className="sr-only"> (abre em nova aba)</span>
            </a>
          ))}
        </div>
      </div>
    </article>
  );
}

function AssistantReply({ message }: { message: ChatMessage }) {
  return (
    <>
      <h2 className="assistant-name"><Brand size={24} /></h2>
      {replySegments(message.content, message.store_links, message.covers).map((part, index) =>
        part.kind === "cover" ? (
          <RecommendationCard key={part.cover.image_id} cover={part.cover} links={part.links} />
        ) : part.kind === "text" ? (
          <p key={index}>
            {part.parts.map(({ text, href }, i) => href ? (
              <a key={i} href={href} target="_blank" rel="noopener noreferrer">{text}</a>
            ) : text)}
          </p>
        ) : (
          <div key={index} className="game-card">
            <svg className="orbit" viewBox="0 0 80 80" fill="none" aria-hidden="true">
              <ellipse cx="40" cy="40" rx="44" ry="18" transform="rotate(-46 40 40)" stroke="currentColor" strokeWidth="2.5" />
              <ellipse cx="40" cy="40" rx="32" ry="13" transform="rotate(50 40 40)" stroke="currentColor" />
              <circle cx="24" cy="28" r="7" fill="currentColor" />
              <circle cx="50" cy="56" r="5" fill="currentColor" />
            </svg>
            <div>
              {part.title && <h3>{part.title}</h3>}
              <p>{part.description ?? part.url}</p>
              <a href={part.url} target="_blank" rel="noopener noreferrer" title={part.url}>
                Ver {part.store === "Xbox" ? "no" : "na"} {part.store}<Icon name="arrow" size={17} />
                <span className="sr-only"> (abre em nova aba)</span>
              </a>
            </div>
          </div>
        ),
      )}
      {message.videos?.slice(0, 1).map((video) => (
        <TutorialVideo key={video.video_id} video={video} />
      ))}
    </>
  );
}

export function MessageList({ messages, isSending }: { messages: ChatMessage[]; isSending: boolean }) {
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView({
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
      block: "nearest",
    });
  }, [messages, isSending]);

  return (
    <div role="log" aria-label="Mensagens da conversa" aria-live="polite"
      aria-relevant="additions" className="messages" tabIndex={0}>
      <div className="column">
        <div className="landscape" aria-hidden="true" />
        <ol>
          {messages.map((message) => (
            <li key={message.id} className={message.role}>
              {message.role === "user" ? (
                <p><span className="sr-only">Você: </span>{message.content}</p>
              ) : <AssistantReply message={message} />}
            </li>
          ))}
          {isSending && (
            <li className="waiting"><span className="spinner" />Preparando resposta…</li>
          )}
        </ol>
      </div>
      <div ref={end} />
    </div>
  );
}
