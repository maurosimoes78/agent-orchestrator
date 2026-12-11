export type ColumnId = 'backlog' | 'in_progress' | 'review' | 'done';
export type TicketStatus = ColumnId | 'failed';
export type RunStatus = 'planning' | 'running' | 'completed' | 'failed';

export interface Ticket {
  id: string;
  title: string;
  description: string;
  status: TicketStatus;
  column: ColumnId;
  attempts: number;
  max_attempts: number;
  output: string | null;
  feedback: string | null;
}

export interface RunSummary {
  id: string;
  task: string;
  status: RunStatus;
  error: string | null;
}

export interface Run extends RunSummary {
  tickets: Ticket[];
}

export type StreamEvent =
  | { type: 'run.snapshot'; run_id: string; data: Run }
  | { type: 'run.updated'; run_id: string; data: RunSummary }
  | { type: 'ticket.updated'; run_id: string; data: Ticket };

export interface ProviderInfo {
  architect: string;
  worker: string;
  worker_concurrency: number;
  max_attempts: number;
}

export const isTerminal = (status: RunStatus): boolean =>
  status === 'completed' || status === 'failed';
