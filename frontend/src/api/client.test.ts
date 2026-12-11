import { run, ticket, ticketEvent } from '../test/fixtures';
import type { StreamEvent } from '../types';
import { HttpOrchestratorApi, type EventSourceLike } from './client';

class FakeEventSource implements EventSourceLike {
  onopen: EventSourceLike['onopen'] = null;
  onmessage: EventSourceLike['onmessage'] = null;
  onerror: EventSourceLike['onerror'] = null;
  readyState = 1;
  closed = false;

  constructor(readonly url: string) {}

  emit(event: StreamEvent) {
    this.onmessage?.(new MessageEvent('message', { data: JSON.stringify(event) }));
  }

  close() {
    this.closed = true;
  }
}

function setup() {
  const sources: FakeEventSource[] = [];
  const fetchImpl = vi.fn(
    async (_input: string, _init?: RequestInit) =>
      new Response(JSON.stringify(run()), { status: 202 }),
  );
  const api = new HttpOrchestratorApi('http://api', fetchImpl, (url) => {
    const source = new FakeEventSource(url);
    sources.push(source);
    return source;
  });
  return { api, fetchImpl, sources };
}

describe('HttpOrchestratorApi', () => {
  it('posts the task as JSON', async () => {
    const { api, fetchImpl } = setup();
    await expect(api.createRun('Do it')).resolves.toMatchObject({ id: 'r1' });
    const [url, init] = fetchImpl.mock.calls[0];
    expect(url).toBe('http://api/api/runs');
    expect(init?.method).toBe('POST');
    expect(JSON.parse(String(init?.body))).toEqual({ task: 'Do it' });
  });

  it('turns HTTP errors into rejections', async () => {
    const api = new HttpOrchestratorApi('', async () => new Response('', { status: 500 }));
    await expect(api.getConfig()).rejects.toThrow('GET /api/config failed with 500');
  });

  it('streams events and closes once the run is over', () => {
    const { api, sources } = setup();
    const received: StreamEvent[] = [];
    const onClosed = vi.fn();
    api.subscribe('r1', { onEvent: (e) => received.push(e), onClosed });
    const source = sources[0];
    expect(source.url).toBe('http://api/api/runs/r1/events');

    source.emit(ticketEvent(ticket({ status: 'done', column: 'done' })));
    expect(source.closed).toBe(false);

    source.emit({
      type: 'run.updated',
      run_id: 'r1',
      data: { id: 'r1', task: 't', status: 'completed', error: null },
    });
    expect(received).toHaveLength(2);
    expect(source.closed).toBe(true);
    expect(onClosed).toHaveBeenCalledTimes(1);
  });

  it('closes when the browser gives up reconnecting', () => {
    const { api, sources } = setup();
    const onError = vi.fn();
    const onClosed = vi.fn();
    api.subscribe('r1', { onEvent: () => undefined, onError, onClosed });
    const source = sources[0];

    source.onerror?.(new Event('error'));
    expect(onClosed).not.toHaveBeenCalled();

    source.readyState = 2;
    source.onerror?.(new Event('error'));
    expect(onError).toHaveBeenCalledTimes(2);
    expect(onClosed).toHaveBeenCalledTimes(1);
  });

  it('unsubscribe closes the stream only once', () => {
    const { api, sources } = setup();
    const onClosed = vi.fn();
    const unsubscribe = api.subscribe('r1', { onEvent: () => undefined, onClosed });
    unsubscribe();
    unsubscribe();
    expect(sources[0].closed).toBe(true);
    expect(onClosed).toHaveBeenCalledTimes(1);
  });
});
