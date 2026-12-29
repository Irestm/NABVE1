from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.i18n import t
from core.request_types import CleanText, RowId
from modules.flashcards import game, library, messages, speech
from modules.flashcards.domain import FlashcardsError, NotFoundError, StaleGameError
from modules.flashcards.game import GameMode
from modules.flashcards.library import AddResult, ImportStatus, SetSummary
from modules.flashcards.play import Action, ActionName, Side
from modules.flashcards.prompt import set_prompt
from modules.flashcards.streak import StreakStatus
from modules.flashcards.text import MAX_TERMS, VOICE_LANGUAGES
from modules.flashcards.views import GameModel, WordModel, game_model

router = APIRouter(prefix="/api/flashcards", tags=["flashcards"])

MAX_TEXT_CHARS = 1_000_000
MAX_ANSWER_CHARS = 1000


class SetSummaryModel(BaseModel):
    id: int
    title: str
    lang: str | None
    total: int
    learned: int
    percent: int
    paused_percent: int | None


class StreakModel(BaseModel):
    days: int
    status: StreakStatus
    filled: int
    achievements: list[str]
    note: str | None


class OverviewModel(BaseModel):
    sets: list[SetSummaryModel]
    problem_count: int
    streak: StreakModel
    max_sets: int
    max_terms: int
    voice_languages: list[str]


class SetWordModel(WordModel):
    learned: bool


class PartsModel(BaseModel):
    learn: int
    test: int
    match: int


class SetDetailsModel(BaseModel):
    summary: SetSummaryModel
    parts: PartsModel
    words: list[SetWordModel]


class CreateSetRequest(BaseModel):
    title: CleanText = Field(max_length=1000)
    text: CleanText = Field(max_length=MAX_TEXT_CHARS)
    lang: str | None = None


class TextRequest(BaseModel):
    text: CleanText = Field(max_length=MAX_TEXT_CHARS)


class LanguageRequest(BaseModel):
    lang: str | None


class AddResultModel(BaseModel):
    set_id: int
    added: int
    skipped: int
    bad_lines: list[int]


class ImportedSetModel(BaseModel):
    title: str
    status: ImportStatus
    set_id: int | None
    added: int
    skipped: int
    bad_lines: int


class MergePreviewRequest(BaseModel):
    set_ids: list[RowId] = Field(max_length=library.MAX_SETS)


class MergeRequest(MergePreviewRequest):
    title: CleanText | None = Field(default=None, max_length=1000)


class MergePreviewModel(BaseModel):
    title: str
    total: int


class SetIdModel(BaseModel):
    set_id: int


class PromptModel(BaseModel):
    text: str


class SpeechModel(BaseModel):
    audio_base64: str
    mime: str


class StartGameRequest(BaseModel):
    mode: GameMode
    set_id: RowId = 0


class ActionRequest(BaseModel):
    step: int
    action: ActionName
    index: int | None = None
    side: Side | None = None
    text: CleanText | None = Field(default=None, max_length=MAX_ANSWER_CHARS)


class PauseRequest(BaseModel):
    step: int


class PauseModel(BaseModel):
    percent: int | None


class DoneModel(BaseModel):
    done: bool = True


@contextmanager
def _http_errors() -> Iterator[None]:
    try:
        yield
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StaleGameError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except FlashcardsError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _summary_model(summary: SetSummary) -> SetSummaryModel:
    return SetSummaryModel(
        id=summary.item.id,
        title=summary.item.title,
        lang=summary.item.lang,
        total=summary.total,
        learned=summary.learned,
        percent=summary.percent,
        paused_percent=summary.paused_percent,
    )


def _add_result_model(result: AddResult) -> AddResultModel:
    return AddResultModel(**vars(result))


@router.get("/sets", response_model=OverviewModel)
async def get_overview() -> OverviewModel:
    overview = await asyncio.to_thread(library.overview)
    return OverviewModel(
        sets=[_summary_model(summary) for summary in overview.sets],
        problem_count=overview.problem_count,
        streak=StreakModel(**{**vars(overview.streak), "achievements": list(overview.streak.achievements)}),
        max_sets=library.MAX_SETS,
        max_terms=MAX_TERMS,
        voice_languages=list(VOICE_LANGUAGES),
    )


@router.post("/sets", response_model=AddResultModel)
async def create_set(request: CreateSetRequest) -> AddResultModel:
    with _http_errors():
        return _add_result_model(await asyncio.to_thread(library.create_set, request.title, request.text, request.lang))


@router.get("/sets/{set_id}", response_model=SetDetailsModel)
async def get_set(set_id: RowId) -> SetDetailsModel:
    with _http_errors():
        details = await asyncio.to_thread(library.set_details, set_id)
    return SetDetailsModel(
        summary=_summary_model(details.summary),
        parts=PartsModel(**details.parts),
        words=[
            SetWordModel(id=card.id, term=card.term, definition=card.definition, learned=card.learned)
            for card in details.cards
        ],
    )


@router.delete("/sets/{set_id}", response_model=DoneModel)
async def delete_set(set_id: RowId) -> DoneModel:
    with _http_errors():
        await asyncio.to_thread(library.delete_set, set_id)
    return DoneModel()


@router.post("/sets/{set_id}/terms", response_model=AddResultModel)
async def add_terms(set_id: RowId, request: TextRequest) -> AddResultModel:
    with _http_errors():
        return _add_result_model(await asyncio.to_thread(library.add_terms, set_id, request.text))


@router.put("/sets/{set_id}/language", response_model=DoneModel)
async def set_language(set_id: RowId, request: LanguageRequest) -> DoneModel:
    with _http_errors():
        await asyncio.to_thread(library.set_language, set_id, request.lang)
    return DoneModel()


@router.get("/prompt", response_model=PromptModel)
async def get_prompt() -> PromptModel:
    return PromptModel(text=set_prompt())


@router.post("/import", response_model=list[ImportedSetModel])
async def import_sets(request: TextRequest) -> list[ImportedSetModel]:
    with _http_errors():
        imported = await asyncio.to_thread(library.import_blocks, request.text)
    return [ImportedSetModel(**vars(item)) for item in imported]


@router.post("/merge/preview", response_model=MergePreviewModel)
async def preview_merge(request: MergePreviewRequest) -> MergePreviewModel:
    with _http_errors():
        plan = await asyncio.to_thread(library.preview_merge, request.set_ids)
    return MergePreviewModel(title=plan.title, total=len(plan.card_ids))


@router.post("/merge", response_model=SetIdModel)
async def merge_sets(request: MergeRequest) -> SetIdModel:
    with _http_errors():
        return SetIdModel(set_id=await asyncio.to_thread(library.merge_sets, request.set_ids, request.title))


@router.post("/cards/{card_id}/speech", response_model=SpeechModel)
async def speak_card(card_id: RowId) -> SpeechModel:
    with _http_errors():
        card = await asyncio.to_thread(library.card, card_id)
    spoken = await asyncio.to_thread(speech.speak, card.term, card.lang)
    if spoken is None:
        raise HTTPException(status_code=503, detail=t(messages.SPEECH_FAILED))
    return SpeechModel(audio_base64=spoken.audio_base64, mime=spoken.mime)


@router.get("/game", response_model=GameModel | None)
async def get_game() -> GameModel | None:
    turn = await asyncio.to_thread(game.current)
    return game_model(turn) if turn is not None else None


@router.post("/game", response_model=GameModel)
async def start_game(request: StartGameRequest) -> GameModel:
    with _http_errors():
        return game_model(await asyncio.to_thread(game.start, request.mode, request.set_id))


@router.delete("/game", response_model=DoneModel)
async def stop_game() -> DoneModel:
    await asyncio.to_thread(game.stop)
    return DoneModel()


@router.post("/game/problem-words", response_model=GameModel)
async def start_problem_words() -> GameModel:
    with _http_errors():
        return game_model(await asyncio.to_thread(game.start_problem_words))


@router.post("/game/resume/{set_id}", response_model=GameModel)
async def resume_game(set_id: RowId) -> GameModel:
    with _http_errors():
        return game_model(await asyncio.to_thread(game.resume, set_id))


@router.post("/game/actions", response_model=GameModel)
async def play_action(request: ActionRequest) -> GameModel:
    action = Action(name=request.action, index=request.index, side=request.side, text=request.text)
    with _http_errors():
        return game_model(await asyncio.to_thread(game.act, request.step, action))


@router.post("/game/pause", response_model=PauseModel)
async def pause_game(request: PauseRequest) -> PauseModel:
    with _http_errors():
        return PauseModel(percent=await asyncio.to_thread(game.pause, request.step))
