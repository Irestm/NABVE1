from __future__ import annotations

from core.main import app
from core.models import CommandDescriptor
from modules.hardware_adaptive.local_commands import shortlist


def test_the_prompt_for_a_local_model_stays_small() -> None:
    offered = shortlist(app.state.dispatcher.list_commands())

    assert sum(len(command.name) + len(command.description) for command in offered) < 12000
    assert {"open_app", "get_volume", "delete_folder", "delayed_list"} <= {command.name for command in offered}


def test_service_commands_are_not_offered() -> None:
    names = {command.name for command in shortlist(app.state.dispatcher.list_commands())}

    assert not names & {"password_get", "run_command", "ui_action", "wordpress_generate_fix"}


def test_a_long_description_is_cut_but_keeps_its_parameters() -> None:
    command = CommandDescriptor(name="x", dangerous=False, description=f"{'слово ' * 40}(path, sheet_name) и хвост")

    (short,) = shortlist([command])

    assert len(short.description) < 120
    assert short.description.endswith("(path, sheet_name)")
