import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { HttpOrchestratorApi } from './api/client';
import { App } from './App';
import './styles.css';

// Composition root of the UI: the only place that picks the concrete API client.
const api = new HttpOrchestratorApi(import.meta.env.VITE_API_BASE_URL ?? '');

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App api={api} />
  </StrictMode>,
);
