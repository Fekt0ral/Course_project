from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import OperationalError, TimeoutError
from sqlalchemy.orm import Session

from service import database, scoring
from service.auth import check_token, login
from service.schemas import Deleted, Health, Info, Loan, Prediction, Token

app = FastAPI(
    docs_url=None,
    title="Оценка риска списания займа",
    description="Для очистки истории нажмите Authorize и введите API_USERNAME и API_PASSWORD. JWT действует 30 минут.",
)
Database = Annotated[Session, Depends(database.get_session)]
app.mount("/swagger", StaticFiles(directory=Path(__file__).with_name("swagger")))


unavailable = {503: {"description": "История недоступна"}}


@app.exception_handler(OperationalError)
@app.exception_handler(TimeoutError)
async def database_unavailable(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "История недоступна"})


@app.get("/docs", include_in_schema=False)
def docs() -> HTMLResponse:
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title=f"{app.title} - Swagger UI",
        swagger_js_url="/swagger/swagger-ui-bundle.js",
        swagger_css_url="/swagger/swagger-ui.css",
        swagger_favicon_url="/swagger/favicon-32x32.png",
    )


@app.get("/info", summary="Описание модели")
def info() -> Info:
    return Info(
        description="Вероятность списания выданного займа LendingClub на 36 месяцев",
        model="CatBoost",
        trees=scoring.model.tree_count_,
    )


@app.get(
    "/health",
    summary="Проверка готовности сервиса",
    responses=unavailable,
)
def health(session: Database) -> Health:
    database.check_history(session)
    return Health(status="ok")


@app.post(
    "/token", summary="Получить JWT", responses={401: {"description": "Неверные учетные данные"}}
)
def token(form: Annotated[OAuth2PasswordRequestForm, Depends()]) -> Token:
    return Token(access_token=login(form.username, form.password))


@app.post(
    "/forward", status_code=201, responses=unavailable, summary="Оценить риск и сохранить результат"
)
def forward(loan: Loan, session: Database) -> Prediction:
    """Принимает одну очищенную запись EDA. probability — вероятность Charged Off от 0 до 1."""
    record = database.save_prediction(session, scoring.predict(loan), scoring.model_id)
    return Prediction.model_validate(record)


@app.get(
    "/history",
    summary="История прогнозов от новых к старым",
    responses={**unavailable, 400: {"description": "Неверный диапазон риска"}},
)
def history(
    session: Database,
    min_risk: float = Query(0, ge=0, le=1),
    max_risk: float = Query(1, ge=0, le=1),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> list[Prediction]:
    if min_risk > max_risk:
        raise HTTPException(400, "min_risk больше max_risk")
    records = database.get_history(session, min_risk, max_risk, limit, offset)
    return [Prediction.model_validate(record) for record in records]


@app.delete(
    "/history",
    summary="Удалить всю историю прогнозов",
    dependencies=[Depends(check_token)],
    responses={
        **unavailable,
        401: {"description": "Нужен действующий JWT"},
        403: {"description": "Недостаточно прав"},
    },
)
def clear_history(session: Database) -> Deleted:
    return Deleted(deleted=database.clear_history(session))
