import type { Ticket } from '../types';

export function TicketCard({ ticket }: { ticket: Ticket }) {
  const failed = ticket.status === 'failed';
  return (
    <article
      className={`card card--${ticket.status}`}
      data-testid={`ticket-${ticket.id}`}
      aria-label={ticket.title}
    >
      <header className="card__header">
        <h3 className="card__title">{ticket.title}</h3>
        <span className="card__badge" title="attempts">
          {ticket.attempts}/{ticket.max_attempts}
        </span>
      </header>
      {ticket.description && <p className="card__description">{ticket.description}</p>}
      {failed && <p className="card__failed">Failed</p>}
      {ticket.feedback && <p className="card__feedback">{ticket.feedback}</p>}
      {ticket.output && (
        <details className="card__output">
          <summary>Output</summary>
          <pre>{ticket.output}</pre>
        </details>
      )}
    </article>
  );
}
