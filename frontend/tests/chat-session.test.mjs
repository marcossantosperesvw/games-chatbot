import assert from "node:assert/strict";
import test from "node:test";
import { act, createElement, StrictMode } from "react";
import { JSDOM } from "jsdom";
import { loadChat } from "./helpers/load-chat.mjs";

async function mountChat(t, prepare = () => {}) {
  const dom = new JSDOM('<div id="root"></div>', { url: "http://192.168.1.10:3000" });
  Object.defineProperty(dom.window.crypto, "randomUUID", { value: undefined });
  dom.window.matchMedia = () => Object.assign(new dom.window.EventTarget(), { matches: true });
  dom.window.HTMLDialogElement.prototype.showModal ??= function () { this.open = true; };
  dom.window.HTMLDialogElement.prototype.close ??= function () { this.open = false; };
  dom.window.HTMLElement.prototype.scrollIntoView = () => {};
  const originals = new Map();
  let root;
  t.after(async () => {
    try {
      if (root) await act(async () => root.unmount());
    } finally {
      dom.window.close();
      for (const [key, original] of originals) {
        if (original) Object.defineProperty(globalThis, key, original);
        else delete globalThis[key];
      }
    }
  });
  for (const [key, value] of Object.entries({
    window: dom.window, document: dom.window.document, crypto: dom.window.crypto,
    IS_REACT_ACT_ENVIRONMENT: true,
  })) {
    originals.set(key, Object.getOwnPropertyDescriptor(globalThis, key));
    Object.defineProperty(globalThis, key, { configurable: true, writable: true, value });
  }
  prepare(dom.window);
  const { createRoot } = await import("react-dom/client");
  const { Chat } = await loadChat();
  root = createRoot(dom.window.document.getElementById("root"));
  await act(async () => root.render(createElement(StrictMode, null, createElement(Chat))));
  return dom.window.document;
}

test("sessão nova sem randomUUID sai da recuperação e mostra sugestões", async (t) => {
  const document = await mountChat(t);
  assert.doesNotMatch(document.body.textContent, /Recuperando conversas/);
  assert.match(document.body.textContent, /Qual é a sua próxima missão/);
  assert.match(document.body.textContent, /Quero um jogo cooperativo/);
  assert.equal(document.querySelector("textarea").disabled, false);
});

test("shell ocupa a janela no desktop e preserva os controles do layout mobile", async (t) => {
  const document = await mountChat(t);
  const main = document.querySelector("main.chat-shell");
  const sidebar = main.querySelector("aside.desktop");
  assert.ok(sidebar.querySelector('nav[aria-label="Selecionar conversa"]'));
  assert.ok(main.querySelector('.composer .consent input[type="checkbox"]'));
  const drawer = main.querySelector("dialog");
  const toggle = main.querySelector('button[aria-haspopup="dialog"]');
  assert.equal(drawer.open, false);
  await act(async () => toggle.click());
  assert.equal(drawer.open, true);
  assert.equal(drawer.querySelector("nav").textContent, sidebar.querySelector("nav").textContent);
  await act(async () => drawer.querySelector('[aria-label="Fechar conversas"]').click());
  assert.equal(drawer.open, false);
  await act(async () => toggle.click());
  await act(async () => drawer.querySelector("nav button").click());
  assert.equal(drawer.open, false);
});

test("dados inválidos são preservados sem impedir sugestões e nova conversa", async (t) => {
  const document = await mountChat(t, (window) => {
    window.sessionStorage.setItem("chat-jogos:session:v1", "dados inválidos");
  });
  assert.match(document.body.textContent, /Qual é a sua próxima missão/);
  assert.match(document.body.textContent, /Não foi possível recuperar os dados salvos/);
  await act(async () => {
    [...document.querySelectorAll("button")].find((button) =>
      button.textContent.trim() === "Nova conversa").click();
  });
  assert.equal(window.sessionStorage.getItem("chat-jogos:session:v1"), "dados inválidos");
  assert.equal(document.querySelectorAll('aside nav[aria-label="Selecionar conversa"] button').length, 2);
});

test("armazenamento bloqueado permite iniciar o chat apenas em memória", async (t) => {
  const document = await mountChat(t, (window) => {
    Object.defineProperty(window, "sessionStorage", {
      get() { throw new window.DOMException("Bloqueado", "SecurityError"); },
    });
  });
  assert.doesNotMatch(document.body.textContent, /Recuperando conversas/);
  assert.match(document.body.textContent, /O armazenamento da sessão está indisponível/);
  assert.match(document.body.textContent, /Quero um jogo cooperativo/);
  assert.equal(document.querySelector("textarea").disabled, false);
});

test("duas conversas enviam em paralelo sem randomUUID e recebem respostas fora de ordem", async (t) => {
  const requests = [];
  t.mock.method(globalThis, "fetch", (_url, options) => new Promise((resolve) => {
    requests.push({ request: JSON.parse(options.body), resolve });
  }));
  const document = await mountChat(t);
  const click = async (text) => act(async () => {
    [...document.querySelectorAll("button")].find((button) =>
      button.textContent.trim() === text).click();
  });
  const submit = async () => act(async () => {
    document.querySelector("form").dispatchEvent(new window.Event("submit", {
      bubbles: true, cancelable: true,
    }));
  });
  const reply = async (index, content) => act(async () => {
    requests[index].resolve(Response.json({
      conversation_id: requests[index].request.conversation_id,
      message: { role: "assistant", content },
    }));
  });
  await click("Quero um jogo cooperativo");
  await submit();
  assert.equal(requests.length, 1);
  // A second send in the same conversation stays blocked.
  await submit();
  assert.equal(requests.length, 1);
  await click("Nova conversa");
  assert.equal(document.querySelector("textarea").disabled, false);
  await click("Como funciona o Steam Cloud?");
  await submit();
  assert.equal(requests.length, 2);
  assert.notEqual(requests[0].request.conversation_id, requests[1].request.conversation_id);
  assert.deepEqual(requests.map(({ request }) => request.history), [[], []]);
  assert.equal((document.querySelector("aside").textContent.match(/Aguardando resposta/g) ?? []).length, 2);

  await reply(1, "Resposta da conversa B");
  assert.match(document.body.textContent, /Resposta da conversa B/);
  await act(async () => document.querySelector(
    'aside nav button[title="Quero um jogo cooperativo"]',
  ).click());
  assert.doesNotMatch(document.querySelector('[role="log"]').textContent, /Resposta da conversa B/);
  assert.equal(document.querySelector("textarea").disabled, true);
  await reply(0, "Resposta da conversa A");
  assert.match(document.querySelector('[role="log"]').textContent, /Resposta da conversa A/);
  assert.equal(document.querySelector("textarea").disabled, false);

  const session = JSON.parse(window.sessionStorage.getItem("chat-jogos:session:v1"));
  for (const [index, content] of ["Resposta da conversa A", "Resposta da conversa B"].entries()) {
    const conversation = session.conversations.find(({ id }) => id === requests[index].request.conversation_id);
    assert.deepEqual(conversation.messages.map(({ content }) => content), [requests[index].request.message, content]);
    assert.equal(conversation.draft, "");
  }
});

test("restaura a capa da recomendação e preserva a loja se a imagem falhar", async (t) => {
  const id = "550e8400-e29b-41d4-a716-446655440000";
  const url = "https://store.steampowered.com/app/620";
  const gog = "https://www.gog.com/game/exemplo";
  const now = new Date().toISOString();
  const document = await mountChat(t, (window) => {
    window.sessionStorage.setItem("chat-jogos:session:v1", JSON.stringify({
      version: 1, activeConversationId: id, conversations: [{
        id, title: "Teste", draft: "", createdAt: now, updatedAt: now,
        messages: [{
          id, role: "assistant", content: `Confira Portal 2 na página ${url}, disponível para PC.\nGOG: ${gog}`,
          store_links: [{ store: "Steam", url }, { store: "GOG", url: gog }],
          covers: [{ title: "Portal 2", image_id: "co123", store_urls: [url] },
            { title: "Inválida", image_id: "../other", store_urls: [] }],
        }],
      }],
    }));
  });
  const images = document.querySelectorAll(".game-card img");
  assert.equal(images.length, 1);
  assert.equal(images[0].src, "https://images.igdb.com/igdb/image/upload/t_cover_big/co123.jpg");
  assert.ok(document.querySelector(`a[href="${gog}"]`).closest(".game-card").querySelector(".orbit"));
  const steamCard = images[0].closest(".game-card");
  await act(async () => images[0].dispatchEvent(new window.Event("error")));
  assert.equal(steamCard.querySelector("img"), null);
  assert.ok(steamCard.querySelector(".orbit"));
  assert.equal(steamCard.querySelector("a").href, url);
  assert.equal(document.querySelectorAll(".assistant > p a").length, 0);
});

test("piloto recupera conversas do servidor sem importar dados de outra sessão local", async (t) => {
  const previous = process.env.NEXT_PUBLIC_API_URL;
  process.env.NEXT_PUBLIC_API_URL = "";
  t.after(() => {
    if (previous === undefined) delete process.env.NEXT_PUBLIC_API_URL;
    else process.env.NEXT_PUBLIC_API_URL = previous;
  });
  const id = "550e8400-e29b-41d4-a716-446655440000";
  const now = new Date().toISOString();
  t.mock.method(globalThis, "fetch", async (url) => {
    assert.equal(url, "/api/session");
    return Response.json({
      enabled: true, id: "session", remaining: 1200,
      session: {
        version: 1, activeConversationId: id,
        conversations: [{
          id, title: "Dica", draft: "", createdAt: now, updatedAt: now,
          messages: [{ id, role: "assistant", content: "Experimente Portal 2." }],
        }],
      },
    });
  });
  const document = await mountChat(t, (window) => {
    window.sessionStorage.setItem("chat-jogos:session:v1", "outra sessão");
  });
  assert.match(document.querySelector('[role="log"]').textContent, /Experimente Portal 2/);
  assert.equal(window.sessionStorage.getItem("chat-jogos:session:v1"), "outra sessão");
});
