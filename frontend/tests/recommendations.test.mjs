import assert from "node:assert/strict";
import { test } from "node:test";
import { recommendationSegments } from "../src/lib/recommendations.ts";

const steam = { store: "Steam", url: "https://store.steampowered.com/app/620/Portal_2/" };
const gog = { store: "GOG", url: "https://www.gog.com/game/exemplo" };

test("separa recomendações com links aprovados sem misturar os títulos", () => {
  const reply = `Duas opções:\n\nPortal 2 — Resolva enigmas.\nSteam: ${steam.url}\n\nExemplo - Explore.\n${gog.url}\nFim.`;
  assert.deepEqual(recommendationSegments(reply, [steam, gog]), [
    { kind: "text", parts: [{ text: "Duas opções:" }] },
    { kind: "store", ...steam, title: "Portal 2", description: "Resolva enigmas." },
    { kind: "store", ...gog, title: "Exemplo", description: "Explore." },
    { kind: "text", parts: [{ text: "Fim." }] },
  ]);
});

test("um link isolado não inventa título ou descrição a partir da URL", () => {
  const [segment] = recommendationSegments(steam.url, [steam]);
  assert.equal(segment.kind, "store");
  assert.equal(segment.title, undefined);
  assert.equal(segment.description, undefined);
});

test("mantém links e pontuação no meio de frases", () => {
  const reply = `Veja ${steam.url}, depois continue aqui.`;
  const [segment] = recommendationSegments(reply, [steam]);
  assert.equal(segment.kind, "text");
  assert.equal(segment.parts.map(part => part.text).join(""), reply);
  assert.equal(segment.parts.find(part => part.href).href, steam.url);
});

test("destinos não autorizados, omitidos ou adulterados ficam como texto", () => {
  const invalid = { ...steam, url: "https://exemplo.com/app/620/" };
  for (const links of [undefined, [invalid], [{ ...steam, store: "GOG" }]]) {
    const reply = `Jogo — Descrição\n${steam.url}\n${invalid.url}`;
    const segments = recommendationSegments(reply, links);
    assert.equal(segments.length, 1);
    assert.equal(segments[0].kind, "text");
    assert.ok(segments[0].parts.every(part => !part.href));
  }
});

test("mantém clicável um link no texto antes de outro link isolado", () => {
  const [intro, card] = recommendationSegments(`Jogo — Confira em ${steam.url}\n${gog.url}`, [steam, gog]);
  assert.equal(intro.parts.find(part => part.href).href, steam.url);
  assert.equal(card.url, gog.url);
  assert.equal(card.title, undefined);
});
