const paths = {
  gamepad: "M8 5.5h8c3 0 4.4 2.2 5 5l1 5a2.7 2.7 0 0 1-4.5 2.6L14 15h-4l-3.5 3.1A2.7 2.7 0 0 1 2 15.5l1-5c.6-2.8 2-5 5-5ZM6 10.5h4M8 8.5v4M15 11.5h.1m2.4-2h.1",
  menu: "M3 6h18M3 12h18M3 18h18",
  plus: "M12 4v16M4 12h16",
  close: "m6 6 12 12M6 18 18 6",
  chat: "M21 14a4 4 0 0 1-4 4H9l-6 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4z",
  people: "M2 20v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1M9 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM16 3a3.5 3.5 0 0 1 0 7m2 4a5 5 0 0 1 4 5v1",
  download: "M12 3v12m-5-5 5 5 5-5M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4",
  cloud: "M6 18a5 5 0 0 1-.4-10A7 7 0 0 1 19 10a4 4 0 0 1-1 8Z",
  send: "M12 20V4M5 11l7-7 7 7",
  arrow: "M5 19 19 5M6 5h13v13",
  play: "M6 4v16l14-8z",
  alert: "M12 8v5m0 3h.01M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
  clock: "M12 6v6l4 2M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
};

export function Icon({ name, size = 20 }: { name: keyof typeof paths; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"
      strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  );
}
