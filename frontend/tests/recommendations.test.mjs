import assert from "node:assert/strict";
import { test } from "node:test";
import { recommendationSegments, replySegments } from "../src/lib/recommendations.ts";

const steam = { store: "Steam", url: "https://store.steampowered.com/app/620/Portal_2/" };
const gog = { store: "GOG", url: "https://www.gog.com/game/exemplo" };

test("oculta marcadores antigos e preserva os links e as capas recebidas", () => {
  const cover = { title: "Portal 2", image_id: "co123", store_urls: [steam.url] };
  assert.deepEqual(replySegments(`Portal 2.\n${steam.url}\n[Capa:42]`, [steam], [cover]), [
    { kind: "text", text: "Portal 2." },
    { kind: "cover", cover, links: [steam] },
  ]);
  assert.deepEqual(replySegments("Eu sugeriria Valorant.\n\n[capa : 126459 ]"), [
    { kind: "text", text: "Eu sugeriria Valorant." },
  ]);
});

test("separa recomendações com links aprovados sem misturar os títulos", () => {
  const reply = `Duas opções:\n\nPortal 2 — Resolva enigmas.\nSteam: ${steam.url}\n\nExemplo - Explore.\n${gog.url}\nFim.`;
  assert.deepEqual(recommendationSegments(reply, [steam, gog]), [
    { kind: "text", text: "Duas opções:" },
    { kind: "store", ...steam, title: "Portal 2", description: "Resolva enigmas." },
    { kind: "store", ...gog, title: "Exemplo", description: "Explore." },
    { kind: "text", text: "Fim." },
  ]);
});

test("um link isolado não inventa título ou descrição a partir da URL", () => {
  const [segment] = recommendationSegments(steam.url, [steam]);
  assert.equal(segment.kind, "store");
  assert.equal(segment.title, undefined);
  assert.equal(segment.description, undefined);
});

test("move links no meio de frases para cartões e preserva a pontuação", () => {
  const reply = `Veja ${steam.url}, depois continue aqui.`;
  assert.deepEqual(recommendationSegments(reply, [steam]), [
    { kind: "text", text: "Veja Steam, depois continue aqui." },
    { kind: "store", ...steam },
  ]);
});

test("destinos não autorizados, omitidos ou adulterados ficam como texto", () => {
  const invalid = { ...steam, url: "https://exemplo.com/app/620/" };
  for (const links of [undefined, [invalid], [{ ...steam, store: "GOG" }]]) {
    const reply = `Jogo — Descrição\n${steam.url}\n${invalid.url}`;
    const segments = recommendationSegments(reply, links);
    assert.equal(segments.length, 1);
    assert.equal(segments[0].kind, "text");
    assert.equal(segments[0].text, reply);
  }
});

test("cria cartões distintos para links no texto e em linha própria, sem duplicatas", () => {
  const [intro, inlineCard, card, ...rest] = recommendationSegments(
    `Jogo — Confira em ${steam.url}\n${gog.url}\n${steam.url}`, [steam, gog],
  );
  assert.equal(intro.text, "Jogo — Confira em Steam");
  assert.equal(inlineCard.url, steam.url);
  assert.equal(card.url, gog.url);
  assert.equal(card.title, undefined);
  assert.deepEqual(rest, []);
});
