from io import BytesIO
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from starlette.datastructures import Headers
from starlette.datastructures import UploadFile

from app.schemas.demo import DemoScenario, SCENARIOS
from app.schemas.screening import ScreeningResponse
from app.services.audit import audit_repository
from app.services.auth import UserRecord, require_officer
from app.api.v1.screening import run_screening


router = APIRouter(prefix="/demo", tags=["demonstration"])


def synthetic_document(scenario_id: str) -> bytes:
    from PIL import Image, ImageDraw, ImageFilter
    image = Image.new("RGB", (900, 560), "white")
    draw = ImageDraw.Draw(image)

    # Standard Header
    draw.text((35, 30), "VERIDYN SYNTHETIC TEST SPECIMEN - NOT VALID FOR TRAVEL", fill="black")

    if scenario_id == "demo-clean":
        draw.text((35, 100), "FULL NAME: AARAV SHARMA", fill="black")
        draw.text((35, 145), "PASSPORT NO: A1234567   NATIONALITY: IND", fill="black")
        draw.text((35, 190), "DATE OF BIRTH: 14/05/1992", fill="black")
        draw.text((35, 235), "DATE OF EXPIRY: 14/05/2032", fill="black")
        draw.text((35, 280), "ADDRESS: CONNAUGHT PLACE, NEW DELHI", fill="black")
    elif scenario_id == "demo-name-mismatch":
        draw.text((35, 100), "FULL NAME: VIKRAM CHOUDHURY", fill="black")
        draw.text((35, 145), "PASSPORT NO: A1234567   NATIONALITY: IND", fill="black")
        draw.text((35, 190), "DATE OF BIRTH: 14/05/1992", fill="black")
        draw.text((35, 235), "DATE OF EXPIRY: 14/05/2032", fill="black")
    elif scenario_id == "demo-dob-mismatch":
        draw.text((35, 100), "FULL NAME: AARAV SHARMA", fill="black")
        draw.text((35, 145), "PASSPORT NO: A1234567   NATIONALITY: IND", fill="black")
        draw.text((35, 190), "DATE OF BIRTH: 01/01/1975", fill="black")
        draw.text((35, 235), "DATE OF EXPIRY: 14/05/2032", fill="black")
    elif scenario_id == "demo-id-mismatch":
        draw.text((35, 100), "FULL NAME: AARAV SHARMA", fill="black")
        draw.text((35, 145), "PASSPORT NO: Z9999999   NATIONALITY: IND", fill="black")
        draw.text((35, 190), "DATE OF BIRTH: 14/05/1992", fill="black")
        draw.text((35, 235), "DATE OF EXPIRY: 14/05/2032", fill="black")
    elif scenario_id == "demo-expired":
        draw.text((35, 100), "FULL NAME: AARAV SHARMA", fill="black")
        draw.text((35, 145), "PASSPORT NO: A1234567   NATIONALITY: IND", fill="black")
        draw.text((35, 190), "DATE OF BIRTH: 14/05/1992", fill="black")
        draw.text((35, 235), "DATE OF EXPIRY: 01/01/2020", fill="red")
    elif scenario_id == "demo-poor-quality":
        draw.text((35, 100), "FULL NAME: AARAV SHARMA", fill="gray")
        draw.text((35, 145), "PASSPORT NO: A1234567", fill="gray")
        image = image.filter(ImageFilter.GaussianBlur(radius=5))
    elif scenario_id == "demo-ocr-error":
        draw.rectangle((30, 90, 850, 450), fill=(220, 220, 220))
        draw.text((35, 100), "F#LL N@ME: A@R!V SH#RM@", fill="darkred")
    elif scenario_id == "demo-duplicate-token":
        draw.text((35, 100), "FULL NAME: PRIYA VERMA", fill="black")
        draw.text((35, 145), "PASSPORT NO: A1234567   NATIONALITY: IND", fill="black")
        draw.text((35, 190), "DATE OF BIRTH: 14/05/1992", fill="black")
    elif scenario_id == "demo-missing-fields":
        draw.text((35, 100), "FULL NAME: UNKNOWN", fill="black")
    elif scenario_id == "demo-multi-conflict":
        draw.rectangle((450, 100, 850, 450), fill=(20, 20, 20))
        draw.text((470, 200), "ALTERED PHOTO & TEXT", fill="white")
        draw.text((35, 100), "FULL NAME: WRONG NAME", fill="black")
        draw.text((35, 145), "PASSPORT NO: BAD999", fill="black")
        draw.text((35, 190), "DATE OF BIRTH: 01/01/1900", fill="black")
        draw.text((35, 235), "DATE OF EXPIRY: 01/01/2010", fill="red")
    else:
        draw.text((35, 100), "FULL NAME: ALEX DEMO", fill="black")
        draw.text((35, 145), "PASSPORT NO: DEMO000001", fill="black")

    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


@router.get("/scenarios", response_model=list[DemoScenario])
async def list_demo_scenarios(_: Annotated[UserRecord, Depends(require_officer)]) -> list[DemoScenario]:
    return SCENARIOS


@router.post("/scenarios/{scenario_id}/run", response_model=ScreeningResponse, status_code=201)
async def run_demo(scenario_id: str, current_user: Annotated[UserRecord, Depends(require_officer)]) -> ScreeningResponse:
    scenario = next((item for item in SCENARIOS if item.id == scenario_id), None)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Demonstration scenario was not found.")
    upload = UploadFile(file=BytesIO(synthetic_document(scenario_id)), filename=f"{scenario_id}.png", headers=Headers({"content-type": "image/png"}))
    response = await run_screening(scenario.document_type, upload, None, current_user)
    case = audit_repository.get_case(response.case_id)
    if case:
        case.is_demo = True
        case.details["demo_scenario"] = scenario.model_dump() if case.details else scenario.model_dump()
    return response


@router.post("/reset")
async def reset_demo(_: Annotated[UserRecord, Depends(require_officer)]) -> dict[str, int | str]:
    return {"deleted": audit_repository.reset_demo_cases(), "status": "DEMO_DATA_RESET"}