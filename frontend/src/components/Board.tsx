import { COLUMNS } from '../state/boardReducer';
import type { ColumnId, Ticket } from '../types';
import { TicketCard } from './TicketCard';

export function Board({ columns }: { columns: Record<ColumnId, Ticket[]> }) {
  return (
    <div className="board">
      {COLUMNS.map(({ id, title }) => (
        <section key={id} className="column" aria-label={title} data-column={id}>
          <h2 className="column__title">
            {title} <span className="column__count">{columns[id].length}</span>
          </h2>
          <div className="column__cards">
            {columns[id].map((ticket) => (
              <TicketCard key={ticket.id} ticket={ticket} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
