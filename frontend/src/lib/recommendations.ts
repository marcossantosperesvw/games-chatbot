import type { GameCover, StoreLink } from "../types/chat.ts";
import { splitStoreLinks, trustedStore } from "./store-links.ts";

type Segment =
  | { kind: "text"; parts: ReturnType<typeof splitStoreLinks> }
  | { kind: "store"; url: string; store: string; title?: string; description?: string };

// Só destacar títulos no formato "Jogo — descrição" seguido por um link
// isolado. URLs no meio de frases continuam no texto, com a pontuação original.
const recommendation = /(?:^|\n)([^\n]{1,80}?)[ \t]+[—–-][ \t]+([^\n]+)\n$/u;

export function recommendationSegments(content: string, links?: StoreLink[]): Segment[] {
  const segments: Segment[] = [];
  let offset = 0;
  let start = 0;

  function appendText(end: number) {
    const text = content.slice(start, end).trim();
    if (text) segments.push({ kind: "text", parts: splitStoreLinks(text, links) });
  }

  for (const { text, href } of splitStoreLinks(content, links)) {
    const index = offset;
    offset += text.length;
    if (!href) continue;

    const store = trustedStore(href);
    const lineStart = content.lastIndexOf("\n", index - 1) + 1;
    const prefix = content.slice(lineStart, index).trim();
    if (!store || (prefix && prefix !== `${store}:`) || !/^[ \t]*(?:\r?\n|$)/.test(content.slice(offset))) {
      continue;
    }

    const candidate = recommendation.exec(content.slice(start, lineStart));
    const match = candidate && !/https?:\/\//i.test(candidate[0]) ? candidate : null;
    appendText(match ? start + match.index : lineStart);
    segments.push({
      kind: "store", url: href, store,
      title: match?.[1].trim(), description: match?.[2].trim(),
    });
    start = offset;
  }
  appendText(content.length);
  return segments;
}

export function validCovers(input: unknown): GameCover[] {
  if (!Array.isArray(input)) return [];
  return input.slice(0, 5).flatMap((cover) => {
    if (!cover || typeof cover.title !== "string" || !cover.title.trim() ||
        cover.title.length > 200 || typeof cover.image_id !== "string" ||
        !/^[a-zA-Z0-9_-]{1,64}$/.test(cover.image_id) || !Array.isArray(cover.store_urls)) return [];
    return [{
      title: cover.title,
      image_id: cover.image_id,
      store_urls: cover.store_urls.filter((url: unknown) => trustedStore(url)),
    }];
  });
}

type CoverSegment = { kind: "cover"; cover: GameCover; links: StoreLink[] };

export function replySegments(content: string, links?: StoreLink[], covers?: GameCover[]): (Segment | CoverSegment)[] {
  const segments = recommendationSegments(content, links);
  const cards: CoverSegment[] = validCovers(covers).map(cover => ({ kind: "cover", cover, links: [] }));
  if (!cards.length) return segments;

  const result: (Segment | CoverSegment)[] = [];
  for (const segment of segments) {
    if (segment.kind === "text") {
      result.push(segment);
      continue;
    }
    const card = cards.find(item => item.cover.store_urls.includes(segment.url));
    if (!card) {
      result.push(segment);
      continue;
    }
    if (segment.description) {
      result.push({ kind: "text", parts: [{ text: segment.description }] });
    }
    if (!card.links.length) result.push(card);
    card.links.push({ url: segment.url, store: segment.store });
  }
  return result.concat(cards.filter(card => !card.links.length));
}
