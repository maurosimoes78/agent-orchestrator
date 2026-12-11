import { run, ticket, ticketEvent } from '../test/fixtures';
import { boardReducer, initialBoard, ticketsByColumn, type BoardState } from './boardReducer';

const snapshot = (state: BoardState = initialBoard) =>
  boardReducer(state, {
    kind: 'event',
    event: { type: 'run.snapshot', run_id: 'r1', data: run({ tickets: [ticket()] }) },
  });

describe('boardReducer', () => {
  it('loads a snapshot', () => {
    const state = snapshot();
    expect(state.run?.id).toBe('r1');
    expect(state.order).toEqual(['t1']);
    expect(ticketsByColumn(state).backlog).toHaveLength(1);
  });

  it('moves a ticket between columns on update', () => {
    let state = snapshot();
    state = boardReducer(state, {
      kind: 'event',
      event: ticketEvent(ticket({ status: 'review', column: 'review', attempts: 1 })),
    });
    const columns = ticketsByColumn(state);
    expect(columns.backlog).toHaveLength(0);
    expect(columns.review.map((t) => t.attempts)).toEqual([1]);
  });

  it('appends unseen tickets and keeps their order', () => {
    let state = snapshot();
    state = boardReducer(state, { kind: 'event', event: ticketEvent(ticket({ id: 't2' })) });
    state = boardReducer(state, { kind: 'event', event: ticketEvent(ticket({ id: 't1' })) });
    expect(state.order).toEqual(['t1', 't2']);
  });

  it('ignores events from another run', () => {
    const state = snapshot();
    const next = boardReducer(state, {
      kind: 'event',
      event: ticketEvent(ticket({ id: 'x' }), 'other'),
    });
    expect(next).toBe(state);
    const stale = boardReducer(state, {
      kind: 'event',
      event: { type: 'run.snapshot', run_id: 'other', data: run({ id: 'other' }) },
    });
    expect(stale).toBe(state);
  });

  it('updates run status and connection, and resets', () => {
    let state = snapshot();
    state = boardReducer(state, {
      kind: 'event',
      event: {
        type: 'run.updated',
        run_id: 'r1',
        data: { id: 'r1', task: 'Build it', status: 'completed', error: null },
      },
    });
    state = boardReducer(state, { kind: 'connection', status: 'closed' });
    expect(state.run?.status).toBe('completed');
    expect(state.connection).toBe('closed');
    expect(boardReducer(state, { kind: 'reset' })).toEqual(initialBoard);
  });
});
