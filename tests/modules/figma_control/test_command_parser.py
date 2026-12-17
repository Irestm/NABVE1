from __future__ import annotations

import asyncio

import pytest

from modules.figma_control import command_parser


@pytest.fixture(autouse=True)
def _reset_session_state():
    command_parser.session_state.last_selected_layer = None
    yield
    command_parser.session_state.last_selected_layer = None


def _parse(text: str) -> command_parser.ParsedFigmaCommand | None:
    return asyncio.run(command_parser.parse_command(text))


def test_create_rectangle_parses_dimensions():
    parsed = _parse("создай прямоугольник 100 на 200")
    assert parsed == command_parser.ParsedFigmaCommand(action="create_rectangle", params={"width": 100, "height": 200})


def test_create_rectangle_with_color():
    parsed = _parse("создай красный прямоугольник 100 на 200")
    assert parsed is not None
    assert parsed.action == "create_rectangle"
    assert parsed.params["fill_color"] == "#FF0000"


def test_create_frame_with_name():
    parsed = _parse("создай фрейм 300 на 400 с именем Главный экран")
    assert parsed == command_parser.ParsedFigmaCommand(
        action="create_frame", params={"width": 300, "height": 400, "name": "главный экран"}
    )


def test_select_layer_by_name():
    parsed = _parse("выдели слой Кнопка")
    assert parsed == command_parser.ParsedFigmaCommand(action="select_layer", params={"layer_name": "кнопка"})


def test_select_layer_updates_available_for_context():
    command_parser.session_state.last_selected_layer = "кнопка"
    assert command_parser.session_state.last_selected_layer == "кнопка"


def test_change_color_uses_last_selected_layer_when_no_explicit_name():
    command_parser.session_state.last_selected_layer = "кнопка"
    parsed = _parse("сделай его красным")
    assert parsed == command_parser.ParsedFigmaCommand(
        action="change_color", params={"layer_name": "кнопка", "color": "#FF0000"}
    )


def test_change_color_with_explicit_layer_name():
    parsed = _parse("покрась слой Кнопка в синий")
    assert parsed == command_parser.ParsedFigmaCommand(
        action="change_color", params={"layer_name": "кнопка", "color": "#0000FF"}
    )


def test_change_color_without_any_known_layer_returns_none(monkeypatch):
    monkeypatch.setattr(command_parser, "candidate_chain", lambda text: [])
    parsed = _parse("сделай его красным")
    assert parsed is None


def test_align_left():
    parsed = _parse("выровняй по левому краю")
    assert parsed == command_parser.ParsedFigmaCommand(action="align", params={"alignment": "left"})


def test_group_selection():
    parsed = _parse("сгруппируй выделенное")
    assert parsed == command_parser.ParsedFigmaCommand(action="group_selection", params={})


def test_delete_layer():
    parsed = _parse("удали слой Кнопка")
    assert parsed == command_parser.ParsedFigmaCommand(action="delete_layer", params={"layer_name": "кнопка"})


def test_undo_and_redo():
    assert _parse("отмени") == command_parser.ParsedFigmaCommand(action="undo", params={})
    assert _parse("повтори") == command_parser.ParsedFigmaCommand(action="redo", params={})


def test_unrecognized_text_falls_through_to_none_when_ai_unavailable(monkeypatch):
    async def _raise(*_args, **_kwargs):
        raise RuntimeError("no adapters available in tests")

    class _FailingAdapter:
        name = "fake"
        send_prompt = staticmethod(_raise)

    monkeypatch.setattr(command_parser, "candidate_chain", lambda text: [_FailingAdapter()])
    parsed = _parse("расскажи мне анекдот")
    assert parsed is None


@pytest.mark.parametrize(
    ("text", "action", "params"),
    [
        ("створи прямокутник 100 на 200", "create_rectangle", {"width": 100, "height": 200}),
        (
            "Створи у фігмі червоний прямокутник 100х200.",
            "create_rectangle",
            {"width": 100, "height": 200, "fill_color": "#FF0000"},
        ),
        ("створи фрейм 300 на 400", "create_frame", {"width": 300, "height": 400}),
        (
            "створи фрейм 300 на 400 з ім'ям Головний екран.",
            "create_frame",
            {"width": 300, "height": 400, "name": "головний екран"},
        ),
        (
            "створи фрейм 300 на 400 з назвою Меню",
            "create_frame",
            {"width": 300, "height": 400, "name": "меню"},
        ),
        ("додай текст зі словами Привіт", "create_text", {"content": "привіт"}),
        ("виділи шар Кнопка", "select_layer", {"layer_name": "кнопка"}),
        ("Виділи у Figma шар Кнопка.", "select_layer", {"layer_name": "кнопка"}),
        ("фігма, видали шар Кнопка", "delete_layer", {"layer_name": "кнопка"}),
        ("перемісти шар Кнопка на 10, 20", "move_layer", {"layer_name": "кнопка", "x": 10, "y": 20}),
        (
            "зміни розмір шару Кнопка на 50 на 60",
            "resize_layer",
            {"layer_name": "кнопка", "width": 50, "height": 60},
        ),
        ("пофарбуй шар Кнопка в синій", "change_color", {"layer_name": "кнопка", "color": "#0000FF"}),
        (
            "пофарбуй шар Червона кнопка у білий колір",
            "change_color",
            {"layer_name": "червона кнопка", "color": "#FFFFFF"},
        ),
        ("зроби шар Кнопка жовтим", "change_color", {"layer_name": "кнопка", "color": "#FFFF00"}),
        ("згрупуй виділене у фігмі", "group_selection", {}),
        ("вирівняй по лівому краю", "align", {"alignment": "left"}),
        ("вирівняй за правим краєм", "align", {"alignment": "right"}),
        ("вирівняй по центру по вертикалі", "align", {"alignment": "center_vertical"}),
        ("вирівняй по центру", "align", {"alignment": "center_horizontal"}),
        ("експортуй виділення в svg", "export_selection", {"format": "SVG"}),
        ("експортуй шар", "export_selection", {"format": "PNG"}),
        ("скасуй у фігмі", "undo", {}),
        ("повтори у фігмі", "redo", {}),
    ],
)
def test_ukrainian_phrases(text: str, action: str, params: dict[str, object]) -> None:
    assert _parse(text) == command_parser.ParsedFigmaCommand(action=action, params=params)


@pytest.mark.parametrize("text", ["зроби його рожевим", "пофарбуй у рожевий", "сделай его розовым"])
def test_color_goes_to_the_remembered_layer(text: str) -> None:
    command_parser.session_state.last_selected_layer = "кнопка"
    assert _parse(text) == command_parser.ParsedFigmaCommand(
        action="change_color", params={"layer_name": "кнопка", "color": "#FFC0CB"}
    )


def test_russian_layer_name_has_no_figma_mention_or_full_stop() -> None:
    assert _parse("Выдели слой Кнопка в фигме.") == command_parser.ParsedFigmaCommand(
        action="select_layer", params={"layer_name": "кнопка"}
    )
