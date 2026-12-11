import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from 'react';

import type { OrchestratorApi } from '../api/client';
import { boardReducer, initialBoard, ticketsByColumn } from '../state/boardReducer';

/** Starts runs and keeps the board in sync with the server's event stream. */
export function useRunBoard(api: OrchestratorApi) {
  const [state, dispatch] = useReducer(boardReducer, initialBoard);
  const [error, setError] = useState<string | null>(null);
  const unsubscribe = useRef<(() => void) | null>(null);

  useEffect(() => () => unsubscribe.current?.(), []);

  const startRun = useCallback(
    async (task: string) => {
      unsubscribe.current?.();
      dispatch({ kind: 'reset' });
      setError(null);
      try {
        const run = await api.createRun(task);
        dispatch({ kind: 'event', event: { type: 'run.snapshot', run_id: run.id, data: run } });
        dispatch({ kind: 'connection', status: 'connecting' });
        unsubscribe.current = api.subscribe(run.id, {
          onEvent: (event) => dispatch({ kind: 'event', event }),
          onOpen: () => dispatch({ kind: 'connection', status: 'open' }),
          onError: () => dispatch({ kind: 'connection', status: 'error' }),
          onClosed: () => dispatch({ kind: 'connection', status: 'closed' }),
        });
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      }
    },
    [api],
  );

  const columns = useMemo(() => ticketsByColumn(state), [state]);
  return { state, columns, error, startRun };
}
