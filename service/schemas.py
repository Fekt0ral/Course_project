import json
from datetime import date, datetime
from pathlib import Path
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeFloat,
    NonNegativeInt,
    PositiveFloat,
    field_validator,
    model_validator,
)


class Loan(BaseModel):
    """Очищенные признаки займа из EDA. Даты в формате ГГГГ-ММ-ДД."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        allow_inf_nan=False,
        json_schema_extra={
            "examples": [json.loads(Path(__file__).with_name("loan.json").read_text())]
        },
    )
    issue_d: date
    earliest_cr_line: date
    loan_amnt: PositiveFloat
    annual_inc: PositiveFloat
    dti: NonNegativeFloat
    fico_range_low: NonNegativeInt
    delinq_2yrs: NonNegativeInt
    inq_last_6mths: NonNegativeInt
    open_acc: NonNegativeInt
    pub_rec: NonNegativeInt
    revol_bal: NonNegativeFloat
    revol_util: NonNegativeFloat
    total_acc: NonNegativeInt
    acc_open_past_24mths: NonNegativeInt
    total_rev_hi_lim: NonNegativeFloat
    fico_range_high: NonNegativeInt
    mths_since_last_delinq: NonNegativeInt
    mths_since_last_record: NonNegativeInt
    mths_since_last_major_derog: NonNegativeInt
    acc_now_delinq: NonNegativeInt
    tot_cur_bal: NonNegativeFloat
    avg_cur_bal: NonNegativeFloat
    bc_open_to_buy: NonNegativeFloat
    bc_util: NonNegativeFloat
    mo_sin_old_il_acct: NonNegativeInt
    mo_sin_old_rev_tl_op: NonNegativeInt
    mo_sin_rcnt_rev_tl_op: NonNegativeInt
    mo_sin_rcnt_tl: NonNegativeFloat
    mort_acc: NonNegativeInt
    mths_since_recent_bc: NonNegativeInt
    mths_since_recent_bc_dlq: NonNegativeInt
    mths_since_recent_inq: NonNegativeInt
    mths_since_recent_revol_delinq: NonNegativeInt
    num_accts_ever_120_pd: NonNegativeInt
    num_actv_bc_tl: NonNegativeInt
    num_actv_rev_tl: NonNegativeInt
    num_bc_sats: NonNegativeInt
    num_bc_tl: NonNegativeFloat
    num_il_tl: NonNegativeInt
    num_op_rev_tl: NonNegativeInt
    num_rev_accts: NonNegativeInt
    num_rev_tl_bal_gt_0: NonNegativeInt
    num_sats: NonNegativeInt
    num_tl_120dpd_2m: NonNegativeInt
    num_tl_30dpd: NonNegativeInt
    num_tl_90g_dpd_24m: NonNegativeInt
    num_tl_op_past_12m: NonNegativeInt
    pct_tl_nvr_dlq: float = Field(ge=0, le=100)
    percent_bc_gt_75: float = Field(ge=0, le=100)
    pub_rec_bankruptcies: NonNegativeInt
    tot_hi_cred_lim: NonNegativeFloat
    total_bal_ex_mort: NonNegativeFloat
    total_bc_limit: NonNegativeFloat
    total_il_high_credit_limit: NonNegativeFloat
    mths_since_last_record_na: Literal[0, 1]
    mths_since_last_delinq_na: Literal[0, 1]
    mths_since_last_major_derog_na: Literal[0, 1]
    mths_since_recent_bc_dlq_na: Literal[0, 1]
    mths_since_recent_revol_delinq_na: Literal[0, 1]
    mths_since_recent_inq_na: Literal[0, 1]
    mths_since_recent_bc_na: Literal[0, 1]
    num_tl_120dpd_2m_na: Literal[0, 1]
    mo_sin_old_il_acct_na: Literal[0, 1]
    has_bc: Literal[0, 1]
    emp_length: Literal[
        "1 year",
        "10+ years",
        "2 years",
        "3 years",
        "4 years",
        "5 years",
        "6 years",
        "7 years",
        "8 years",
        "9 years",
        "< 1 year",
        "unknown",
    ]
    home_ownership: Literal["ANY", "MORTGAGE", "OWN", "RENT"]
    purpose: Literal[
        "car",
        "credit_card",
        "debt_consolidation",
        "educational",
        "home_improvement",
        "house",
        "major_purchase",
        "medical",
        "moving",
        "other",
        "renewable_energy",
        "small_business",
        "vacation",
        "wedding",
    ]
    term: Literal["36 months"]
    application_type: Literal["Individual", "Joint App"]

    @field_validator("*", mode="before")
    @classmethod
    def reject_boolean(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Логические значения недопустимы")
        return value

    @field_validator("term", mode="before")
    @classmethod
    def strip_term(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def check_loan(self) -> Self:
        if self.earliest_cr_line > self.issue_d:
            raise ValueError("Начало кредитной истории позже выдачи займа")
        if not 300 <= self.fico_range_low <= self.fico_range_high <= 850:
            raise ValueError("Некорректный диапазон FICO")
        return self


class Prediction(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    model: str | None = Field(
        description="Модель и версия по SHA-256 файла. У старых записей null."
    )
    id: int
    created_at: datetime
    probability: float = Field(ge=0, le=1)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class Info(BaseModel):
    description: str
    model: str
    trees: int


class Health(BaseModel):
    status: str


class Deleted(BaseModel):
    deleted: int
