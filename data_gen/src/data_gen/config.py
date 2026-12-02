"""Load data_gen/config.yaml into typed settings. Limits live here, not in generators."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Annotated, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from data_gen.dates import bill_month_starts, parse_date, previous_month
from data_gen.resolutions import CAUSE_CODES
from data_gen.rng import scaled_count


def _date(value: object) -> date:
    return parse_date(value)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Population(StrictModel):
    people: int = Field(gt=0)
    brolga_rate: float = Field(ge=0, le=1)
    concession_rate: float = Field(ge=0, le=1)
    hardship_rate: float = Field(ge=0, le=1)
    solar_rate: float = Field(ge=0, le=1)
    moved_rate: float = Field(ge=0, le=1)
    multi_crm_rate: float = Field(ge=0, le=1)
    bill_months: int = Field(gt=0)
    default_move_in: Annotated[date, Field()]
    flat_tariff_effective: Annotated[date, Field()]


class Weights(StrictModel):
    def as_dict(self) -> dict[str, float]:
        dumped = self.model_dump()
        total = sum(dumped.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"{type(self).__name__} weights sum to {total}, not 1")
        return {key: float(value) for key, value in dumped.items()}


class NameWeights(Weights):
    canonical: float = Field(ge=0)
    surname_first: float = Field(ge=0)
    initial: float = Field(ge=0)
    typo: float = Field(ge=0)


class PhoneWeights(Weights):
    e164: float = Field(ge=0)
    national: float = Field(ge=0)
    landline: float = Field(ge=0)
    missing: float = Field(ge=0)


class AddressWeights(Weights):
    canonical: float = Field(ge=0)
    abbreviated: float = Field(ge=0)
    unit_slash: float = Field(ge=0)
    stale: float = Field(ge=0)


class ChannelWeights(Weights):
    email: float = Field(ge=0)
    phone: float = Field(ge=0)
    webchat: float = Field(ge=0)


class RequesterWeights(Weights):
    both: float = Field(ge=0)
    email_only: float = Field(ge=0)
    phone_only: float = Field(ge=0)


class TicketsCfg(StrictModel):
    total: int = Field(gt=0)
    disputes: int = Field(gt=0)
    first_id: int = Field(gt=0)
    causes: dict[str, int]
    hardship_overlay: int = Field(ge=0)
    channel: ChannelWeights

    @model_validator(mode="after")
    def check_counts(self) -> Self:
        if set(self.causes) != set(CAUSE_CODES):
            raise ValueError(f"causes must be exactly {CAUSE_CODES}")
        if any(count < 0 for count in self.causes.values()):
            raise ValueError("cause counts must be >= 0")
        if sum(self.causes.values()) != self.disputes:
            raise ValueError("cause counts must sum to tickets.disputes")
        if self.disputes > self.total:
            raise ValueError("disputes cannot exceed total tickets")
        if self.hardship_overlay > self.disputes:
            raise ValueError("hardship overlay cannot exceed disputes")
        self.channel.as_dict()
        return self


class Messiness(StrictModel):
    name: NameWeights
    email_missing_rate: float = Field(ge=0, le=1)
    email_shared_rate: float = Field(ge=0, le=1)
    phone: PhoneWeights
    address: AddressWeights
    ext_ref_bad_rate: float = Field(ge=0, le=1)
    requester: RequesterWeights
    quote_account_rate: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def check_weights(self) -> Self:
        self.name.as_dict()
        self.phone.as_dict()
        self.address.as_dict()
        self.requester.as_dict()
        if self.email_missing_rate + self.email_shared_rate > 1:
            raise ValueError("email missing + shared rates exceed 1")
        return self

    def email_weights(self) -> dict[str, float]:
        own = 1.0 - self.email_missing_rate - self.email_shared_rate
        return {
            "missing": self.email_missing_rate,
            "shared": self.email_shared_rate,
            "own": own,
        }


class Rates(StrictModel):
    flat_cents_per_kwh: int = Field(gt=0)
    tou_cents_per_kwh: int = Field(gt=0)
    daily_supply_cents: int = Field(gt=0)
    fit_cents_per_kwh: int = Field(gt=0)
    concession_cents_per_day: int = Field(gt=0)
    tou_effective: Annotated[date, Field()]
    goodwill_v2025_frontline_cents: int = Field(ge=0)
    goodwill_v2025_manager_cents: int = Field(ge=0)
    goodwill_v2023_frontline_cents: int = Field(ge=0)
    goodwill_v2023_manager_cents: int = Field(ge=0)

    @model_validator(mode="after")
    def check_caps(self) -> Self:
        if self.tou_cents_per_kwh <= self.flat_cents_per_kwh:
            raise ValueError("TOU rate must be higher than the flat rate so the fault has a credit")
        if self.goodwill_v2025_manager_cents < self.goodwill_v2025_frontline_cents:
            raise ValueError("2025 manager cap is below the frontline cap")
        if self.goodwill_v2023_manager_cents < self.goodwill_v2023_frontline_cents:
            raise ValueError("2023 manager cap is below the frontline cap")
        if self.goodwill_v2023_frontline_cents == self.goodwill_v2025_frontline_cents:
            raise ValueError("superseded goodwill policy must use a different frontline cap")
        return self


class Faults(StrictModel):
    estimated_run_months: int = Field(gt=0)
    estimated_kwh: int = Field(gt=0)
    min_actual_above_estimate_kwh: int = Field(gt=0)
    concession_missing_months: int = Field(gt=0)
    fit_missing_months: int = Field(gt=0)
    solar_export_min_kwh: int = Field(gt=0)
    solar_export_span: int = Field(gt=0)


class Config(StrictModel):
    seed: int
    as_of: Annotated[date, Field()]
    population: Population
    tickets: TicketsCfg
    messiness: Messiness
    rates: Rates
    faults: Faults

    @model_validator(mode="before")
    @classmethod
    def parse_dates(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        parsed = dict(data)
        if "as_of" in parsed:
            parsed["as_of"] = _date(parsed["as_of"])
        population = parsed.get("population")
        if isinstance(population, dict):
            population = dict(population)
            for key in ("default_move_in", "flat_tariff_effective"):
                if key in population:
                    population[key] = _date(population[key])
            parsed["population"] = population
        rates = parsed.get("rates")
        if isinstance(rates, dict):
            rates = dict(rates)
            if "tou_effective" in rates:
                rates["tou_effective"] = _date(rates["tou_effective"])
            parsed["rates"] = rates
        return parsed

    @model_validator(mode="after")
    def check_world_fits(self) -> Self:
        people = self.population.people
        if self.as_of.day != 1:
            raise ValueError("as_of must be the first of a month")
        if self.tickets.total > people:
            raise ValueError("not enough people for the ticket volume")
        starts = bill_month_starts(self.as_of, self.population.bill_months)
        fault_month = previous_month(self.rates.tou_effective)
        if fault_month not in starts:
            raise ValueError("the month before tou_effective is outside the bill window")
        if self.faults.estimated_run_months + 1 > self.population.bill_months:
            raise ValueError("estimated run does not fit in the bill window")
        if self.faults.concession_missing_months > self.population.bill_months:
            raise ValueError("concession fault window is longer than the bill history")
        if self.faults.fit_missing_months > self.population.bill_months:
            raise ValueError("feed-in fault window is longer than the bill history")
        pools = {
            "CONC_MISSING": scaled_count(people, self.population.concession_rate),
            "FIT_MISSING": scaled_count(people, self.population.solar_rate),
            "DOUBLE_BILL_MOVE": scaled_count(people, self.population.moved_rate),
        }
        for cause, available in pools.items():
            needed = self.tickets.causes[cause]
            if available < needed:
                raise ValueError(
                    f"{cause} needs {needed} people but the flag rate only yields {available}"
                )
        return self


PACKAGE_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = PACKAGE_DIR.parent
DEFAULT_CONFIG_PATH = PACKAGE_DIR / "config.yaml"
DEFAULT_POLICIES_DIR = PACKAGE_DIR / "policies_src"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "data"


def load_config(path: Path | None = None) -> Config:
    config_path = path or DEFAULT_CONFIG_PATH
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    return Config.model_validate(raw)
