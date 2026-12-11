import type { ColumnId, RunSummary, StreamEvent, Ticket } from '../types';

export type ConnectionStatus = 'idle' | 'connecting' | 'open' | 'closed' | 'error';

export interface BoardState {
  run: RunSummary | null;
  tickets: Record<string, Ticket>;
  order: string[];
  connection: ConnectionStatus;
}

export type BoardAction =
  | { kind: 'event'; event: StreamEvent }
  | { kind: 'connection'; status: ConnectionStatus }
  | { kind: 'reset' };

export const COLUMNS: ReadonlyArray<{ id: ColumnId; title: string }> = [
  { id: 'backlog', title: 'Backlog' },
  { id: 'in_progress', title: 'In progress' },
  { id: 'review', title: 'Review' },
  { id: 'done', title: 'Done' },
];

export const initialBoard: BoardState = { run: null, tickets: {}, order: [], connection: 'idle' };

function upsertTicket(state: BoardState, ticket: Ticket): BoardState {
  const known = ticket.id in state.tickets;
  return {
    ...state,
    tickets: { ...state.tickets, [ticket.id]: ticket },
    order: known ? state.order : [...state.order, ticket.id],
  };
}

function applyEvent(state: BoardState, event: StreamEvent): BoardState {
  if (state.run && event.run_id !== state.run.id && event.type !== 'run.snapshot') {
    return state;
  }
  switch (event.type) {
    case 'run.snapshot': {
      const { tickets, ...run } = event.data;
      return {
        ...state,
        run,
        tickets: Object.fromEntries(tickets.map((t) => [t.id, t])),
        order: tickets.map((t) => t.id),
      };
    }
    case 'run.updated':
      return { ...state, run: event.data };
    case 'ticket.updated':
      return upsertTicket(state, event.data);
  }
}

/** Pure reducer: every server event is an idempotent upsert, so replays are harmless. */
export function boardReducer(state: BoardState, action: BoardAction): BoardState {
  switch (action.kind) {
    case 'event':
      return applyEvent(state, action.event);
    case 'connection':
      return { ...state, connection: action.status };
    case 'reset':
      return initialBoard;
  }
}

export function ticketsByColumn(state: BoardState): Record<ColumnId, Ticket[]> {
  const grouped: Record<ColumnId, Ticket[]> = { backlog: [], in_progress: [], review: [], done: [] };
  for (const id of state.order) {
    const ticket = state.tickets[id];
    grouped[ticket.column].push(ticket);
  }
  return grouped;
}
