from __future__ import annotations

from datetime import datetime

from core.dispatcher import CommandDispatcher
from core.i18n import Message, announcement_language, language_scope, t
from core.logger import get_logger
from core.message_bus import MessageBus
from core.models import CommandStatus
from core.voice.intent import Command
from modules.delayed_execution import messages as msg
from modules.delayed_execution.domain import DelayedCommand, DelayedCommandStatus
from modules.delayed_execution.events import DelayedCommandFinished
from modules.delayed_execution.uow import DelayedExecutionUnitOfWork

logger = get_logger(__name__)


def schedule(
    uow: DelayedExecutionUnitOfWork,
    command: Command,
    run_at: datetime,
    original_text: str,
    pre_confirmed: bool = False,
) -> int:
    with uow:
        new_id = uow.commands.add(
            DelayedCommand(
                command_name=command.name,
                command_params=dict(command.params),
                run_at=run_at,
                original_text=original_text,
                pre_confirmed=pre_confirmed,
            )
        )
        uow.commit()
    return new_id


def list_pending(uow: DelayedExecutionUnitOfWork) -> list[DelayedCommand]:
    with uow:
        return uow.commands.list_pending()


def cancel(uow: DelayedExecutionUnitOfWork, task_id: int) -> bool:
    with uow:
        cancelled = uow.commands.set_status(task_id, DelayedCommandStatus.CANCELLED)
        uow.commit()
    return cancelled


async def run_due(
    uow: DelayedExecutionUnitOfWork,
    dispatcher: CommandDispatcher,
    now: datetime | None = None,
    bus: MessageBus | None = None,
) -> int:
    """Fires every pending command whose run_at has arrived. Each is marked
    DONE/FAILED first (so a crash mid-dispatch can't replay it on the next
    poll) and dispatched through dispatch_preconfirmed when it was confirmed
    at schedule time — the timer has nobody to answer a confirmation prompt.
    A task overdue by more than OVERDUE_GRACE is marked SKIPPED instead of
    run. The user hears about every outcome through DelayedCommandFinished,
    published after all of them have run so that speaking delays none.
    Returns how many were handled, for the poller's log line."""
    now = now or datetime.now()
    with uow:
        pending = uow.commands.list_pending()
        missed = [task for task in pending if task.is_missed(now)]
        due = [task for task in pending if task.is_due(now) and not task.is_missed(now)]
        for task in missed:
            assert task.id is not None
            uow.commands.set_status(task.id, DelayedCommandStatus.SKIPPED)
            logger.warning(
                "Delayed command %s (%s) skipped: it was due at %s, %s ago",
                task.id,
                task.command_name,
                task.run_at.isoformat(),
                now - task.run_at,
            )
        for task in due:
            assert task.id is not None
            uow.commands.set_status(task.id, DelayedCommandStatus.DONE)
        uow.commit()

    outcomes: list[tuple[DelayedCommand, Message, str]] = [(task, msg.TASK_SKIPPED, "") for task in missed]
    for task in due:
        assert task.id is not None
        failed = False
        detail = ""
        try:
            with language_scope(announcement_language()):
                if task.pre_confirmed:
                    response = await dispatcher.dispatch_preconfirmed(task.command_name, task.command_params)
                else:
                    response = await dispatcher.dispatch(task.command_name, task.command_params)
            failed = response.status is not CommandStatus.EXECUTED
            detail = response.message if response.status is CommandStatus.FAILED else ""
            logger.info("Delayed command %s (%s) fired: status=%s", task.id, task.command_name, response.status.value)
        except Exception:
            logger.exception("Delayed command %s (%s) failed to fire", task.id, task.command_name)
            failed = True
        if failed:
            with uow:
                uow.commands.force_status(task.id, DelayedCommandStatus.FAILED)
                uow.commit()
        outcomes.append((task, msg.TASK_FAILED if failed else msg.TASK_DONE, detail))

    if bus is not None:
        for task, outcome, detail in outcomes:
            assert task.id is not None
            message = t(outcome, announcement_language(), text=task.original_text)
            await bus.publish(DelayedCommandFinished(task_id=task.id, message=f"{message} {detail}".strip()))

    return len(due) + len(missed)
