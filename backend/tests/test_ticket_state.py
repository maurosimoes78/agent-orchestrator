import pytest

from orchestrator.domain.ticket import Column, InvalidTransitionError, Ticket


def make_ticket(max_attempts: int = 2) -> Ticket:
    return Ticket(id="t1", title="Title", description="Desc", max_attempts=max_attempts)


def test_new_ticket_is_in_backlog() -> None:
    ticket = make_ticket()
    assert (ticket.status, ticket.column, ticket.attempts) == ("backlog", Column.BACKLOG, 0)


def test_happy_path_moves_through_every_column() -> None:
    ticket = make_ticket()
    seen = []
    ticket.start()
    seen.append(ticket.column)
    ticket.submit("result")
    seen.append(ticket.column)
    ticket.approve("ok")
    seen.append(ticket.column)

    assert seen == [Column.IN_PROGRESS, Column.REVIEW, Column.DONE]
    assert ticket.status == "done"
    assert ticket.is_terminal
    assert ticket.output == "result"
    assert ticket.attempts == 1


def test_reject_returns_to_in_progress_and_counts_attempt() -> None:
    ticket = make_ticket(max_attempts=2)
    ticket.start()
    ticket.submit("draft")
    ticket.reject("finish it")

    assert ticket.status == "in_progress"
    assert ticket.attempts == 2
    assert ticket.feedback == "finish it"


def test_reject_after_last_attempt_fails() -> None:
    ticket = make_ticket(max_attempts=1)
    ticket.start()
    ticket.submit("draft")
    ticket.reject("still wrong")

    assert ticket.status == "failed"
    assert ticket.column == Column.DONE
    assert ticket.is_terminal


@pytest.mark.parametrize(
    ("setup", "action"),
    [
        ([], lambda t: t.submit("x")),
        ([], lambda t: t.approve()),
        (["start"], lambda t: t.start()),
        (["start"], lambda t: t.approve()),
        (["start", "submit"], lambda t: t.submit("x")),
    ],
)
def test_illegal_transitions_are_refused(setup, action) -> None:
    ticket = make_ticket()
    for step in setup:
        ticket.start() if step == "start" else ticket.submit("out")
    with pytest.raises(InvalidTransitionError):
        action(ticket)


def test_terminal_states_refuse_everything() -> None:
    ticket = make_ticket()
    ticket.start()
    ticket.fail("boom")
    with pytest.raises(InvalidTransitionError):
        ticket.fail("again")
    with pytest.raises(InvalidTransitionError):
        ticket.start()


def test_to_dict_exposes_the_board_fields() -> None:
    data = make_ticket().to_dict()
    assert data["column"] == "backlog"
    assert set(data) >= {"id", "title", "status", "attempts", "output", "feedback"}
