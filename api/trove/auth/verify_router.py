from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pymongo.asynchronous.database import AsyncDatabase

from trove.auth.models import (
    LoginResponse,
    ResendRequest,
    VerifyRequest,
)
from trove.auth.service import (
    SESSION_SECONDS,
    create_session,
    limit_attempts,
    require_csrf_header,
    set_session_cookie,
)
from trove.auth.verification import check_code, resend_code
from trove.core.database import get_database
from trove.notifications.service import notify_verification_code, notify_welcome

router = APIRouter(prefix="/auth", tags=["Verification"])


@router.post("/verify", response_model=LoginResponse)
async def verify(
    data: VerifyRequest,
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    database: AsyncDatabase = Depends(get_database),
) -> LoginResponse:
    """Confirm an email address with the 6-digit code we sent. Signs the member in, as POST /auth/login does."""
    require_csrf_header(request)
    await limit_attempts(request, database, "verify", limit=10, seconds=900)
    user_id = await check_code(database, data.email, data.code, datetime.now(UTC))
    if user_id is None:
        raise HTTPException(
            status_code=400, detail="That code isn't right, or it has expired. You can ask for a new one."
        )
    user = await database.users.find_one({"_id": user_id}, {"first_name": 1})
    background_tasks.add_task(notify_welcome, database, user_id, user["first_name"])
    token = await create_session(database, user_id)
    set_session_cookie(response, token)
    return LoginResponse(access_token=token, expires_in=SESSION_SECONDS)


@router.post("/verify/resend", status_code=204, response_class=Response)
async def resend(
    data: ResendRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    database: AsyncDatabase = Depends(get_database),
) -> Response:
    """Send a new code. Answers the same whether or not the email has an account, and at most one a minute."""
    await limit_attempts(request, database, "resend", limit=5, seconds=3600)
    sent = await resend_code(database, data.email, datetime.now(UTC))
    if sent is not None:
        user_id, code = sent
        background_tasks.add_task(notify_verification_code, database, user_id, code, data.email)
    return Response(status_code=204)
