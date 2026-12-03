const paths = {
  shield: 'M12 22s7-3 7-10V5l-7-3-7 3v7c0 7 7 10 7 10Z M9 12l2 2 4-4',
  grid: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  bell: 'M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9 M10 21h4',
  folder: 'M3 7h7l2 3h9v10H3z M3 7V4h7l2 3h9v3',
  activity: 'M2 12h5l3-7 4 14 3-7h5',
  sliders: 'M5 3v5m0 4v9M12 3v10m0 4v4M19 3v3m0 4v11 M3 8h4v4H3z M10 13h4v4h-4z M17 6h4v4h-4z',
  arrow: 'M20 12H4m6-6-6 6 6 6',
  chart: 'M3 3v18h18M7 16l5-5 4 2 5-7',
  wallet: 'M3 6h18v13H3z M3 6l14-3v3 M21 10h-6v5h6',
  network: 'M9 3h6v6H9z M3 15h6v6H3z M15 15h6v6h-6z M12 9v3m-6 3v-3h12v3',
  clock: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Z M12 6v6l4 2',
  alert: 'M12 3 2 21h20L12 3Z M12 9v4m0 4h.01',
  check: 'm4 12 5 5L20 6',
  menu: 'M4 6h16M4 12h16M4 18h16',
  moon: 'M20 15a9 9 0 0 1-11-11 9 9 0 1 0 11 11Z',
  sun: 'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1 M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0Z',
};

export default function ConsoleIcon({ name, size = 20 }) {
  return <svg aria-hidden="true" focusable="false" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>;
}
