from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException

from core.models import (
    TelegramAccountResponse,
    TelegramContactRequest,
    TelegramContactResponse,
    TelegramCredentialsRequest,
    TelegramCredentialsStatusResponse,
    TelegramLoginCodeRequest,
    TelegramLoginCodeResponse,
    TelegramLoginPasswordRequest,
    TelegramLoginStartRequest,
    TelegramLoginStartResponse,
)
from core.secret_store import SecretStoreUnavailableError
from modules.messaging import service_layer as messaging_service_layer
from modules.messaging.uow import MessagingUnitOfWork
from modules.telegram_userbot import login as telegram_login
from modules.telegram_userbot import service_layer as telegram_service_layer

router = APIRouter()


def _telegram_account_response(account) -> TelegramAccountResponse:
    assert account.id is not None
    return TelegramAccountResponse(
        id=account.id,
        label=account.label,
        phone_number=account.phone_number,
        connected=telegram_service_layer.is_account_connected(account.id),
    )


@router.get("/api/telegram/credentials", response_model=TelegramCredentialsStatusResponse)
async def get_telegram_credentials_status() -> TelegramCredentialsStatusResponse:
    return TelegramCredentialsStatusResponse(configured=telegram_login.get_app_credentials() is not None)


@router.post("/api/telegram/credentials", response_model=TelegramCredentialsStatusResponse)
async def save_telegram_credentials(request: TelegramCredentialsRequest) -> TelegramCredentialsStatusResponse:
    try:
        telegram_login.store_app_credentials(request.api_id, request.api_hash)
    except SecretStoreUnavailableError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return TelegramCredentialsStatusResponse(configured=True)


@router.get("/api/telegram/accounts", response_model=list[TelegramAccountResponse])
async def list_telegram_accounts() -> list[TelegramAccountResponse]:
    accounts = await asyncio.to_thread(telegram_service_layer.list_accounts)
    return [_telegram_account_response(a) for a in accounts]


@router.delete("/api/telegram/accounts/{account_id}")
async def delete_telegram_account(account_id: int) -> dict[str, bool]:
    removed = await telegram_service_layer.remove_account(account_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Account not found")
    return {"deleted": True}


@router.post("/api/telegram/accounts/login/start", response_model=TelegramLoginStartResponse)
async def start_telegram_login(request: TelegramLoginStartRequest) -> TelegramLoginStartResponse:
    try:
        token = await telegram_service_layer.start_account_login(request.label, request.phone_number)
    except (telegram_service_layer.TelegramAccountLimitError, telegram_login.TelegramLoginError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return TelegramLoginStartResponse(token=token)


@router.post("/api/telegram/accounts/login/code", response_model=TelegramLoginCodeResponse)
async def submit_telegram_login_code(request: TelegramLoginCodeRequest) -> TelegramLoginCodeResponse:
    try:
        needs_password, account = await telegram_service_layer.submit_login_code(request.token, request.code)
    except telegram_login.TelegramLoginError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return TelegramLoginCodeResponse(
        needs_password=needs_password,
        account=_telegram_account_response(account) if account is not None else None,
    )


@router.post("/api/telegram/accounts/login/password", response_model=TelegramAccountResponse)
async def submit_telegram_login_password(request: TelegramLoginPasswordRequest) -> TelegramAccountResponse:
    try:
        account = await telegram_service_layer.submit_login_password(request.token, request.password)
    except telegram_login.TelegramLoginError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _telegram_account_response(account)


@router.get("/api/telegram/contacts", response_model=list[TelegramContactResponse])
async def list_telegram_contacts() -> list[TelegramContactResponse]:
    contacts = await asyncio.to_thread(telegram_service_layer.list_watched_contacts)
    return [TelegramContactResponse(id=c.id, identifier=c.identifier, note=c.note) for c in contacts if c.id]


@router.post("/api/telegram/contacts", response_model=TelegramContactResponse)
async def add_telegram_contact(request: TelegramContactRequest) -> TelegramContactResponse:
    try:
        contact_id = await asyncio.to_thread(
            telegram_service_layer.add_watched_contact, request.identifier, request.note
        )
    except telegram_service_layer.WatchedContactLimitError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return TelegramContactResponse(id=contact_id, identifier=request.identifier, note=request.note)


@router.delete("/api/telegram/contacts/{contact_id}")
async def delete_telegram_contact(contact_id: int) -> dict[str, bool]:
    removed = await asyncio.to_thread(messaging_service_layer.remove_watched_contact, MessagingUnitOfWork(), contact_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Contact not found")
    return {"deleted": True}
