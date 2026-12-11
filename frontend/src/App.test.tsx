import { act, fireEvent, render, screen, within } from '@testing-library/react';

import type { OrchestratorApi, RunStreamHandlers } from './api/client';
import { App } from './App';
import { run, ticket, ticketEvent } from './test/fixtures';
import type { StreamEvent } from './types';

function fakeApi() {
  let handlers: RunStreamHandlers | null = null;
  const api: OrchestratorApi = {
    getConfig: async () => ({
      architect: 'fake:deterministic',
      worker: 'fake:deterministic',
      worker_concurrency: 2,
      max_attempts: 2,
    }),
    createRun: vi.fn(async (task: string) => run({ task, tickets: [] })),
    subscribe: vi.fn((_id: string, h: RunStreamHandlers) => {
      handlers = h;
      return () => undefined;
    }),
  };
  const emit = (event: StreamEvent) => act(() => handlers?.onEvent(event));
  const lose = () => act(() => handlers?.onClosed?.());
  return { api, emit, lose };
}

const column = (name: string) => screen.getByRole('region', { name });

describe('App', () => {
  it('shows the configured providers', async () => {
    render(<App api={fakeApi().api} />);
    expect(await screen.findAllByText('fake:deterministic')).toHaveLength(2);
  });

  it('moves cards across the board as events stream in', async () => {
    const { api, emit } = fakeApi();
    render(<App api={api} />);

    fireEvent.change(screen.getByLabelText('Task for the architect'), {
      target: { value: 'Build a blog' },
    });
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Plan & dispatch' }));
    });
    expect(api.createRun).toHaveBeenCalledWith('Build a blog');
    expect(screen.getByRole('button', { name: 'Running…' })).toBeDisabled();

    emit(ticketEvent(ticket()));
    expect(within(column('Backlog')).getByText('Design the schema')).toBeInTheDocument();

    emit(ticketEvent(ticket({ status: 'review', column: 'review', attempts: 1, output: 'v1' })));
    expect(within(column('Backlog')).queryByText('Design the schema')).toBeNull();
    expect(within(column('Review')).getByText('Design the schema')).toBeInTheDocument();

    emit(ticketEvent(ticket({ status: 'failed', column: 'done', attempts: 2, feedback: 'no' })));
    emit({
      type: 'run.updated',
      run_id: 'r1',
      data: { id: 'r1', task: 'Build a blog', status: 'completed', error: null },
    });
    const done = column('Done');
    expect(within(done).getByText('Failed')).toBeInTheDocument();
    expect(within(done).getByText('2/2')).toBeInTheDocument();
    expect(screen.getByTestId('run-status')).toHaveTextContent('completed');
    expect(screen.getByRole('button', { name: 'Plan & dispatch' })).toBeEnabled();
  });

  it('re-enables the form when the stream is lost mid-run', async () => {
    const { api, emit, lose } = fakeApi();
    render(<App api={api} />);
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Plan & dispatch' }));
    });
    emit(ticketEvent(ticket({ status: 'in_progress', column: 'in_progress', attempts: 1 })));
    expect(screen.getByRole('button', { name: 'Running…' })).toBeDisabled();

    lose();
    expect(screen.getByRole('button', { name: 'Plan & dispatch' })).toBeEnabled();
    expect(screen.getByTestId('run-status')).toHaveTextContent('stream closed');
  });

  it('reports a failed request', async () => {
    const { api } = fakeApi();
    api.createRun = async () => {
      throw new Error('POST /api/runs failed with 500');
    };
    render(<App api={api} />);
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Plan & dispatch' }));
    });
    expect(screen.getByRole('alert')).toHaveTextContent('failed with 500');
  });
});
