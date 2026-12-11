import type { Run, StreamEvent, Ticket } from '../types';

export function ticket(overrides: Partial<Ticket> = {}): Ticket {
  return {
    id: 't1',
    title: 'Design the schema',
    description: 'Tables and indexes',
    status: 'backlog',
    column: 'backlog',
    attempts: 0,
    max_attempts: 2,
    output: null,
    feedback: null,
    ...overrides,
  };
}

export function run(overrides: Partial<Run> = {}): Run {
  return { id: 'r1', task: 'Build it', status: 'planning', error: null, tickets: [], ...overrides };
}

export const ticketEvent = (data: Ticket, runId = 'r1'): StreamEvent => ({
  type: 'ticket.updated',
  run_id: runId,
  data,
});
