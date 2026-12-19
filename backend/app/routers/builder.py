from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.builder_service import builder_service

router = APIRouter(prefix="/api/builder", tags=["builder"])


class CompileRequest(BaseModel):
    fqbn: str = "esp32:esp32:esp32"
    code: str = Field(..., min_length=1)
    sketch_name: str = "benchmate_sketch"


class UploadRequest(BaseModel):
    fqbn: str = "esp32:esp32:esp32"
    port: str
    code: str = Field(..., min_length=1)
    sketch_name: str = "benchmate_sketch"


class MicroTestRunRequest(BaseModel):
    fqbn: str = "esp32:esp32:esp32"
    port: str
    adc_pin: int = 34


@router.get("/env")
def get_builder_env():
    return builder_service.get_environment_status()


@router.get("/micro-tests")
def list_micro_tests():
    return {"micro_tests": builder_service.list_micro_tests()}


@router.get("/last-compile")
def get_last_compile():
    return {"last_compile": builder_service.last_compile_result}


@router.post("/compile")
async def compile_sketch(payload: CompileRequest):
    return await builder_service.compile_sketch(
        fqbn=payload.fqbn,
        code=payload.code,
        sketch_name=payload.sketch_name,
    )


@router.post("/upload")
async def upload_sketch(payload: UploadRequest):
    return await builder_service.upload_sketch(
        fqbn=payload.fqbn,
        port=payload.port,
        code=payload.code,
        sketch_name=payload.sketch_name,
    )


@router.post("/micro-test/{test_name}")
async def run_micro_test(test_name: str, payload: MicroTestRunRequest):
    try:
        return await builder_service.run_micro_test(
            test_name=test_name,
            fqbn=payload.fqbn,
            port=payload.port,
            adc_pin=payload.adc_pin,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
