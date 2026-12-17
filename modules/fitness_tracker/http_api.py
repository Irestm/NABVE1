from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from core.api.persisted import require_persisted
from core.logger import get_logger
from core.models import (
    FitnessBioProfileResponse,
    FitnessBioProfileUpdateRequest,
    FitnessChatRequest,
    FitnessChatResponse,
    FitnessGoalCreateRequest,
    FitnessGoalResponse,
    FitnessMealResponse,
    FitnessMealTextRequest,
    FitnessMeasurementCreateRequest,
    FitnessMeasurementResponse,
    FitnessProgressPhotoResponse,
    FitnessWeightHistoryEntryResponse,
)
from modules.fitness_tracker import calculations as fitness_calculations
from modules.fitness_tracker import fitness_chat
from modules.fitness_tracker import meal_analyzer as fitness_meal_analyzer
from modules.fitness_tracker import progress_photos as fitness_progress_photos
from modules.fitness_tracker import service_layer as fitness_service_layer
from modules.fitness_tracker.domain import BioProfileSnapshot as FitnessBioProfileSnapshot
from modules.fitness_tracker.domain import BodyMeasurement as FitnessBodyMeasurement
from modules.fitness_tracker.domain import Goal as FitnessGoal
from modules.fitness_tracker.domain import GoalType as FitnessGoalType
from modules.fitness_tracker.domain import MealLogEntry as FitnessMealLogEntry

logger = get_logger(__name__)
router = APIRouter()


def _fitness_bio_profile_response(snapshot: FitnessBioProfileSnapshot) -> FitnessBioProfileResponse:
    assert snapshot.updated_at is not None
    category = fitness_calculations.get_bmi_category(snapshot.bmi, snapshot.sex) if snapshot.bmi is not None else None
    return FitnessBioProfileResponse(
        sex=snapshot.sex,
        age=snapshot.age,
        height_cm=snapshot.height_cm,
        weight_kg=snapshot.weight_kg,
        bmi=snapshot.bmi,
        bmi_category=category,
        updated_at=snapshot.updated_at.isoformat(),
    )


def _fitness_measurement_response(measurement: FitnessBodyMeasurement) -> FitnessMeasurementResponse:
    assert measurement.id is not None
    assert measurement.recorded_at is not None
    return FitnessMeasurementResponse(
        id=measurement.id,
        body_part=measurement.body_part,
        value_cm=measurement.value_cm,
        recorded_at=measurement.recorded_at.isoformat(),
    )


def _fitness_goal_response(goal: FitnessGoal) -> FitnessGoalResponse:
    assert goal.id is not None
    assert goal.created_at is not None
    return FitnessGoalResponse(
        id=goal.id,
        goal_type=goal.goal_type.value,
        description=goal.description,
        target_value=goal.target_value,
        unit=goal.unit,
        deadline=goal.deadline.isoformat() if goal.deadline else None,
        created_at=goal.created_at.isoformat(),
        achieved_at=goal.achieved_at.isoformat() if goal.achieved_at else None,
    )


def _fitness_meal_response(entry: FitnessMealLogEntry) -> FitnessMealResponse:
    assert entry.id is not None
    assert entry.logged_at is not None
    return FitnessMealResponse(
        id=entry.id,
        description=entry.description,
        estimated_calories=entry.estimated_calories,
        protein_g=entry.protein_g,
        fat_g=entry.fat_g,
        carbs_g=entry.carbs_g,
        confidence=entry.confidence,
        source=entry.source,
        has_photo=entry.photo_path is not None,
        logged_at=entry.logged_at.isoformat(),
    )


@router.get("/api/fitness/profile", response_model=FitnessBioProfileResponse | None)
async def get_fitness_profile() -> FitnessBioProfileResponse | None:
    profile = await asyncio.to_thread(fitness_service_layer.get_current_bio_profile)
    return _fitness_bio_profile_response(profile) if profile is not None else None


@router.post("/api/fitness/profile", response_model=FitnessBioProfileResponse)
async def update_fitness_profile(request: FitnessBioProfileUpdateRequest) -> FitnessBioProfileResponse:
    snapshot = await asyncio.to_thread(
        fitness_service_layer.update_bio_profile,
        sex=request.sex,
        age=request.age,
        height_cm=request.height_cm,
        weight_kg=request.weight_kg,
    )
    return _fitness_bio_profile_response(snapshot)


@router.get("/api/fitness/weight_history", response_model=list[FitnessWeightHistoryEntryResponse])
async def get_fitness_weight_history() -> list[FitnessWeightHistoryEntryResponse]:
    history = await asyncio.to_thread(fitness_service_layer.list_weight_history)
    return [
        FitnessWeightHistoryEntryResponse(
            weight_kg=require_persisted(entry.weight_kg, "weight_kg"),
            recorded_at=require_persisted(entry.updated_at, "updated_at").isoformat(),
        )
        for entry in history
    ]


@router.get("/api/fitness/measurements", response_model=list[FitnessMeasurementResponse])
async def list_fitness_measurements(body_part: str | None = None) -> list[FitnessMeasurementResponse]:
    measurements = await asyncio.to_thread(fitness_service_layer.list_measurements, body_part)
    return [_fitness_measurement_response(m) for m in measurements]


@router.post("/api/fitness/measurements", response_model=FitnessMeasurementResponse)
async def add_fitness_measurement(request: FitnessMeasurementCreateRequest) -> FitnessMeasurementResponse:
    measurement = await asyncio.to_thread(fitness_service_layer.add_measurement, request.body_part, request.value_cm)
    return _fitness_measurement_response(measurement)


@router.get("/api/fitness/goals", response_model=list[FitnessGoalResponse])
async def list_fitness_goals() -> list[FitnessGoalResponse]:
    goals = await asyncio.to_thread(fitness_service_layer.list_goals)
    return [_fitness_goal_response(goal) for goal in goals]


@router.post("/api/fitness/goals", response_model=FitnessGoalResponse)
async def add_fitness_goal(request: FitnessGoalCreateRequest) -> FitnessGoalResponse:
    try:
        goal_type = FitnessGoalType(request.goal_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unknown goal_type: {request.goal_type}") from None
    deadline = date.fromisoformat(request.deadline) if request.deadline else None
    goal = await asyncio.to_thread(
        fitness_service_layer.add_goal, goal_type, request.description, request.target_value, request.unit, deadline
    )
    return _fitness_goal_response(goal)


@router.delete("/api/fitness/goals/{goal_id}")
async def delete_fitness_goal(goal_id: int) -> dict[str, bool]:
    deleted = await asyncio.to_thread(fitness_service_layer.delete_goal, goal_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Goal not found")
    return {"deleted": True}


@router.get("/api/fitness/meals", response_model=list[FitnessMealResponse])
async def list_fitness_meals(limit: int | None = None) -> list[FitnessMealResponse]:
    meals = await asyncio.to_thread(fitness_service_layer.list_meals, limit)
    return [_fitness_meal_response(meal) for meal in meals]


@router.post("/api/fitness/meals/text", response_model=FitnessMealResponse)
async def log_fitness_meal_text(request: FitnessMealTextRequest) -> FitnessMealResponse:
    try:
        analysis = await fitness_meal_analyzer.estimate_from_text(request.description, request.grams)
    except fitness_meal_analyzer.MealAnalysisError as exc:
        entry = await asyncio.to_thread(fitness_service_layer.log_meal, request.description, None, "low", "manual")
        logger.warning("Fitness meal text analysis failed, logged without an estimate: %s", exc)
        return _fitness_meal_response(entry)

    macros = analysis["macros"]
    entry = await asyncio.to_thread(
        fitness_service_layer.log_meal,
        analysis["description"],
        analysis["estimated_calories"],
        analysis["confidence"],
        "text",
        macros.get("protein_g"),
        macros.get("fat_g"),
        macros.get("carbs_g"),
    )
    return _fitness_meal_response(entry)


@router.post("/api/fitness/meals/photo", response_model=FitnessMealResponse)
async def log_fitness_meal_photo(photo: UploadFile = File(...), note: str | None = Form(None)) -> FitnessMealResponse:
    data = await photo.read()
    suffix = Path(photo.filename or "").suffix or ".jpg"
    saved_path = await asyncio.to_thread(fitness_progress_photos.save_photo_bytes, data, suffix)

    try:
        analysis = await fitness_meal_analyzer.estimate_from_photo(saved_path)
    except fitness_meal_analyzer.MealAnalysisError as exc:
        entry = await asyncio.to_thread(
            fitness_service_layer.log_meal, note or "Фото еды", None, "low", "photo", None, None, None, str(saved_path)
        )
        logger.warning("Fitness meal photo analysis failed, logged without an estimate: %s", exc)
        return _fitness_meal_response(entry)

    macros = analysis["macros"]
    entry = await asyncio.to_thread(
        fitness_service_layer.log_meal,
        analysis["description"],
        analysis["estimated_calories"],
        analysis["confidence"],
        "photo",
        macros.get("protein_g"),
        macros.get("fat_g"),
        macros.get("carbs_g"),
        str(saved_path),
    )
    return _fitness_meal_response(entry)


@router.get("/api/fitness/meals/{meal_id}/photo")
async def get_fitness_meal_photo(meal_id: int) -> FileResponse:
    meals = await asyncio.to_thread(fitness_service_layer.list_meals)
    entry = next((m for m in meals if m.id == meal_id), None)
    if entry is None or not entry.photo_path or not Path(entry.photo_path).is_file():
        raise HTTPException(status_code=404, detail="Meal photo not found")
    return FileResponse(entry.photo_path)


@router.delete("/api/fitness/meals/{meal_id}")
async def delete_fitness_meal(meal_id: int) -> dict[str, bool]:
    deleted = await asyncio.to_thread(fitness_service_layer.delete_meal, meal_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Meal not found")
    return {"deleted": True}


@router.get("/api/fitness/progress_photos", response_model=list[FitnessProgressPhotoResponse])
async def list_fitness_progress_photos() -> list[FitnessProgressPhotoResponse]:
    photos = await asyncio.to_thread(fitness_service_layer.list_progress_photos)
    return [
        FitnessProgressPhotoResponse(
            id=require_persisted(p.id, "progress photo id"),
            note=p.note,
            taken_at=require_persisted(p.taken_at, "taken_at").isoformat(),
        )
        for p in photos
    ]


@router.post("/api/fitness/progress_photos", response_model=FitnessProgressPhotoResponse)
async def add_fitness_progress_photo(
    photo: UploadFile = File(...), note: str | None = Form(None)
) -> FitnessProgressPhotoResponse:
    data = await photo.read()
    suffix = Path(photo.filename or "").suffix or ".jpg"
    saved_path = await asyncio.to_thread(fitness_progress_photos.save_photo_bytes, data, suffix)
    record = await asyncio.to_thread(fitness_service_layer.add_progress_photo, str(saved_path), note)
    return FitnessProgressPhotoResponse(
        id=require_persisted(record.id, "progress photo id"),
        note=record.note,
        taken_at=require_persisted(record.taken_at, "taken_at").isoformat(),
    )


@router.get("/api/fitness/progress_photos/{photo_id}/file")
async def get_fitness_progress_photo_file(photo_id: int) -> FileResponse:
    photos = await asyncio.to_thread(fitness_service_layer.list_progress_photos)
    record = next((p for p in photos if p.id == photo_id), None)
    if record is None or not Path(record.file_path).is_file():
        raise HTTPException(status_code=404, detail="Progress photo not found")
    return FileResponse(record.file_path)


@router.delete("/api/fitness/progress_photos/{photo_id}")
async def delete_fitness_progress_photo(photo_id: int) -> dict[str, bool]:
    photos = await asyncio.to_thread(fitness_service_layer.list_progress_photos)
    record = next((p for p in photos if p.id == photo_id), None)
    deleted = await asyncio.to_thread(fitness_service_layer.delete_progress_photo, photo_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Progress photo not found")
    if record is not None:
        await asyncio.to_thread(fitness_progress_photos.delete_photo_file, record.file_path)
    return {"deleted": True}


@router.post("/api/fitness/chat", response_model=FitnessChatResponse)
async def fitness_chat_message(request: FitnessChatRequest) -> FitnessChatResponse:
    try:
        reply = await fitness_chat.answer_question(request.text)
    except fitness_chat.FitnessChatError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return FitnessChatResponse(reply=reply)
