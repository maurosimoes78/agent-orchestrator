import { useEffect, useState } from 'react';

import type { OrchestratorApi } from './api/client';
import { Board } from './components/Board';
import { TaskForm } from './components/TaskForm';
import { useRunBoard } from './hooks/useRunBoard';
import { isTerminal, type ProviderInfo } from './types';

export function App({ api }: { api: OrchestratorApi }) {
  const { state, columns, error, startRun } = useRunBoard(api);
  const [providers, setProviders] = useState<ProviderInfo | null>(null);
  const run = state.run;
  const busy = run !== null && !isTerminal(run.status);

  useEffect(() => {
    api.getConfig().then(setProviders, () => setProviders(null));
  }, [api]);

  return (
    <main className="app">
      <header className="app__header">
        <h1>Agent Orchestrator</h1>
        {providers && (
          <p className="app__providers">
            architect <code>{providers.architect}</code> · worker <code>{providers.worker}</code> ×
            {providers.worker_concurrency}
          </p>
        )}
      </header>
      <TaskForm onSubmit={startRun} busy={busy} />
      {error && (
        <p role="alert" className="app__error">
          {error}
        </p>
      )}
      {run && (
        <p className="app__status" data-testid="run-status">
          Run <code>{run.id}</code>: <strong>{run.status}</strong>
          {run.error && <span className="app__error"> — {run.error}</span>}
          <span className={`app__connection app__connection--${state.connection}`}>
            stream {state.connection}
          </span>
        </p>
      )}
      <Board columns={columns} />
    </main>
  );
}
