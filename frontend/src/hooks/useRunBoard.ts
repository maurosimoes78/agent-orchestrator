import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from 'react';

import type { OrchestratorApi } from '../api/client';
import { boardReducer, initialBoard, ticketsByColumn } from '../state/boardReducer';
import { isTerminal } from '../types';

/** Starts runs and keeps the board in sync with the server's event stream. */
export function useRunBoard(api: OrchestratorApi) {
  const [state, dispatch] = useReducer(boardReducer, initialBoard);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const unsubscribe = useRef<(() => void) | null>(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      unsubscribe.current?.();
    };
  }, []);

  const startRun = useCallback(
    async (task: string) => {
      unsubscribe.current?.();
      unsubscribe.current = null;
      dispatch({ kind: 'reset' });
      setError(null);
      setPending(true);
      try {
        const run = await api.createRun(task);
        if (!mounted.current) return;
        dispatch({ kind: 'event', event: { type: 'run.snapshot', run_id: run.id, data: run } });
        dispatch({ kind: 'connection', status: 'connecting' });
        unsubscribe.current = api.subscribe(run.id, {
          onEvent: (event) => dispatch({ kind: 'event', event }),
          onOpen: () => dispatch({ kind: 'connection', status: 'open' }),
          onError: () => dispatch({ kind: 'connection', status: 'error' }),
          onClosed: () => dispatch({ kind: 'connection', status: 'closed' }),
        });
      } catch (err) {
        if (mounted.current) setError(err instanceof Error ? err.message : String(err));
      } finally {
        if (mounted.current) setPending(false);
      }
    },
    [api],
  );

  const run = state.run;
  // Busy while the request is pending or a live stream is still following the run.
  const busy =
    pending || (run !== null && !isTerminal(run.status) && state.connection !== 'closed');
  const columns = useMemo(() => ticketsByColumn(state), [state]);
  return { state, columns, error, busy, startRun };
}
