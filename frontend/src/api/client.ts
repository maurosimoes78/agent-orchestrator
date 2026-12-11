import { isTerminal, type ProviderInfo, type Run, type StreamEvent } from '../types';

/** EventSource.CLOSED: the browser gave up and will not reconnect. */
const STREAM_CLOSED = 2;

/**
 * The narrow part of the browser EventSource the client uses (Interface
 * Segregation); tests inject a fake through the factory below.
 */
export interface EventSourceLike {
  readonly readyState: number;
  onopen: ((ev: Event) => unknown) | null;
  onmessage: ((ev: MessageEvent) => unknown) | null;
  onerror: ((ev: Event) => unknown) | null;
  close(): void;
}

export type EventSourceFactory = (url: string) => EventSourceLike;
export type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

export interface RunStreamHandlers {
  onEvent(event: StreamEvent): void;
  onOpen?(): void;
  onError?(): void;
  onClosed?(): void;
}

export interface OrchestratorApi {
  getConfig(): Promise<ProviderInfo>;
  createRun(task: string): Promise<Run>;
  subscribe(runId: string, handlers: RunStreamHandlers): () => void;
}

export class HttpOrchestratorApi implements OrchestratorApi {
  constructor(
    private readonly baseUrl = '',
    private readonly fetchImpl: FetchLike = (input, init) => fetch(input, init),
    private readonly openStream: EventSourceFactory = (url) => new EventSource(url),
  ) {}

  getConfig(): Promise<ProviderInfo> {
    return this.request<ProviderInfo>('/api/config');
  }

  createRun(task: string): Promise<Run> {
    return this.request<Run>('/api/runs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ task }),
    });
  }

  subscribe(runId: string, handlers: RunStreamHandlers): () => void {
    const source = this.openStream(`${this.baseUrl}/api/runs/${encodeURIComponent(runId)}/events`);
    let closed = false;
    const close = () => {
      if (!closed) {
        closed = true;
        source.close();
        handlers.onClosed?.();
      }
    };
    source.onopen = () => handlers.onOpen?.();
    source.onerror = () => {
      handlers.onError?.();
      // Transient errors are retried by the browser; a 404 or a refused
      // connection is final, and the board must not wait for it forever.
      if (source.readyState === STREAM_CLOSED) close();
    };
    source.onmessage = (message) => {
      const event = JSON.parse(String(message.data)) as StreamEvent;
      handlers.onEvent(event);
      // The server ends the stream once the run is over; closing here stops
      // EventSource from reconnecting and replaying it forever.
      if (event.type !== 'ticket.updated' && isTerminal(event.data.status)) {
        close();
      }
    };
    return close;
  }

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const response = await this.fetchImpl(`${this.baseUrl}${path}`, init);
    if (!response.ok) {
      throw new Error(`${init?.method ?? 'GET'} ${path} failed with ${response.status}`);
    }
    return (await response.json()) as T;
  }
}
