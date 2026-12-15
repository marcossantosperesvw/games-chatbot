import type { StoreLink } from "../types/chat.ts";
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
