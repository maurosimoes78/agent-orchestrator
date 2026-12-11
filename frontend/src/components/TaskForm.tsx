import { useState, type FormEvent } from 'react';

const EXAMPLE =
  'Build a URL shortener. Store links in SQLite. Expose a REST API. Add rate limiting. Write tests';

export function TaskForm({ onSubmit, busy }: { onSubmit(task: string): void; busy: boolean }) {
  const [task, setTask] = useState(EXAMPLE);
  const trimmed = task.trim();

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (trimmed.length >= 3) onSubmit(trimmed);
  };

  return (
    <form className="task-form" onSubmit={submit}>
      <label htmlFor="task">Task for the architect</label>
      <textarea id="task" rows={3} value={task} onChange={(e) => setTask(e.target.value)} />
      <button type="submit" disabled={busy || trimmed.length < 3}>
        {busy ? 'Running…' : 'Plan & dispatch'}
      </button>
    </form>
  );
}
